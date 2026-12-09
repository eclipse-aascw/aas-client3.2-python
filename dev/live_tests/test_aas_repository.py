# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the AAS Repository API against a live server through the testing client."""

import base64
import contextlib
import datetime
import io
import json
import tempfile
import time
import unittest
import uuid
from typing import Any, Final, List, Optional, Tuple

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

import live_tests.common as live_tests_common
from aas_client3_2 import errors
from aas_testing_client3_2 import _checks
from aas_testing_client3_2 import aas_repository
from aas_testing_client3_2 import submodel_repository


def _shell(
    aas_identifier: str,
    id_short: Optional[str] = None,
    specific_asset_ids: Optional[List[aas_types.SpecificAssetID]] = None,
) -> aas_types.AssetAdministrationShell:
    return aas_types.AssetAdministrationShell(
        id=aas_identifier,
        id_short=id_short,
        asset_information=aas_types.AssetInformation(
            asset_kind=aas_types.AssetKind.INSTANCE,
            global_asset_id=f"urn:example:asset:{uuid.uuid4()}",
            specific_asset_ids=specific_asset_ids,
        ),
    )


def _submodel_reference(submodel_identifier: str) -> aas_types.Reference:
    return aas_types.Reference(
        type=aas_types.ReferenceTypes.MODEL_REFERENCE,
        keys=[
            aas_types.Key(type=aas_types.KeyTypes.SUBMODEL, value=submodel_identifier)
        ],
    )


def _unique_id_short() -> str:
    # NOTE (mristin):
    # An ID-short must start with a letter, and contain only letters, digits and
    # underscores.
    return "shell_" + uuid.uuid4().hex


class TestAasRepository(unittest.TestCase):
    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.AAS_REPOSITORY_URL_VARIABLE
        )

    def _post(
        self, shell: aas_types.AssetAdministrationShell
    ) -> aas_types.AssetAdministrationShell:
        """Create :paramref:`shell`, and delete it after the test."""
        created = aas_repository.post_asset_administration_shell(self.server, shell)
        self.addCleanup(self._delete_if_exists, shell.id)
        return created

    def _delete_if_exists(self, aas_identifier: str) -> None:
        with contextlib.suppress(errors.NotFound):
            aas_repository.delete_asset_administration_shell_by_id(
                self.server, aas_identifier
            )

    def test_round_trip(self) -> None:
        aas_identifier = live_tests_common.unique_identifier("aas")
        shell = _shell(aas_identifier, id_short=_unique_id_short())

        self._post(shell)

        got = aas_repository.get_asset_administration_shell_by_id(
            self.server, aas_identifier
        )
        self.assertEqual(
            aas_jsonization.to_jsonable(shell), aas_jsonization.to_jsonable(got)
        )

        aas_repository.get_asset_administration_shell_by_id_reference(
            self.server, aas_identifier
        )

    def test_put_creates_and_then_updates(self) -> None:
        aas_identifier = live_tests_common.unique_identifier("aas")
        self.addCleanup(self._delete_if_exists, aas_identifier)

        # NOTE (mristin):
        # We call the private functions of the testing client to see the status
        # codes, which distinguish between creating (201) and updating (204).
        created = aas_repository._put_asset_administration_shell_by_id(
            self.server, aas_identifier, _shell(aas_identifier)
        )
        self.assertEqual(201, created.response.status_code)

        updated_shell = _shell(aas_identifier, id_short=_unique_id_short())
        updated = aas_repository._put_asset_administration_shell_by_id(
            self.server, aas_identifier, updated_shell
        )
        self.assertEqual(204, updated.response.status_code)

        got = aas_repository.get_asset_administration_shell_by_id(
            self.server, aas_identifier
        )
        self.assertEqual(updated_shell.id_short, got.id_short)

    def test_post_existing_shell_conflicts(self) -> None:
        aas_identifier = live_tests_common.unique_identifier("aas")
        self._post(_shell(aas_identifier))

        with self.assertRaises(errors.Conflict):
            aas_repository.post_asset_administration_shell(
                self.server, _shell(aas_identifier)
            )

    def test_delete(self) -> None:
        aas_identifier = live_tests_common.unique_identifier("aas")
        aas_repository.post_asset_administration_shell(
            self.server, _shell(aas_identifier)
        )

        aas_repository.delete_asset_administration_shell_by_id(
            self.server, aas_identifier
        )

        with self.assertRaises(errors.NotFound):
            aas_repository.get_asset_administration_shell_by_id(
                self.server, aas_identifier
            )

    def test_missing_shell_is_not_found_with_a_result(self) -> None:
        aas_identifier = live_tests_common.unique_identifier("aas")

        with self.assertRaises(errors.NotFound) as context:
            aas_repository.get_asset_administration_shell_by_id(
                self.server, aas_identifier
            )

        # NOTE (mristin):
        # The specification defines the body of the error responses as a Result.
        self.assertIsNotNone(
            context.exception.result,
            f"Expected a Result in the body, but got: {context.exception.response.body!r}",
        )

        with self.assertRaises(errors.NotFound):
            aas_repository.delete_asset_administration_shell_by_id(
                self.server, aas_identifier
            )

    def _put_and_get_asset_information(
        self,
        initial: aas_types.AssetInformation,
        replacement: aas_types.AssetInformation,
    ) -> None:
        """Replace the asset information, and check that it was stored as sent."""
        aas_identifier = live_tests_common.unique_identifier("aas")
        shell = _shell(aas_identifier)
        shell.asset_information = initial
        self._post(shell)

        aas_repository.put_asset_information(self.server, aas_identifier, replacement)

        got = aas_repository.get_asset_information(self.server, aas_identifier)
        self.assertEqual(
            aas_jsonization.to_jsonable(replacement), aas_jsonization.to_jsonable(got)
        )

    def _put_and_get_asset_kind(
        self, initial_kind: aas_types.AssetKind, new_kind: aas_types.AssetKind
    ) -> None:
        """Change the asset kind, and check that it was stored."""
        self._put_and_get_asset_information(
            aas_types.AssetInformation(
                asset_kind=initial_kind, global_asset_id="urn:example:a"
            ),
            aas_types.AssetInformation(
                asset_kind=new_kind, global_asset_id="urn:example:a"
            ),
        )

    def test_put_asset_information_changes_the_asset_kind(self) -> None:
        for initial_kind in aas_types.AssetKind:
            for new_kind in aas_types.AssetKind:
                with self.subTest(initial_kind=initial_kind, new_kind=new_kind):
                    self._put_and_get_asset_kind(initial_kind, new_kind)

    def test_put_asset_information_replaces_the_omitted_properties(self) -> None:
        # NOTE (mristin):
        # A PUT replaces the resource, so the properties which are not in
        # the replacement must not be stored anymore.
        self._put_and_get_asset_information(
            aas_types.AssetInformation(
                asset_kind=aas_types.AssetKind.INSTANCE,
                global_asset_id="urn:example:asset:1",
                asset_type="urn:example:asset-type",
                specific_asset_ids=[
                    aas_types.SpecificAssetID(name="serialNumber", value="1234")
                ],
            ),
            aas_types.AssetInformation(
                asset_kind=aas_types.AssetKind.INSTANCE,
                global_asset_id="urn:example:asset:2",
            ),
        )

    def test_submodel_references(self) -> None:
        aas_identifier = live_tests_common.unique_identifier("aas")
        self._post(_shell(aas_identifier))

        submodel_identifiers = [
            live_tests_common.unique_identifier("sm") for _ in range(3)
        ]
        for submodel_identifier in submodel_identifiers:
            aas_repository.post_submodel_reference(
                self.server, aas_identifier, _submodel_reference(submodel_identifier)
            )

        def listed() -> List[str]:
            return [
                reference.keys[0].value
                for reference in live_tests_common.iterate(
                    lambda cursor: aas_repository.get_all_submodel_references(
                        self.server, aas_identifier, limit=1, cursor=cursor
                    )
                )
            ]

        self.assertEqual(submodel_identifiers, listed())

        aas_repository.delete_submodel_reference(
            self.server, aas_identifier, submodel_identifiers[1]
        )
        self.assertEqual([submodel_identifiers[0], submodel_identifiers[2]], listed())

        with self.assertRaises(errors.NotFound):
            aas_repository.delete_submodel_reference(
                self.server, aas_identifier, submodel_identifiers[1]
            )

    def test_pagination_with_id_short(self) -> None:
        id_short = _unique_id_short()
        aas_identifiers = sorted(
            live_tests_common.unique_identifier("aas") for _ in range(3)
        )
        for aas_identifier in aas_identifiers:
            self._post(_shell(aas_identifier, id_short=id_short))

        got = [
            shell.id
            for shell in live_tests_common.iterate(
                lambda cursor: aas_repository.get_all_asset_administration_shells(
                    self.server, id_short=id_short, limit=1, cursor=cursor
                )
            )
        ]
        self.assertEqual(aas_identifiers, sorted(got))

        references = [
            reference.keys[0].value
            for reference in live_tests_common.iterate(
                lambda cursor: aas_repository.get_all_asset_administration_shells_reference(
                    self.server, id_short=id_short, limit=2, cursor=cursor
                )
            )
        ]
        self.assertEqual(aas_identifiers, sorted(references))

    def test_filter_by_asset_ids(self) -> None:
        asset_id = aas_types.SpecificAssetID(
            name="serialNumber", value=str(uuid.uuid4())
        )
        aas_identifier = live_tests_common.unique_identifier("aas")
        self._post(_shell(aas_identifier, specific_asset_ids=[asset_id]))
        self._post(_shell(live_tests_common.unique_identifier("aas")))

        page = aas_repository.get_all_asset_administration_shells(
            self.server, asset_ids=[asset_id]
        )
        self.assertEqual(
            [aas_identifier], [shell.id for shell in page.over_result_or_empty()]
        )

    def _post_with_created_at(self, id_short: str) -> str:
        """
        Create a shell whose administrative information tells when it was created.

        Part 1 defines ``createdAt`` as data of the model, and does not say
        whether a server should filter by it or by the time when it stored the
        shell. We set it to a date in the past, so that the filters with the dates
        far in the past and in the future give the same results in both readings.
        Hence the clocks of the server and the tests need not be synchronized
        either.
        """
        aas_identifier = live_tests_common.unique_identifier("aas")
        shell = _shell(aas_identifier, id_short=id_short)
        shell.administration = aas_types.AdministrativeInformation(
            created_at="2026-01-01T00:00:00Z", updated_at="2026-01-01T00:00:00Z"
        )
        self._post(shell)
        return aas_identifier

    @live_tests_common.since_version(3, 2, "The filter createdFrom of the shells")
    def test_filter_by_created_from(self) -> None:
        id_short = _unique_id_short()
        aas_identifier = self._post_with_created_at(id_short)

        past = aas_repository.get_all_asset_administration_shells(
            self.server,
            id_short=id_short,
            created_from=datetime.datetime(2000, 1, 1, tzinfo=datetime.timezone.utc),
        )
        self.assertEqual(
            [aas_identifier], [shell.id for shell in past.over_result_or_empty()]
        )

        future = aas_repository.get_all_asset_administration_shells(
            self.server,
            id_short=id_short,
            created_from=datetime.datetime(2100, 1, 1, tzinfo=datetime.timezone.utc),
        )
        self.assertEqual([], list(future.over_result_or_empty()))

    @live_tests_common.since_version(
        3, 2, "The filter createdFrom of the references to the shells"
    )
    def test_filter_references_by_created_from(self) -> None:
        id_short = _unique_id_short()
        aas_identifier = self._post_with_created_at(id_short)

        past = aas_repository.get_all_asset_administration_shells_reference(
            self.server,
            id_short=id_short,
            created_from=datetime.datetime(2000, 1, 1, tzinfo=datetime.timezone.utc),
        )
        self.assertEqual(
            [aas_identifier],
            [reference.keys[0].value for reference in past.over_result_or_empty()],
        )

        future = aas_repository.get_all_asset_administration_shells_reference(
            self.server,
            id_short=id_short,
            created_from=datetime.datetime(2100, 1, 1, tzinfo=datetime.timezone.utc),
        )
        self.assertEqual([], list(future.over_result_or_empty()))


class TestThumbnail(unittest.TestCase):
    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.AAS_REPOSITORY_URL_VARIABLE
        )

        self.aas_identifier = live_tests_common.unique_identifier("aas")
        aas_repository.post_asset_administration_shell(
            self.server, _shell(self.aas_identifier)
        )
        self.addCleanup(self._delete_if_exists)

    def _delete_if_exists(self) -> None:
        with contextlib.suppress(errors.NotFound):
            aas_repository.delete_asset_administration_shell_by_id(
                self.server, self.aas_identifier
            )

    def _download(self) -> bytes:
        with aas_repository.get_thumbnail(self.server, self.aas_identifier) as download:
            destination = io.BytesIO()
            download.write_to(destination)
            return destination.getvalue()

    def test_round_trip(self) -> None:
        content = b"\x89PNG\r\n\x1a\nthumbnail"
        aas_repository.put_thumbnail(
            self.server,
            self.aas_identifier,
            content,
            file_name="thumbnail.png",
            content_type="image/png",
        )

        with aas_repository.get_thumbnail(self.server, self.aas_identifier) as download:
            self.assertEqual("image/png", download.content_type)
            self.assertEqual("thumbnail.png", download.file_name)
            self.assertEqual(content, b"".join(download.iter_chunks()))

        asset_information = aas_repository.get_asset_information(
            self.server, self.aas_identifier
        )
        self.assertIsNotNone(asset_information.default_thumbnail)

    def test_larger_than_a_chunk_from_a_file(self) -> None:
        content = bytes(range(256)) * 1024
        with tempfile.SpooledTemporaryFile(max_size=1024) as fid:
            fid.write(content)
            fid.seek(0)
            aas_repository.put_thumbnail(
                self.server,
                self.aas_identifier,
                fid,
                file_name="large.png",
                content_type="image/png",
            )

        self.assertEqual(content, self._download())

    def test_replace(self) -> None:
        for content in [b"first", b"second"]:
            aas_repository.put_thumbnail(
                self.server,
                self.aas_identifier,
                content,
                file_name="thumbnail.png",
                content_type="image/png",
            )
            self.assertEqual(content, self._download())

    def test_non_ascii_file_name(self) -> None:
        aas_repository.put_thumbnail(
            self.server,
            self.aas_identifier,
            b"x",
            file_name="vorschau-größe.png",
            content_type="image/png",
        )
        with aas_repository.get_thumbnail(self.server, self.aas_identifier) as download:
            self.assertEqual("vorschau-größe.png", download.file_name)

    def test_delete(self) -> None:
        aas_repository.put_thumbnail(
            self.server,
            self.aas_identifier,
            b"x",
            file_name="thumbnail.png",
            content_type="image/png",
        )
        aas_repository.delete_thumbnail(self.server, self.aas_identifier)

        with (
            self.assertRaises(errors.NotFound),
            aas_repository.get_thumbnail(self.server, self.aas_identifier),
        ):
            self.fail("No download is expected after the deletion")

    def test_get_without_a_thumbnail(self) -> None:
        with (
            self.assertRaises(errors.NotFound),
            aas_repository.get_thumbnail(self.server, self.aas_identifier),
        ):
            self.fail("No download is expected without a thumbnail")

    def test_get_of_an_unknown_shell(self) -> None:
        with (
            self.assertRaises(errors.NotFound),
            aas_repository.get_thumbnail(
                self.server, live_tests_common.unique_identifier("aas")
            ),
        ):
            self.fail("No download is expected for an unknown shell")

    def test_upload_without_a_file_name(self) -> None:
        aas_repository.put_thumbnail(
            self.server, self.aas_identifier, b"x", content_type="image/png"
        )
        self.assertEqual(b"x", self._download())


def _payload_of(jws: str) -> Any:
    """Decode the payload of :paramref:`jws` without verifying the signature."""
    segment = jws.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))


def _now_between_changes() -> datetime.datetime:
    """
    Give the current time, with a margin to the changes before and after it.

    NOTE (mristin):
    We compare the time of the test machine with the times which the server
    records, so the clocks must agree within the margin. That holds for the servers
    in Docker on the same machine.
    """
    time.sleep(0.5)
    now = datetime.datetime.now(tz=datetime.timezone.utc)
    time.sleep(0.5)
    return now


@live_tests_common.since_version(3, 2, "$history and $signed of the shells")
class TestHistoryAndSigned(unittest.TestCase):
    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.AAS_REPOSITORY_URL_VARIABLE
        )
        self.aas_identifier = live_tests_common.unique_identifier("aas")
        self.shell = _shell(self.aas_identifier, id_short="first")

    def _post(self) -> None:
        aas_repository.post_asset_administration_shell(self.server, self.shell)
        self.addCleanup(self._delete_if_exists)

    def _delete_if_exists(self) -> None:
        with contextlib.suppress(errors.NotFound):
            aas_repository.delete_asset_administration_shell_by_id(
                self.server, self.aas_identifier
            )

    def _id_short_at(self, date: Optional[datetime.datetime]) -> Optional[str]:
        return aas_repository.get_asset_administration_shell_version_by_id_and_date(
            self.server, self.aas_identifier, date=date
        ).id_short

    def test_versions_by_date(self) -> None:
        self._post()
        first = _now_between_changes()

        self.shell.id_short = "second"
        aas_repository.put_asset_administration_shell_by_id(
            self.server, self.aas_identifier, self.shell
        )
        second = _now_between_changes()

        self.assertEqual("first", self._id_short_at(first))
        self.assertEqual("second", self._id_short_at(second))

    def test_version_after_the_deletion(self) -> None:
        self._post()
        first = _now_between_changes()

        aas_repository.delete_asset_administration_shell_by_id(
            self.server, self.aas_identifier
        )
        after = _now_between_changes()

        self.assertEqual("first", self._id_short_at(first))
        with self.assertRaises(errors.NotFound):
            self._id_short_at(after)

    def test_latest_version_without_a_date(self) -> None:
        self._post()
        self.assertEqual("first", self._id_short_at(None))

    def test_signed(self) -> None:
        self._post()
        jws = aas_repository.get_asset_administration_shell_by_id_signed(
            self.server, self.aas_identifier
        )
        self.assertEqual(aas_jsonization.to_jsonable(self.shell), _payload_of(jws))

    def test_signed_of_an_unknown_shell(self) -> None:
        with self.assertRaises(errors.NotFound):
            aas_repository.get_asset_administration_shell_by_id_signed(
                self.server, live_tests_common.unique_identifier("aas")
            )


@live_tests_common.since_version(3, 2, "$recent-changes of the shells")
class TestRecentChanges(unittest.TestCase):
    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.AAS_REPOSITORY_URL_VARIABLE
        )
        self.id_short = _unique_id_short()

    # NOTE (mristin):
    # Part 1 defines createdAt and updatedAt of the administrative information as
    # data of the model, and Part 2 does not say whether a server records them
    # itself. According to the maintainers of BaSyx Go, the API task force decided
    # that they are the data of the users, which a generic server does not set
    # (see https://github.com/eclipse-basyx/basyx-go-components/issues/821).
    # The filters createdFrom and updatedFrom, and $recent-changes, therefore leave
    # out the identifiables without them. We set them to the dates in the past, so
    # that the clocks of the server and the tests need not agree.
    def _post(self, updated_at: str = "2026-01-01T00:00:00Z") -> str:
        aas_identifier = live_tests_common.unique_identifier("aas")
        shell = _shell(aas_identifier, id_short=self.id_short)
        shell.administration = aas_types.AdministrativeInformation(
            created_at="2026-01-01T00:00:00Z", updated_at=updated_at
        )
        aas_repository.post_asset_administration_shell(self.server, shell)
        self.addCleanup(
            aas_repository.delete_asset_administration_shell_by_id,
            self.server,
            aas_identifier,
        )
        return aas_identifier

    def _identifiers(
        self,
        created_from: Optional[datetime.datetime] = None,
        updated_from: Optional[datetime.datetime] = None,
    ) -> List[str]:
        page = aas_repository.get_all_asset_administration_shells_recent_changes(
            self.server,
            id_short=self.id_short,
            created_from=created_from,
            updated_from=updated_from,
        )
        return sorted(change.id for change in page.over_result_or_empty())

    def test_change_gives_the_asset(self) -> None:
        aas_identifier = self._post()

        page = aas_repository.get_all_asset_administration_shells_recent_changes(
            self.server, id_short=self.id_short
        )
        (change,) = page.over_result_or_empty()
        self.assertEqual(aas_identifier, change.id)
        self.assertIsNotNone(change.global_asset_id)

    def test_filter_by_dates(self) -> None:
        unchanged = self._post()
        updated = self._post(updated_at="2026-06-01T00:00:00Z")

        def utc(year: int, month: int = 1) -> datetime.datetime:
            return datetime.datetime(year, month, 1, tzinfo=datetime.timezone.utc)

        self.assertEqual(
            sorted([unchanged, updated]), self._identifiers(created_from=utc(2000))
        )
        self.assertEqual([], self._identifiers(created_from=utc(2100)))
        self.assertEqual([updated], self._identifiers(updated_from=utc(2026, 3)))
        self.assertEqual(
            [updated],
            self._identifiers(created_from=utc(2100), updated_from=utc(2026, 3)),
        )

    def test_pagination(self) -> None:
        aas_identifiers = sorted(self._post() for _ in range(3))

        got = [
            change.id
            for change in live_tests_common.iterate(
                lambda cursor: (
                    aas_repository.get_all_asset_administration_shells_recent_changes(
                        self.server, id_short=self.id_short, limit=1, cursor=cursor
                    )
                )
            )
        ]
        self.assertEqual(aas_identifiers, sorted(got))


if __name__ == "__main__":
    unittest.main()


class TestQuery(unittest.TestCase):
    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.AAS_REPOSITORY_URL_VARIABLE
        )
        self.id_short = _unique_id_short()
        self.condition = aas_types.EqualComparison(
            eq=(
                aas_types.FieldOperand(field="$aas#idShort"),
                aas_types.StringLiteral(str_val=self.id_short),
            )
        )

    def _post(
        self, id_short: Optional[str] = None
    ) -> aas_types.AssetAdministrationShell:
        shell = _shell(
            live_tests_common.unique_identifier("aas"),
            id_short=id_short if id_short is not None else self.id_short,
        )
        aas_repository.post_asset_administration_shell(self.server, shell)
        self.addCleanup(
            aas_repository.delete_asset_administration_shell_by_id,
            self.server,
            shell.id,
        )
        return shell

    def test_query_by_id_short(self) -> None:
        shell = self._post()
        self._post(id_short=_unique_id_short())

        page = aas_repository.query_asset_administration_shells(
            self.server, aas_types.Query(condition=self.condition)
        )
        self.assertEqual(
            [aas_jsonization.to_jsonable(shell)],
            [aas_jsonization.to_jsonable(got) for got in page.over_result_or_empty()],
        )

    def test_query_ids(self) -> None:
        aas_identifiers = sorted(self._post().id for _ in range(2))

        page = aas_repository.query_asset_administration_shell_ids(
            self.server,
            aas_types.Query(select=aas_types.QuerySelect.ID, condition=self.condition),
        )
        self.assertEqual(aas_identifiers, sorted(page.over_result_or_empty()))

    def test_pagination(self) -> None:
        aas_identifiers = sorted(self._post().id for _ in range(3))

        query = aas_types.Query(condition=self.condition)
        got = sorted(
            shell.id
            for shell in live_tests_common.iterate(
                lambda cursor: aas_repository.query_asset_administration_shells(
                    self.server, query, limit=1, cursor=cursor
                )
            )
        )
        self.assertEqual(aas_identifiers, got)

        ids_query = aas_types.Query(
            select=aas_types.QuerySelect.ID, condition=self.condition
        )
        got_ids = sorted(
            live_tests_common.iterate(
                lambda cursor: aas_repository.query_asset_administration_shell_ids(
                    self.server, ids_query, limit=1, cursor=cursor
                )
            )
        )
        self.assertEqual(aas_identifiers, got_ids)

    def test_fields_of_the_asset_information(self) -> None:
        shell = _shell(
            live_tests_common.unique_identifier("aas"),
            id_short=self.id_short,
            specific_asset_ids=[
                aas_types.SpecificAssetID(name="serialNumber", value="1234")
            ],
        )
        aas_repository.post_asset_administration_shell(self.server, shell)
        self.addCleanup(
            aas_repository.delete_asset_administration_shell_by_id,
            self.server,
            shell.id,
        )
        assert shell.asset_information.global_asset_id is not None

        def eq(field: str, value: str) -> aas_types.EqualComparison:
            return aas_types.EqualComparison(
                eq=(
                    aas_types.FieldOperand(field=field),
                    aas_types.StringLiteral(str_val=value),
                )
            )

        cases: List[Tuple[str, aas_types.LogicalExpression, bool]] = [
            ("id", eq("$aas#id", shell.id), True),
            (
                "global asset ID",
                eq(
                    "$aas#assetInformation.globalAssetId",
                    shell.asset_information.global_asset_id,
                ),
                True,
            ),
            (
                "asset kind",
                eq("$aas#assetInformation.assetKind", "Instance"),
                True,
            ),
            (
                "asset kind other",
                eq("$aas#assetInformation.assetKind", "Type"),
                False,
            ),
            (
                "specific asset ID",
                aas_types.MatchClause(
                    match_operands=[
                        eq(
                            "$aas#assetInformation.specificAssetIds[].name",
                            "serialNumber",
                        ),
                        eq("$aas#assetInformation.specificAssetIds[].value", "1234"),
                    ]
                ),
                True,
            ),
            (
                "specific asset ID with another value",
                aas_types.MatchClause(
                    match_operands=[
                        eq(
                            "$aas#assetInformation.specificAssetIds[].name",
                            "serialNumber",
                        ),
                        eq("$aas#assetInformation.specificAssetIds[].value", "9"),
                    ]
                ),
                False,
            ),
        ]
        for name, condition, expected in cases:
            with self.subTest(case=name):
                page = aas_repository.query_asset_administration_shell_ids(
                    self.server,
                    aas_types.Query(
                        select=aas_types.QuerySelect.ID,
                        condition=aas_types.AndExpression(
                            and_operands=[self.condition, condition]
                        ),
                    ),
                )
                self.assertEqual(
                    [shell.id] if expected else [], list(page.over_result_or_empty())
                )


#: Address of the operation delegate in the network namespace of the repository;
#: see the services operation_delegate and aas_operation_delegate in
#: docker/docker-compose.yml
_OPERATION_DELEGATE_URL: Final[str] = "http://127.0.0.1:8081"


def _int_property(id_short: Optional[str], value: Optional[str]) -> aas_types.Property:
    return aas_types.Property(
        id_short=id_short, value_type=aas_types.DataTypeDefXSD.INT, value=value
    )


def _echo_operation() -> aas_types.Operation:
    """Build an operation which the repository delegates to the echo behavior."""
    return aas_types.Operation(
        id_short="echo",
        qualifiers=[
            aas_types.Qualifier(
                type="invocationDelegation",
                value_type=aas_types.DataTypeDefXSD.STRING,
                value=f"{_OPERATION_DELEGATE_URL}/echo",
            )
        ],
        input_variables=[
            aas_types.OperationVariable(value=_int_property("count", None))
        ],
        # NOTE (mristin):
        # The delegate gives the argument "count" back as "countOut".
        output_variables=[
            aas_types.OperationVariable(value=_int_property("countOut", None))
        ],
    )


class TestSuperpaths(unittest.TestCase):
    """
    Test the operations on a submodel through the shell which refers to it.

    Part 2 defines the superpaths only as the combination of the interfaces, so we
    check that every operation through the shell behaves as the operation of
    the Submodel Repository on the same submodel.
    """

    #: How long we wait at most for an asynchronous invocation to finish
    _DEADLINE_SECONDS = 15.0

    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.AAS_REPOSITORY_URL_VARIABLE
        )
        self.submodel_server = live_tests_common.server_from_environment(
            self, live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE
        )

        self.submodel_identifier = live_tests_common.unique_identifier("sm")
        self.submodel = aas_types.Submodel(
            id=self.submodel_identifier,
            id_short=_unique_id_short(),
            submodel_elements=[
                _int_property("speed", "1"),
                _int_property("temperature", "20"),
                aas_types.File(
                    id_short="manual", content_type="text/plain", value="manual.txt"
                ),
                _echo_operation(),
            ],
        )
        submodel_repository.post_submodel(self.submodel_server, self.submodel)
        self.addCleanup(self._delete_submodel_if_exists, self.submodel_identifier)

        self.aas_identifier = live_tests_common.unique_identifier("aas")
        aas_repository.post_asset_administration_shell(
            self.server,
            aas_types.AssetAdministrationShell(
                id=self.aas_identifier,
                asset_information=aas_types.AssetInformation(
                    asset_kind=aas_types.AssetKind.INSTANCE,
                    global_asset_id=f"urn:example:asset:{uuid.uuid4()}",
                ),
                submodels=[_submodel_reference(self.submodel_identifier)],
            ),
        )
        self.addCleanup(
            aas_repository.delete_asset_administration_shell_by_id,
            self.server,
            self.aas_identifier,
        )

    def _delete_submodel_if_exists(self, submodel_identifier: str) -> None:
        with contextlib.suppress(errors.NotFound):
            submodel_repository.delete_submodel_by_id(
                self.submodel_server, submodel_identifier
            )

    def _value_of(self, id_short_path: str) -> aas_types.JsonValue:
        """Read the value directly from the Submodel Repository."""
        return submodel_repository.get_submodel_element_by_path_value_only(
            self.submodel_server, self.submodel_identifier, id_short_path
        )

    def test_reads_give_the_same_as_the_submodel_repository(self) -> None:
        a, s = self.aas_identifier, self.submodel_identifier
        aas, sm, server, sm_server = (
            aas_repository,
            submodel_repository,
            self.server,
            self.submodel_server,
        )

        cases: List[Tuple[str, Any, Any]] = [
            (
                "submodel",
                aas.get_submodel_by_id(server, a, s),
                sm.get_submodel_by_id(sm_server, s),
            ),
            (
                "metadata",
                aas.get_submodel_by_id_metadata(server, a, s),
                sm.get_submodel_by_id_metadata(sm_server, s),
            ),
            (
                "value",
                aas.get_submodel_by_id_value_only(server, a, s),
                sm.get_submodel_by_id_value_only(sm_server, s),
            ),
            (
                "reference",
                aas.get_submodel_by_id_reference(server, a, s),
                sm.get_submodel_by_id_reference(sm_server, s),
            ),
            (
                "paths",
                aas.get_submodel_by_id_path(server, a, s),
                sm.get_submodel_by_id_path(sm_server, s),
            ),
            (
                "elements",
                aas.get_all_submodel_elements(server, a, s),
                sm.get_all_submodel_elements(sm_server, s),
            ),
            (
                "values of the elements",
                aas.get_all_submodel_elements_value_only(server, a, s),
                sm.get_all_submodel_elements_value_only(sm_server, s),
            ),
            (
                "references of the elements",
                aas.get_all_submodel_elements_reference(server, a, s),
                sm.get_all_submodel_elements_reference(sm_server, s),
            ),
            (
                "paths of the elements",
                aas.get_all_submodel_elements_path(server, a, s),
                sm.get_all_submodel_elements_path(sm_server, s),
            ),
            (
                "element",
                aas.get_submodel_element_by_path(server, a, s, "speed"),
                sm.get_submodel_element_by_path(sm_server, s, "speed"),
            ),
            (
                "metadata of the element",
                aas.get_submodel_element_by_path_metadata(server, a, s, "speed"),
                sm.get_submodel_element_by_path_metadata(sm_server, s, "speed"),
            ),
            (
                "value of the element",
                aas.get_submodel_element_by_path_value_only(server, a, s, "speed"),
                sm.get_submodel_element_by_path_value_only(sm_server, s, "speed"),
            ),
            (
                "reference of the element",
                aas.get_submodel_element_by_path_reference(server, a, s, "speed"),
                sm.get_submodel_element_by_path_reference(sm_server, s, "speed"),
            ),
            (
                "path of the element",
                aas.get_submodel_element_by_path_path(server, a, s, "speed"),
                sm.get_submodel_element_by_path_path(sm_server, s, "speed"),
            ),
        ]

        def comparable(value: Any) -> Any:
            if isinstance(value, aas_types.Class):
                return _checks.canonical(value)
            return value

        for name, got, expected in cases:
            with self.subTest(case=name):
                self.assertEqual(comparable(expected), comparable(got))

    def test_submodel_not_referred_by_the_shell(self) -> None:
        # NOTE (mristin):
        # The submodel exists in the repository, but the shell does not refer to
        # it, so it is not a submodel of the shell.
        other = aas_types.Submodel(id=live_tests_common.unique_identifier("sm"))
        submodel_repository.post_submodel(self.submodel_server, other)
        self.addCleanup(self._delete_submodel_if_exists, other.id)

        with self.assertRaises(errors.NotFound):
            aas_repository.get_submodel_by_id(
                self.server, self.aas_identifier, other.id
            )

    def test_writes_of_the_elements(self) -> None:
        a, s = self.aas_identifier, self.submodel_identifier

        aas_repository.put_submodel_element_by_path(
            self.server, a, s, "speed", _int_property("speed", "2")
        )
        self.assertEqual(2.0, self._value_of("speed"))

        aas_repository.patch_submodel_element_value_by_path(
            self.server, a, s, "speed", _int_property("speed", "3")
        )
        self.assertEqual(3.0, self._value_of("speed"))

        aas_repository.patch_submodel_element_value_by_path_value_only(
            self.server, a, s, "speed", _int_property("speed", "4")
        )
        self.assertEqual(4.0, self._value_of("speed"))

        aas_repository.post_submodel_element(
            self.server, a, s, _int_property("pressure", "7")
        )
        self.assertEqual(7.0, self._value_of("pressure"))

        aas_repository.delete_submodel_element_by_path(self.server, a, s, "pressure")
        with self.assertRaises(errors.NotFound):
            self._value_of("pressure")

    def test_post_into_a_collection(self) -> None:
        a, s = self.aas_identifier, self.submodel_identifier
        aas_repository.post_submodel_element(
            self.server, a, s, aas_types.SubmodelElementCollection(id_short="motor")
        )
        aas_repository.post_submodel_element_by_path(
            self.server, a, s, "motor", _int_property("rpm", "900")
        )
        self.assertEqual(900.0, self._value_of("motor.rpm"))

    def test_writes_of_the_submodel(self) -> None:
        a, s = self.aas_identifier, self.submodel_identifier

        changed = aas_types.Submodel(
            id=s,
            id_short=self.submodel.id_short,
            submodel_elements=[_int_property("speed", "8")],
        )
        aas_repository.put_submodel_by_id(self.server, a, s, changed)
        self.assertEqual(8.0, self._value_of("speed"))

        aas_repository.patch_submodel(
            self.server,
            a,
            s,
            aas_types.Submodel(
                id=s,
                id_short=self.submodel.id_short,
                submodel_elements=[_int_property("speed", "9")],
            ),
        )
        self.assertEqual(9.0, self._value_of("speed"))

        aas_repository.patch_submodel_by_id_value_only(
            self.server,
            a,
            s,
            aas_types.Submodel(id=s, submodel_elements=[_int_property("speed", "10")]),
        )
        self.assertEqual(10.0, self._value_of("speed"))

        aas_repository.patch_submodel_by_id_metadata(
            self.server,
            a,
            s,
            aas_types.SubmodelMetadata(
                id=s, id_short=self.submodel.id_short, category="PARAMETER"
            ),
        )
        got = submodel_repository.get_submodel_by_id_metadata(self.submodel_server, s)
        self.assertEqual("PARAMETER", got.category)

    def test_delete_the_submodel(self) -> None:
        aas_repository.delete_submodel_by_id(
            self.server, self.aas_identifier, self.submodel_identifier
        )

        # NOTE (mristin):
        # Part 2 does not say whether deleting through the shell also removes
        # the reference of the shell, so we only check that the submodel is gone
        # from the shell.
        with self.assertRaises(errors.NotFound):
            aas_repository.get_submodel_by_id(
                self.server, self.aas_identifier, self.submodel_identifier
            )

    def test_upload_and_delete_the_attachment(self) -> None:
        a, s = self.aas_identifier, self.submodel_identifier

        aas_repository.put_file_by_path(
            self.server,
            a,
            s,
            "manual",
            b"Read me.",
            file_name="manual.txt",
            content_type="text/plain",
        )

        with submodel_repository.get_file_by_path(
            self.submodel_server, s, "manual"
        ) as download:
            content = io.BytesIO()
            download.write_to(content)
        self.assertEqual(b"Read me.", content.getvalue())

        aas_repository.delete_file_by_path(self.server, a, s, "manual")
        with (
            self.assertRaises(errors.NotFound),
            submodel_repository.get_file_by_path(self.submodel_server, s, "manual"),
        ):
            pass

    def test_download_the_attachment(self) -> None:
        a, s = self.aas_identifier, self.submodel_identifier
        aas_repository.put_file_by_path(
            self.server,
            a,
            s,
            "manual",
            b"Read me.",
            file_name="manual.txt",
            content_type="text/plain",
        )

        with aas_repository.get_file_by_path(self.server, a, s, "manual") as download:
            content = io.BytesIO()
            download.write_to(content)
        self.assertEqual(b"Read me.", content.getvalue())

    def test_metadata_of_the_elements(self) -> None:
        aas_repository.get_all_submodel_elements_metadata(
            self.server, self.aas_identifier, self.submodel_identifier
        )

    def test_patch_the_metadata_of_an_element(self) -> None:
        aas_repository.patch_submodel_element_value_by_path_metadata(
            self.server,
            self.aas_identifier,
            self.submodel_identifier,
            "speed",
            aas_types.PropertyMetadata(
                id_short="speed",
                value_type=aas_types.DataTypeDefXSD.INT,
                category="PARAMETER",
            ),
        )
        speed = submodel_repository.get_submodel_element_by_path(
            self.submodel_server, self.submodel_identifier, "speed"
        )
        self.assertEqual("PARAMETER", speed.category)

    def test_invoke(self) -> None:
        a, s = self.aas_identifier, self.submodel_identifier

        result = aas_repository.invoke_operation(
            self.server,
            a,
            s,
            "echo",
            aas_types.OperationRequest(
                input_arguments=[
                    aas_types.OperationVariable(value=_int_property("count", "5"))
                ],
                client_timeout_duration="PT10S",
            ),
        )
        self.assertEqual(aas_types.ExecutionState.COMPLETED, result.execution_state)
        self.assertEqual(
            ["5"],
            [
                variable.value.value
                for variable in result.over_output_arguments_or_empty()
                if isinstance(variable.value, aas_types.Property)
            ],
        )

        result_value_only = aas_repository.invoke_operation_value_only(
            self.server,
            a,
            s,
            "echo",
            aas_types.OperationRequestValueOnly(
                input_arguments={"count": 6}, client_timeout_duration="PT10S"
            ),
        )
        self.assertEqual({"countOut": 6.0}, result_value_only.output_arguments)

    def _wait(self, handle_id: str) -> aas_types.BaseOperationResult:
        deadline = time.monotonic() + self._DEADLINE_SECONDS
        while True:
            status = aas_repository.get_operation_async_status(
                self.server,
                self.aas_identifier,
                self.submodel_identifier,
                "echo",
                handle_id,
            )
            if _checks.is_finished(status.execution_state):
                return status
            if time.monotonic() > deadline:
                self.fail("The invocation did not finish in time")
            time.sleep(0.2)

    def test_invoke_async(self) -> None:
        a, s = self.aas_identifier, self.submodel_identifier

        handle = aas_repository.invoke_operation_async(
            self.server,
            a,
            s,
            "echo",
            aas_types.OperationRequestAsync(
                client_timeout_duration="PT10S",
                input_arguments=[
                    aas_types.OperationVariable(value=_int_property("count", "5"))
                ],
            ),
        )
        status = self._wait(handle.handle_id)
        self.assertEqual(aas_types.ExecutionState.COMPLETED, status.execution_state)

        result = aas_repository.get_operation_async_result(
            self.server, a, s, "echo", handle.handle_id
        )
        self.assertEqual(aas_types.ExecutionState.COMPLETED, result.execution_state)

        result_value_only = aas_repository.get_operation_async_result_value_only(
            self.server, a, s, "echo", handle.handle_id
        )
        self.assertEqual({"countOut": 5.0}, result_value_only.output_arguments)

        handle_value_only = aas_repository.invoke_operation_async_value_only(
            self.server,
            a,
            s,
            "echo",
            aas_types.OperationRequestAsyncValueOnly(
                client_timeout_duration="PT10S", input_arguments={"count": 7}
            ),
        )
        self._wait(handle_value_only.handle_id)
        result_value_only = aas_repository.get_operation_async_result_value_only(
            self.server, a, s, "echo", handle_value_only.handle_id
        )
        self.assertEqual({"countOut": 7.0}, result_value_only.output_arguments)
