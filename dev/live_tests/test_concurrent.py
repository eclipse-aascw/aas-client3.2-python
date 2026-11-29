# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test a live server from several threads at once through the concurrent testing client.

Part 2 does not say what a read gives while a write is in progress. We check what
the users assume (see :py:mod:`aas_testing_client3_2.concurrent.history`):

* a read never gives a value which nobody wrote, not even a mix of two writes
  (a torn read), as a merely safe register would allow,
* the server behaves like a regular register, and like an atomic one, where
  the reads never go back in time,
* no acknowledged write gets lost when several clients add to the same
  submodel, or change different parts of the same submodel or shell,
* of several concurrent creations of the same submodel, exactly one succeeds, and
* the shells, the concept descriptions and the descriptors behave as registers
  too, also while they are changed in part or in bulk.

The test data carries its own invariant: all the properties of a version of
the submodel have the same value, so a torn read shows up even without the
history.
"""

import concurrent.futures
import contextlib
import functools
import io
import threading
import unittest
from typing import Callable, Dict, Final, List, Optional, Set, Tuple, TypeVar

import aas_core3_2.types as aas_types
import requests

import live_tests.common as live_tests_common
from aas_client3_2 import errors
from aas_client3_2 import http
from aas_client3_2 import requests_transport
from aas_client3_2 import aas_registry as client_aas_registry
from aas_client3_2 import aas_repository as client_aas_repository
from aas_client3_2 import (
    concept_description_repository as client_concept_description_repository,
)
from aas_client3_2 import submodel_registry as client_submodel_registry
from aas_client3_2 import submodel_repository as client_submodel_repository
from aas_testing_client3_2 import _checks
from aas_testing_client3_2.concurrent import aas_registry
from aas_testing_client3_2.concurrent import aas_repository
from aas_testing_client3_2.concurrent import concept_description_repository
from aas_testing_client3_2.concurrent import history as concurrent_history
from aas_testing_client3_2.concurrent import submodel_registry
from aas_testing_client3_2.concurrent import submodel_repository

T = TypeVar("T")

#: Number of the properties of a submodel, so that a write takes long enough for
#: the reads to overlap it
_PROPERTIES: Final[int] = 200

#: Number of the versions which the writers write
_VERSIONS: Final[int] = 30

#: Number of the readers
_READERS: Final[int] = 4


def _version(submodel_identifier: str, version: int) -> aas_types.Submodel:
    """
    Create the :paramref:`version` of the submodel.

    All the properties carry the version as their value, so that a read which
    mixes two versions is evident from the submodel alone.
    """
    return aas_types.Submodel(
        id=submodel_identifier,
        id_short="versioned",
        submodel_elements=[
            aas_types.Property(
                id_short=f"property{index}",
                value_type=aas_types.DataTypeDefXSD.INT,
                value=str(version),
            )
            for index in range(_PROPERTIES)
        ],
    )


def _versions_in(submodel: aas_types.Submodel) -> Set[str]:
    """Collect the values of the properties, which is a single one if not torn."""
    return {
        str(element.value)
        for element in submodel.over_submodel_elements_or_empty()
        if isinstance(element, aas_types.Property)
    }


class _ConcurrentCase(unittest.TestCase):
    #: Environment variable with the base URL of the server which the test changes
    url_variable: str = live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE

    history: concurrent_history.History

    def setUp(self) -> None:
        # NOTE (mristin):
        # We only take the base URLs from the environment; every thread connects
        # with its own session, since a session of requests is not thread-safe.
        self._base_urls: Dict[str, str] = {}
        self.base_url = self.base_url_of(self.url_variable)
        self.history = concurrent_history.History()
        self._local = threading.local()
        self._sessions: List[requests.Session] = []
        self._sessions_lock = threading.Lock()
        self.addCleanup(self._close_sessions)

    def base_url_of(self, variable: str) -> str:
        """Give the base URL in :paramref:`variable`, or skip the test without it."""
        if variable not in self._base_urls:
            self._base_urls[variable] = live_tests_common.server_from_environment(
                self, variable
            ).base_url
        return self._base_urls[variable]

    def _close_sessions(self) -> None:
        for session in self._sessions:
            session.close()

    def server(self, variable: Optional[str] = None) -> http.Server:
        """
        Give the server for the current thread, recorded in the shared history.

        :param variable:
            environment variable with the base URL of the server, if not
            :py:attr:`url_variable`
        """
        variable = variable if variable is not None else self.url_variable
        servers: Optional[Dict[str, http.Server]] = getattr(
            self._local, "servers", None
        )
        if servers is None:
            session = requests.Session()
            with self._sessions_lock:
                self._sessions.append(session)
            self._local.session = session
            servers = {}
            self._local.servers = servers

        server = servers.get(variable)
        if server is None:
            server = http.Server(
                transport=self.history.transport(
                    requests_transport.RequestsTransport(self._local.session)
                ),
                base_url=self.base_url_of(variable),
            )
            servers[variable] = server
        return server

    def check_register(
        self,
        write: Callable[[http.Server, int], None],
        read: Callable[[http.Server], object],
    ) -> None:
        """
        Write the versions one after another, and read them meanwhile.

        The concurrent testing client checks every read against the writes in
        the history: a read must give a version which was written, and not an older
        one than the last write which finished before the read started.
        """
        done = threading.Event()

        def write_all() -> None:
            try:
                for version in range(1, _VERSIONS + 1):
                    write(self.server(), version)
            finally:
                done.set()

        def read_until_done() -> None:
            while not done.is_set():
                with contextlib.suppress(errors.NotFound):
                    read(self.server())

        self.run_concurrently([write_all] + [read_until_done] * _READERS)
        self.assert_no_violations()

    def assert_no_violations(self) -> None:
        # NOTE (mristin):
        # The regular guarantee raises in the readers already; the atomic one is
        # only recorded, so we check it here.
        self.assertEqual(
            [],
            [violation.message for violation in self.history.violations],
            f"The server kept only {self.history.strongest_kept()}",
        )

    def read_while(
        self, read: Callable[[http.Server], object], tasks: List[Callable[[], None]]
    ) -> None:
        """
        Run :paramref:`tasks` concurrently, and :paramref:`read` until they finish.

        The tasks change the resource in part, so the concurrent testing client
        stops tracking it. The reads still must not fail.
        """
        done = threading.Event()
        tasks_left = [len(tasks)]
        lock = threading.Lock()

        def run(task: Callable[[], None]) -> None:
            try:
                task()
            finally:
                with lock:
                    tasks_left[0] -= 1
                    if tasks_left[0] == 0:
                        done.set()

        def read_until_done() -> None:
            while not done.is_set():
                with contextlib.suppress(errors.NotFound):
                    read(self.server())

        self.run_concurrently(
            [functools.partial(run, task) for task in tasks] + [read_until_done]
        )
        self.assert_no_violations()

    def unique_submodel_identifier(self) -> str:
        submodel_identifier = live_tests_common.unique_identifier("submodel")
        self.addCleanup(self.delete_quietly, submodel_identifier)
        return submodel_identifier

    def delete_quietly(self, submodel_identifier: str) -> None:
        with contextlib.suppress(errors.NotFound):
            client_submodel_repository.delete_submodel_by_id(
                self.server(), submodel_identifier
            )

    def run_concurrently(self, tasks: List[Callable[[], T]]) -> List[T]:
        """Run :paramref:`tasks` in parallel, and re-raise the first failure."""
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(tasks)) as pool:
            futures = [pool.submit(task) for task in tasks]
            return [future.result() for future in futures]


class TestRegisters(_ConcurrentCase):
    def read_until(
        self, submodel_identifier: str, done: threading.Event
    ) -> List[Set[str]]:
        """Read the submodel until :paramref:`done`, and give the versions seen."""
        seen: List[Set[str]] = []
        while not done.is_set():
            try:
                submodel = submodel_repository.get_submodel_by_id(
                    self.server(), submodel_identifier
                )
            except errors.NotFound:
                continue
            seen.append(_versions_in(submodel))
        return seen

    def check_reads(self, reads: List[List[Set[str]]]) -> None:
        torn = [
            versions for reader in reads for versions in reader if len(versions) != 1
        ]
        self.assertEqual([], torn, "Some reads mixed several versions of the submodel")
        self.assertGreater(sum(len(reader) for reader in reads), 0)

    def test_single_writer(self) -> None:
        submodel_identifier = self.unique_submodel_identifier()
        submodel_repository.put_submodel_by_id(
            self.server(), submodel_identifier, _version(submodel_identifier, 0)
        )

        done = threading.Event()

        def write() -> List[Set[str]]:
            try:
                for version in range(1, _VERSIONS + 1):
                    submodel_repository.put_submodel_by_id(
                        self.server(),
                        submodel_identifier,
                        _version(submodel_identifier, version),
                    )
            finally:
                done.set()
            return []

        results = self.run_concurrently(
            [write]
            + [
                lambda: self.read_until(submodel_identifier, done)
                for _ in range(_READERS)
            ]
        )
        self.check_reads(results[1:])

        # NOTE (mristin):
        # The regular guarantee raises in the readers already; the atomic one is
        # only recorded, so we check it here.
        self.assertEqual(
            [],
            [violation.message for violation in self.history.violations],
            f"The server kept only {self.history.strongest_kept()}",
        )

    def test_several_writers(self) -> None:
        submodel_identifier = self.unique_submodel_identifier()
        submodel_repository.put_submodel_by_id(
            self.server(), submodel_identifier, _version(submodel_identifier, 0)
        )

        done = threading.Event()
        writers_left = [_READERS]
        writers_lock = threading.Lock()

        def write(first: int) -> List[Set[str]]:
            try:
                for version in range(first, _VERSIONS + 1, _READERS):
                    submodel_repository.put_submodel_by_id(
                        self.server(),
                        submodel_identifier,
                        _version(submodel_identifier, version),
                    )
            finally:
                with writers_lock:
                    writers_left[0] -= 1
                    if writers_left[0] == 0:
                        done.set()
            return []

        tasks: List[Callable[[], List[Set[str]]]] = [
            functools.partial(write, first) for first in range(1, _READERS + 1)
        ]
        tasks += [
            lambda: self.read_until(submodel_identifier, done) for _ in range(_READERS)
        ]
        results = self.run_concurrently(tasks)
        self.check_reads(results[_READERS:])

        # NOTE (mristin):
        # Once the server is idle, the read checks against the history that
        # the server kept a write which no other write followed.
        final = submodel_repository.get_submodel_by_id(
            self.server(), submodel_identifier
        )
        self.assertEqual(1, len(_versions_in(final)))

        self.assertEqual(
            [],
            [violation.message for violation in self.history.violations],
            f"The server kept only {self.history.strongest_kept()}",
        )


class TestLostUpdatesAndDuplicates(_ConcurrentCase):
    def test_no_added_element_is_lost(self) -> None:
        submodel_identifier = self.unique_submodel_identifier()
        submodel_repository.post_submodel(
            self.server(), aas_types.Submodel(id=submodel_identifier)
        )

        def add(index: int) -> Optional[str]:
            id_short = f"added{index}"
            try:
                submodel_repository.post_submodel_element(
                    self.server(),
                    submodel_identifier,
                    aas_types.Property(
                        id_short=id_short,
                        value_type=aas_types.DataTypeDefXSD.INT,
                        value=str(index),
                    ),
                )
            except errors.HttpError:
                return None
            return id_short

        acknowledged = {
            id_short
            for id_short in self.run_concurrently(
                [functools.partial(add, index) for index in range(_VERSIONS)]
            )
            if id_short is not None
        }

        stored = client_submodel_repository.get_submodel_by_id(
            self.server(), submodel_identifier
        )
        stored_id_shorts = {
            element.id_short for element in stored.over_submodel_elements_or_empty()
        }
        self.assertEqual(
            set(),
            acknowledged - stored_id_shorts,
            "The server acknowledged these elements with 201, but lost them",
        )

    def test_exactly_one_of_concurrent_creations_succeeds(self) -> None:
        submodel_identifier = self.unique_submodel_identifier()

        def create(index: int) -> Tuple[int, Optional[aas_types.Submodel]]:
            submodel = aas_types.Submodel(
                id=submodel_identifier, id_short=f"creator{index}"
            )
            try:
                submodel_repository.post_submodel(self.server(), submodel)
            except errors.Conflict:
                return index, None
            return index, submodel

        outcomes = self.run_concurrently(
            [functools.partial(create, index) for index in range(_READERS * 2)]
        )
        winners = [submodel for _, submodel in outcomes if submodel is not None]
        self.assertEqual(
            1,
            len(winners),
            "Exactly one of the concurrent creations must succeed, the others must "
            "get 409 Conflict",
        )

        stored = client_submodel_repository.get_submodel_by_id(
            self.server(), submodel_identifier
        )
        self.assertTrue(_checks.same(winners[0], stored))


def _shell_descriptor(
    aas_identifier: str, version: int
) -> aas_types.AssetAdministrationShellDescriptor:
    return aas_types.AssetAdministrationShellDescriptor(
        id=aas_identifier, id_short=f"version{version}"
    )


class TestShellDescriptors(_ConcurrentCase):
    url_variable = live_tests_common.AAS_REGISTRY_URL_VARIABLE

    def unique_identifier(self) -> str:
        aas_identifier = live_tests_common.unique_identifier("aas")
        self.addCleanup(self.delete_quietly, aas_identifier)
        return aas_identifier

    def delete_quietly(self, aas_identifier: str) -> None:
        with contextlib.suppress(errors.NotFound):
            client_aas_registry.delete_asset_administration_shell_descriptor_by_id(
                self.server(), aas_identifier
            )

    def test_register(self) -> None:
        aas_identifier = self.unique_identifier()
        aas_registry.post_asset_administration_shell_descriptor(
            self.server(), _shell_descriptor(aas_identifier, 0)
        )

        self.check_register(
            lambda server, version: (
                aas_registry.put_asset_administration_shell_descriptor_by_id(
                    server, aas_identifier, _shell_descriptor(aas_identifier, version)
                )
            ),
            lambda server: aas_registry.get_asset_administration_shell_descriptor_by_id(
                server, aas_identifier
            ),
        )

        aas_registry.delete_asset_administration_shell_descriptor_by_id(
            self.server(), aas_identifier
        )
        with self.assertRaises(errors.NotFound):
            aas_registry.get_asset_administration_shell_descriptor_by_id(
                self.server(), aas_identifier
            )

    def test_submodel_descriptors_and_bulk_changes(self) -> None:
        aas_identifier = self.unique_identifier()
        aas_registry.post_asset_administration_shell_descriptor(
            self.server(), _shell_descriptor(aas_identifier, 0)
        )
        bulk_identifiers = [self.unique_identifier() for _ in range(2)]

        def change_the_submodel_descriptors() -> None:
            submodel_identifier = live_tests_common.unique_identifier("submodel")
            aas_registry.post_submodel_descriptor_through_superpath(
                self.server(),
                aas_identifier,
                live_tests_common.submodel_descriptor(submodel_identifier),
            )
            aas_registry.put_submodel_descriptor_by_id_through_superpath(
                self.server(),
                aas_identifier,
                submodel_identifier,
                live_tests_common.submodel_descriptor(
                    submodel_identifier, id_short="replaced"
                ),
            )
            aas_registry.delete_submodel_descriptor_by_id_through_superpath(
                self.server(), aas_identifier, submodel_identifier
            )

        def change_in_bulk() -> None:
            handle = aas_registry.bulk_post_asset_administration_shell_descriptor(
                self.server(),
                [_shell_descriptor(an_id, 1) for an_id in bulk_identifiers],
            )
            live_tests_common.wait_for_bulk(self.server(), handle.handle_id)

            handle = aas_registry.bulk_put_asset_administration_shell_descriptor_by_id(
                self.server(),
                [_shell_descriptor(an_id, 2) for an_id in bulk_identifiers],
            )
            live_tests_common.wait_for_bulk(self.server(), handle.handle_id)

            handle = (
                aas_registry.bulk_delete_asset_administration_shell_descriptor_by_id(
                    self.server(), bulk_identifiers
                )
            )
            live_tests_common.wait_for_bulk(self.server(), handle.handle_id)

        self.read_while(
            lambda server: aas_registry.get_asset_administration_shell_descriptor_by_id(
                server, aas_identifier
            ),
            [change_the_submodel_descriptors, change_in_bulk],
        )

        final = aas_registry.get_asset_administration_shell_descriptor_by_id(
            self.server(), aas_identifier
        )
        self.assertEqual([], list(final.over_submodel_descriptors_or_empty()))
        for an_id in bulk_identifiers:
            with self.assertRaises(errors.NotFound):
                aas_registry.get_asset_administration_shell_descriptor_by_id(
                    self.server(), an_id
                )


class TestSubmodelDescriptors(_ConcurrentCase):
    url_variable = live_tests_common.SUBMODEL_REGISTRY_URL_VARIABLE

    def unique_identifier(self) -> str:
        submodel_identifier = live_tests_common.unique_identifier("submodel")
        self.addCleanup(self.delete_quietly, submodel_identifier)
        return submodel_identifier

    def delete_quietly(self, submodel_identifier: str) -> None:
        with contextlib.suppress(errors.NotFound):
            client_submodel_registry.delete_submodel_descriptor_by_id(
                self.server(), submodel_identifier
            )

    def test_register(self) -> None:
        submodel_identifier = self.unique_identifier()
        submodel_registry.post_submodel_descriptor(
            self.server(),
            live_tests_common.submodel_descriptor(submodel_identifier, "version0"),
        )

        self.check_register(
            lambda server, version: submodel_registry.put_submodel_descriptor_by_id(
                server,
                submodel_identifier,
                live_tests_common.submodel_descriptor(
                    submodel_identifier, f"version{version}"
                ),
            ),
            lambda server: submodel_registry.get_submodel_descriptor_by_id(
                server, submodel_identifier
            ),
        )

        submodel_registry.delete_submodel_descriptor_by_id(
            self.server(), submodel_identifier
        )
        with self.assertRaises(errors.NotFound):
            submodel_registry.get_submodel_descriptor_by_id(
                self.server(), submodel_identifier
            )

    def test_bulk_changes(self) -> None:
        submodel_identifiers = [self.unique_identifier() for _ in range(2)]

        def change_in_bulk() -> None:
            handle = submodel_registry.bulk_post_submodel(
                self.server(),
                [
                    live_tests_common.submodel_descriptor(an_id, "version1")
                    for an_id in submodel_identifiers
                ],
            )
            live_tests_common.wait_for_bulk(self.server(), handle.handle_id)

            handle = submodel_registry.bulk_put_submodel_descriptors_by_id(
                self.server(),
                [
                    live_tests_common.submodel_descriptor(an_id, "version2")
                    for an_id in submodel_identifiers
                ],
            )
            live_tests_common.wait_for_bulk(self.server(), handle.handle_id)

            handle = submodel_registry.bulk_delete_submodel_descriptors_by_id(
                self.server(), submodel_identifiers
            )
            live_tests_common.wait_for_bulk(self.server(), handle.handle_id)

        self.read_while(
            lambda server: submodel_registry.get_submodel_descriptor_by_id(
                server, submodel_identifiers[0]
            ),
            [change_in_bulk],
        )

        for an_id in submodel_identifiers:
            with self.assertRaises(errors.NotFound):
                submodel_registry.get_submodel_descriptor_by_id(self.server(), an_id)


def _shell(aas_identifier: str, version: int) -> aas_types.AssetAdministrationShell:
    return aas_types.AssetAdministrationShell(
        id=aas_identifier,
        id_short=f"version{version}",
        asset_information=aas_types.AssetInformation(
            asset_kind=aas_types.AssetKind.INSTANCE,
            global_asset_id="urn:example:asset:0",
        ),
    )


def _submodel_reference(submodel_identifier: str) -> aas_types.Reference:
    return aas_types.Reference(
        type=aas_types.ReferenceTypes.MODEL_REFERENCE,
        keys=[
            aas_types.Key(type=aas_types.KeyTypes.SUBMODEL, value=submodel_identifier)
        ],
    )


#: Content of a thumbnail; the server does not need to decode it
_THUMBNAIL: Final[bytes] = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


class TestShells(_ConcurrentCase):
    url_variable = live_tests_common.AAS_REPOSITORY_URL_VARIABLE

    def unique_identifier(self) -> str:
        aas_identifier = live_tests_common.unique_identifier("aas")
        self.addCleanup(self.delete_quietly, aas_identifier)
        return aas_identifier

    def delete_quietly(self, aas_identifier: str) -> None:
        with contextlib.suppress(errors.NotFound):
            client_aas_repository.delete_asset_administration_shell_by_id(
                self.server(), aas_identifier
            )

    def test_register(self) -> None:
        aas_identifier = self.unique_identifier()
        aas_repository.post_asset_administration_shell(
            self.server(), _shell(aas_identifier, 0)
        )

        self.check_register(
            lambda server, version: aas_repository.put_asset_administration_shell_by_id(
                server, aas_identifier, _shell(aas_identifier, version)
            ),
            lambda server: aas_repository.get_asset_administration_shell_by_id(
                server, aas_identifier
            ),
        )

        aas_repository.delete_asset_administration_shell_by_id(
            self.server(), aas_identifier
        )
        with self.assertRaises(errors.NotFound):
            aas_repository.get_asset_administration_shell_by_id(
                self.server(), aas_identifier
            )

    def test_no_partial_change_is_lost(self) -> None:
        aas_identifier = self.unique_identifier()
        aas_repository.post_asset_administration_shell(
            self.server(), _shell(aas_identifier, 0)
        )
        kept = [live_tests_common.unique_identifier("submodel") for _ in range(3)]
        removed = live_tests_common.unique_identifier("submodel")

        def change_the_asset() -> None:
            # NOTE (mristin):
            # The thumbnail belongs to the asset information, so we change them
            # one after another. We give the file name, since BaSyx Go rejects
            # the first upload of a thumbnail without one (see the live tests of
            # the AAS Repository).
            for version in range(1, 4):
                aas_repository.put_asset_information(
                    self.server(),
                    aas_identifier,
                    aas_types.AssetInformation(
                        asset_kind=aas_types.AssetKind.INSTANCE,
                        global_asset_id=f"urn:example:asset:{version}",
                    ),
                )
            aas_repository.put_thumbnail(
                self.server(),
                aas_identifier,
                _THUMBNAIL,
                file_name="thumbnail.png",
                content_type="image/png",
            )
            aas_repository.delete_thumbnail(self.server(), aas_identifier)

        def change_the_references() -> None:
            for submodel_identifier in kept + [removed]:
                aas_repository.post_submodel_reference(
                    self.server(),
                    aas_identifier,
                    _submodel_reference(submodel_identifier),
                )
            aas_repository.delete_submodel_reference(
                self.server(), aas_identifier, removed
            )

        self.read_while(
            lambda server: aas_repository.get_asset_administration_shell_by_id(
                server, aas_identifier
            ),
            [change_the_asset, change_the_references],
        )

        final = client_aas_repository.get_asset_administration_shell_by_id(
            self.server(), aas_identifier
        )
        self.assertEqual("urn:example:asset:3", final.asset_information.global_asset_id)
        self.assertEqual(
            sorted(kept),
            sorted(
                reference.keys[0].value for reference in final.over_submodels_or_empty()
            ),
            "The server acknowledged all the changes of the references with "
            "a success, so none of them may be lost",
        )

    def test_delete_a_submodel_through_the_shell(self) -> None:
        submodel_variable = live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE
        submodel_identifier = live_tests_common.unique_identifier("submodel")
        # NOTE (mristin):
        # The history identifies a resource by the base URL of its server, so it
        # can not know that the superpath of the shell and the Submodel Repository
        # serve the same submodel. We therefore create and read the submodel with
        # the client, which does not record it in the history; otherwise, the read
        # after the deletion through the shell would look like a value which nobody
        # wrote.
        client_submodel_repository.post_submodel(
            self.server(submodel_variable),
            aas_types.Submodel(id=submodel_identifier),
        )
        self.addCleanup(self.delete_submodel_quietly, submodel_identifier)

        aas_identifier = self.unique_identifier()
        shell = _shell(aas_identifier, 0)
        shell.submodels = [_submodel_reference(submodel_identifier)]
        aas_repository.post_asset_administration_shell(self.server(), shell)

        aas_repository.delete_submodel_by_id(
            self.server(), aas_identifier, submodel_identifier
        )
        with self.assertRaises(errors.NotFound):
            client_submodel_repository.get_submodel_by_id(
                self.server(submodel_variable), submodel_identifier
            )

    def delete_submodel_quietly(self, submodel_identifier: str) -> None:
        with contextlib.suppress(errors.NotFound):
            client_submodel_repository.delete_submodel_by_id(
                self.server(live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE),
                submodel_identifier,
            )


class TestConceptDescriptions(_ConcurrentCase):
    url_variable = live_tests_common.CONCEPT_DESCRIPTION_REPOSITORY_URL_VARIABLE

    def test_register(self) -> None:
        cd_identifier = live_tests_common.unique_identifier("cd")
        self.addCleanup(self.delete_quietly, cd_identifier)
        concept_description_repository.post_concept_description(
            self.server(),
            aas_types.ConceptDescription(id=cd_identifier, id_short="version0"),
        )

        self.check_register(
            lambda server, version: (
                concept_description_repository.put_concept_description_by_id(
                    server,
                    cd_identifier,
                    aas_types.ConceptDescription(
                        id=cd_identifier, id_short=f"version{version}"
                    ),
                )
            ),
            lambda server: concept_description_repository.get_concept_description_by_id(
                server, cd_identifier
            ),
        )

        concept_description_repository.delete_concept_description_by_id(
            self.server(), cd_identifier
        )
        with self.assertRaises(errors.NotFound):
            concept_description_repository.get_concept_description_by_id(
                self.server(), cd_identifier
            )

    def delete_quietly(self, cd_identifier: str) -> None:
        with contextlib.suppress(errors.NotFound):
            client_concept_description_repository.delete_concept_description_by_id(
                self.server(), cd_identifier
            )


def _int_property(id_short: Optional[str], value: int) -> aas_types.Property:
    return aas_types.Property(
        id_short=id_short, value_type=aas_types.DataTypeDefXSD.INT, value=str(value)
    )


class TestPartialChangesOfASubmodel(_ConcurrentCase):
    """
    Change disjoint parts of the same submodel from several threads at once.

    Each thread owns one element and changes it in its own way. A server which
    changes an element by reading, changing and writing back the whole submodel
    would lose the changes of the other threads, although it acknowledged them.
    """

    def test_no_change_of_an_element_is_lost(self) -> None:
        submodel_identifier = self.unique_submodel_identifier()
        submodel_repository.post_submodel(
            self.server(),
            aas_types.Submodel(
                id=submodel_identifier,
                id_short="parts",
                submodel_elements=[
                    _int_property("patched_value", 0),
                    _int_property("patched", 0),
                    _int_property("patched_metadata", 0),
                    _int_property("replaced", 0),
                    _int_property("removed", 0),
                    aas_types.SubmodelElementCollection(
                        id_short="added", value=[_int_property("item0", 0)]
                    ),
                    aas_types.File(id_short="attachment", content_type="text/plain"),
                ],
            ),
        )
        last = _VERSIONS // 3

        def patch_values() -> None:
            for version in range(1, last + 1):
                submodel_repository.patch_submodel_element_by_path_value_only(
                    self.server(),
                    submodel_identifier,
                    "patched_value",
                    _int_property("patched_value", version),
                )

        def patch() -> None:
            for version in range(1, last + 1):
                submodel_repository.patch_submodel_element_by_path(
                    self.server(),
                    submodel_identifier,
                    "patched",
                    _int_property("patched", version),
                )

        def patch_metadata() -> None:
            for version in range(1, last + 1):
                submodel_repository.patch_submodel_element_by_path_metadata(
                    self.server(),
                    submodel_identifier,
                    "patched_metadata",
                    aas_types.PropertyMetadata(
                        id_short="patched_metadata",
                        value_type=aas_types.DataTypeDefXSD.INT,
                        category=f"category{version}",
                    ),
                )

        def replace() -> None:
            for version in range(1, last + 1):
                submodel_repository.put_submodel_element_by_path(
                    self.server(),
                    submodel_identifier,
                    "replaced",
                    _int_property("replaced", version),
                )

        def add() -> None:
            for version in range(1, last + 1):
                submodel_repository.post_submodel_element_by_path(
                    self.server(),
                    submodel_identifier,
                    "added",
                    _int_property(f"item{version}", version),
                )

        def remove() -> None:
            submodel_repository.delete_submodel_element_by_path(
                self.server(), submodel_identifier, "removed"
            )

        def upload() -> None:
            for version in range(1, last + 1):
                submodel_repository.put_file_by_path(
                    self.server(),
                    submodel_identifier,
                    "attachment",
                    f"version {version}".encode(),
                    file_name="attachment.txt",
                    content_type="text/plain",
                )
                if version < last:
                    submodel_repository.delete_file_by_path(
                        self.server(), submodel_identifier, "attachment"
                    )

        self.run_concurrently(
            [patch_values, patch, patch_metadata, replace, add, remove, upload]
        )

        stored = client_submodel_repository.get_submodel_by_id(
            self.server(), submodel_identifier
        )
        by_id_short = {
            element.id_short: element
            for element in stored.over_submodel_elements_or_empty()
        }

        def value_of(id_short: str) -> Optional[str]:
            element = by_id_short.get(id_short)
            assert isinstance(element, aas_types.Property), by_id_short
            return element.value

        self.assertEqual(str(last), value_of("patched_value"))
        self.assertEqual(str(last), value_of("patched"))
        self.assertEqual(str(last), value_of("replaced"))
        self.assertEqual(f"category{last}", by_id_short["patched_metadata"].category)
        self.assertNotIn("removed", by_id_short)

        added = by_id_short["added"]
        assert isinstance(added, aas_types.SubmodelElementCollection)
        self.assertEqual(
            {f"item{version}" for version in range(last + 1)},
            {item.id_short for item in added.over_value_or_empty()},
        )

        with client_submodel_repository.get_file_by_path(
            self.server(), submodel_identifier, "attachment"
        ) as download:
            content = io.BytesIO()
            download.write_to(content)
        self.assertEqual(f"version {last}".encode(), content.getvalue())

    def test_changes_of_the_whole_submodel(self) -> None:
        submodel_identifier = self.unique_submodel_identifier()
        submodel_repository.post_submodel(
            self.server(),
            aas_types.Submodel(
                id=submodel_identifier,
                id_short="whole",
                submodel_elements=[_int_property("speed", 0)],
            ),
        )

        def change() -> None:
            submodel_repository.patch_submodel_by_id(
                self.server(),
                submodel_identifier,
                aas_types.Submodel(
                    id=submodel_identifier,
                    id_short="whole",
                    submodel_elements=[_int_property("speed", 1)],
                ),
            )
            submodel_repository.patch_submodel_by_id_value_only(
                self.server(),
                submodel_identifier,
                aas_types.Submodel(
                    id=submodel_identifier,
                    submodel_elements=[_int_property("speed", 2)],
                ),
            )
            submodel_repository.patch_submodel_by_id_metadata(
                self.server(),
                submodel_identifier,
                aas_types.SubmodelMetadata(
                    id=submodel_identifier, id_short="whole", category="PARAMETER"
                ),
            )

        self.read_while(
            lambda server: submodel_repository.get_submodel_by_id(
                server, submodel_identifier
            ),
            [change],
        )

        stored = client_submodel_repository.get_submodel_by_id(
            self.server(), submodel_identifier
        )
        self.assertEqual("PARAMETER", stored.category)
        (speed,) = stored.over_submodel_elements_or_empty()
        assert isinstance(speed, aas_types.Property)
        self.assertEqual("2", speed.value)


if __name__ == "__main__":
    unittest.main()
