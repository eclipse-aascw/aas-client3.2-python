# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the AAS Registry API against a live server through the testing client."""

import contextlib
import datetime
import unittest
import uuid
from typing import List, Optional

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

import live_tests.common as live_tests_common
from aas_client3_2 import errors
from aas_client3_2 import http
from aas_testing_client3_2 import aas_registry
from aas_testing_client3_2 import _checks
from aas_testing_client3_2 import async_bulk


def _unique_id_short() -> str:
    # NOTE (mristin):
    # An ID-short must start with a letter, and contain only letters, digits and
    # underscores.
    return "desc_" + uuid.uuid4().hex


def _endpoint(interface: str, href: str) -> aas_types.Endpoint:
    return aas_types.Endpoint(
        interface=interface,
        protocol_information=aas_types.ProtocolInformation(
            href=href, endpoint_protocol="HTTP"
        ),
    )


def _shell_descriptor(
    aas_identifier: str,
    id_short: Optional[str] = None,
    asset_kind: aas_types.AssetKind = aas_types.AssetKind.INSTANCE,
    asset_type: Optional[str] = None,
    specific_asset_ids: Optional[List[aas_types.SpecificAssetID]] = None,
    created_at: Optional[str] = None,
) -> aas_types.AssetAdministrationShellDescriptor:
    return aas_types.AssetAdministrationShellDescriptor(
        id=aas_identifier,
        id_short=id_short,
        asset_kind=asset_kind,
        asset_type=asset_type,
        global_asset_id=f"urn:example:asset:{uuid.uuid4()}",
        specific_asset_ids=specific_asset_ids,
        administration=(
            aas_types.AdministrativeInformation(
                created_at=created_at, updated_at=created_at
            )
            if created_at is not None
            else None
        ),
        endpoints=[
            _endpoint(
                "AAS-3.2",
                "http://localhost:5004/shells/" + http.encode_base64url(aas_identifier),
            )
        ],
    )


class _Case(unittest.TestCase):
    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.AAS_REGISTRY_URL_VARIABLE
        )

    def _post(self, descriptor: aas_types.AssetAdministrationShellDescriptor) -> None:
        """Register :paramref:`descriptor`, and de-register it after the test."""
        aas_registry.post_asset_administration_shell_descriptor(self.server, descriptor)
        self.addCleanup(self._delete_if_exists, descriptor.id)

    def _delete_if_exists(self, aas_identifier: str) -> None:
        with contextlib.suppress(errors.NotFound):
            aas_registry.delete_asset_administration_shell_descriptor_by_id(
                self.server, aas_identifier
            )


class TestShellDescriptors(_Case):
    def test_post(self) -> None:
        aas_identifier = live_tests_common.unique_identifier("aas")
        self.addCleanup(self._delete_if_exists, aas_identifier)
        descriptor = _shell_descriptor(aas_identifier, id_short=_unique_id_short())

        created = aas_registry.post_asset_administration_shell_descriptor(
            self.server, descriptor
        )
        self.assertEqual(
            aas_jsonization.to_jsonable(descriptor),
            aas_jsonization.to_jsonable(created),
        )

    def test_put_creates(self) -> None:
        aas_identifier = live_tests_common.unique_identifier("aas")
        self.addCleanup(self._delete_if_exists, aas_identifier)

        # NOTE (mristin):
        # We call the private functions of the testing client to see the status
        # codes, which distinguish between creating (201) and replacing (204).
        created = aas_registry._put_asset_administration_shell_descriptor_by_id(
            self.server, aas_identifier, _shell_descriptor(aas_identifier)
        )
        self.assertEqual(201, created.response.status_code)

    def test_round_trip(self) -> None:
        aas_identifier = live_tests_common.unique_identifier("aas")
        descriptor = _shell_descriptor(
            aas_identifier,
            id_short=_unique_id_short(),
            asset_type="urn:example:type:1",
            specific_asset_ids=[
                aas_types.SpecificAssetID(name="serialNumber", value="1234")
            ],
        )
        descriptor.submodel_descriptors = [
            live_tests_common.submodel_descriptor(
                live_tests_common.unique_identifier("sm")
            )
        ]

        self._post(descriptor)

        got = aas_registry.get_asset_administration_shell_descriptor_by_id(
            self.server, aas_identifier
        )
        self.assertEqual(
            aas_jsonization.to_jsonable(descriptor), aas_jsonization.to_jsonable(got)
        )

    def test_put_replaces(self) -> None:
        aas_identifier = live_tests_common.unique_identifier("aas")
        self._post(_shell_descriptor(aas_identifier))

        replacement = _shell_descriptor(aas_identifier, id_short=_unique_id_short())
        replaced = aas_registry._put_asset_administration_shell_descriptor_by_id(
            self.server, aas_identifier, replacement
        )
        self.assertEqual(204, replaced.response.status_code)

        got = aas_registry.get_asset_administration_shell_descriptor_by_id(
            self.server, aas_identifier
        )
        self.assertEqual(
            aas_jsonization.to_jsonable(replacement), aas_jsonization.to_jsonable(got)
        )

    def test_post_existing_conflicts(self) -> None:
        aas_identifier = live_tests_common.unique_identifier("aas")
        self._post(_shell_descriptor(aas_identifier))

        with self.assertRaises(errors.Conflict):
            aas_registry.post_asset_administration_shell_descriptor(
                self.server, _shell_descriptor(aas_identifier)
            )

    def test_delete(self) -> None:
        aas_identifier = live_tests_common.unique_identifier("aas")
        self._post(_shell_descriptor(aas_identifier))

        aas_registry.delete_asset_administration_shell_descriptor_by_id(
            self.server, aas_identifier
        )

        with self.assertRaises(errors.NotFound):
            aas_registry.get_asset_administration_shell_descriptor_by_id(
                self.server, aas_identifier
            )

    def test_missing_is_not_found_with_a_result(self) -> None:
        aas_identifier = live_tests_common.unique_identifier("aas")

        with self.assertRaises(errors.NotFound) as context:
            aas_registry.get_asset_administration_shell_descriptor_by_id(
                self.server, aas_identifier
            )

        self.assertIsNotNone(
            context.exception.result,
            f"Expected a Result in the body, but got: {context.exception.response.body!r}",
        )

        with self.assertRaises(errors.NotFound):
            aas_registry.delete_asset_administration_shell_descriptor_by_id(
                self.server, aas_identifier
            )

    # NOTE (mristin):
    # The AASX Server lists no shell descriptors, but gives a new cursor on every
    # empty page, so following the cursors would never end.
    @live_tests_common.expected_failure_on(live_tests_common.AASX_SERVER_3_1)
    def test_pagination_with_asset_type(self) -> None:
        # NOTE (mristin):
        # The listing has no filter by the ID-short, so we give the descriptors
        # an asset type of their own to tell them apart from the others.
        asset_type = f"urn:example:type:{uuid.uuid4()}"
        aas_identifiers = sorted(
            live_tests_common.unique_identifier("aas") for _ in range(3)
        )
        for aas_identifier in aas_identifiers:
            self._post(_shell_descriptor(aas_identifier, asset_type=asset_type))

        got = [
            descriptor.id
            for descriptor in live_tests_common.iterate(
                lambda cursor: aas_registry.get_all_asset_administration_shell_descriptors(
                    self.server, asset_type=asset_type, limit=1, cursor=cursor
                )
            )
        ]
        self.assertEqual(aas_identifiers, sorted(got))

    def test_filter_by_asset_kind(self) -> None:
        asset_type = f"urn:example:type:{uuid.uuid4()}"
        instance = live_tests_common.unique_identifier("aas")
        self._post(_shell_descriptor(instance, asset_type=asset_type))
        a_type = live_tests_common.unique_identifier("aas")
        self._post(
            _shell_descriptor(
                a_type, asset_kind=aas_types.AssetKind.TYPE, asset_type=asset_type
            )
        )

        for asset_kind, expected in [
            (aas_types.AssetKind.INSTANCE, instance),
            (aas_types.AssetKind.TYPE, a_type),
        ]:
            with self.subTest(asset_kind=asset_kind):
                page = aas_registry.get_all_asset_administration_shell_descriptors(
                    self.server, asset_kind=asset_kind, asset_type=asset_type
                )
                self.assertEqual(
                    [expected],
                    [descriptor.id for descriptor in page.over_result_or_empty()],
                )

    @live_tests_common.since_version(
        3, 2, "The filter assetIds of the shell descriptors"
    )
    def test_filter_by_asset_ids(self) -> None:
        asset_id = aas_types.SpecificAssetID(
            name="serialNumber", value=str(uuid.uuid4())
        )
        aas_identifier = live_tests_common.unique_identifier("aas")
        self._post(_shell_descriptor(aas_identifier, specific_asset_ids=[asset_id]))
        self._post(_shell_descriptor(live_tests_common.unique_identifier("aas")))

        page = aas_registry.get_all_asset_administration_shell_descriptors(
            self.server, asset_ids=[asset_id]
        )
        self.assertEqual(
            [aas_identifier],
            [descriptor.id for descriptor in page.over_result_or_empty()],
        )

    @live_tests_common.since_version(
        3, 2, "The filter createdFrom of the shell descriptors"
    )
    def test_filter_by_created_from(self) -> None:
        # NOTE (mristin):
        # As for the repositories, we set createdAt in the past, so that the filters
        # with the dates far in the past and in the future give the same results
        # whether the server filters by the administrative information or by
        # the time when it stored the descriptor.
        asset_type = f"urn:example:type:{uuid.uuid4()}"
        aas_identifier = live_tests_common.unique_identifier("aas")
        self._post(
            _shell_descriptor(
                aas_identifier,
                asset_type=asset_type,
                created_at="2026-01-01T00:00:00Z",
            )
        )

        def ids(created_from: datetime.datetime) -> List[str]:
            page = aas_registry.get_all_asset_administration_shell_descriptors(
                self.server, asset_type=asset_type, created_from=created_from
            )
            return [descriptor.id for descriptor in page.over_result_or_empty()]

        self.assertEqual(
            [aas_identifier],
            ids(datetime.datetime(2000, 1, 1, tzinfo=datetime.timezone.utc)),
        )
        self.assertEqual(
            [], ids(datetime.datetime(2100, 1, 1, tzinfo=datetime.timezone.utc))
        )


class TestSuperpath(_Case):
    def setUp(self) -> None:
        super().setUp()
        self.aas_identifier = live_tests_common.unique_identifier("aas")
        self._post(_shell_descriptor(self.aas_identifier))

    def test_round_trip(self) -> None:
        submodel_identifier = live_tests_common.unique_identifier("sm")
        descriptor = live_tests_common.submodel_descriptor(
            submodel_identifier, id_short="first"
        )

        aas_registry.post_submodel_descriptor_through_superpath(
            self.server, self.aas_identifier, descriptor
        )

        got = aas_registry.get_submodel_descriptor_by_id_through_superpath(
            self.server, self.aas_identifier, submodel_identifier
        )
        self.assertEqual(
            aas_jsonization.to_jsonable(descriptor), aas_jsonization.to_jsonable(got)
        )

        shell = aas_registry.get_asset_administration_shell_descriptor_by_id(
            self.server, self.aas_identifier
        )
        self.assertEqual(
            [submodel_identifier],
            [submodel.id for submodel in shell.over_submodel_descriptors_or_empty()],
        )

    def test_put_creates_and_then_replaces(self) -> None:
        submodel_identifier = live_tests_common.unique_identifier("sm")

        created = aas_registry._put_submodel_descriptor_by_id_through_superpath(
            self.server,
            self.aas_identifier,
            submodel_identifier,
            live_tests_common.submodel_descriptor(submodel_identifier),
        )
        self.assertEqual(201, created.response.status_code)

        replacement = live_tests_common.submodel_descriptor(
            submodel_identifier, id_short="second"
        )
        replaced = aas_registry._put_submodel_descriptor_by_id_through_superpath(
            self.server, self.aas_identifier, submodel_identifier, replacement
        )
        self.assertEqual(204, replaced.response.status_code)

        got = aas_registry.get_submodel_descriptor_by_id_through_superpath(
            self.server, self.aas_identifier, submodel_identifier
        )
        self.assertEqual("second", got.id_short)

    def test_pagination(self) -> None:
        submodel_identifiers = sorted(
            live_tests_common.unique_identifier("sm") for _ in range(3)
        )
        for submodel_identifier in submodel_identifiers:
            aas_registry.post_submodel_descriptor_through_superpath(
                self.server,
                self.aas_identifier,
                live_tests_common.submodel_descriptor(submodel_identifier),
            )

        got = [
            descriptor.id
            for descriptor in live_tests_common.iterate(
                lambda cursor: aas_registry.get_all_submodel_descriptors_through_superpath(
                    self.server, self.aas_identifier, limit=1, cursor=cursor
                )
            )
        ]
        self.assertEqual(submodel_identifiers, sorted(got))

    def test_delete(self) -> None:
        submodel_identifier = live_tests_common.unique_identifier("sm")
        aas_registry.post_submodel_descriptor_through_superpath(
            self.server,
            self.aas_identifier,
            live_tests_common.submodel_descriptor(submodel_identifier),
        )

        aas_registry.delete_submodel_descriptor_by_id_through_superpath(
            self.server, self.aas_identifier, submodel_identifier
        )

        with self.assertRaises(errors.NotFound):
            aas_registry.get_submodel_descriptor_by_id_through_superpath(
                self.server, self.aas_identifier, submodel_identifier
            )

    def test_of_an_unknown_shell(self) -> None:
        with self.assertRaises(errors.NotFound):
            aas_registry.get_all_submodel_descriptors_through_superpath(
                self.server, live_tests_common.unique_identifier("aas")
            )


class TestQuery(_Case):
    def setUp(self) -> None:
        super().setUp()
        self.id_short = _unique_id_short()
        self.condition = aas_types.EqualComparison(
            eq=(
                aas_types.FieldOperand(field="$aasdesc#idShort"),
                aas_types.StringLiteral(str_val=self.id_short),
            )
        )

    def _post_matching(
        self, id_short: Optional[str] = None
    ) -> aas_types.AssetAdministrationShellDescriptor:
        descriptor: aas_types.AssetAdministrationShellDescriptor
        descriptor = _shell_descriptor(
            live_tests_common.unique_identifier("aas"),
            id_short=id_short if id_short is not None else self.id_short,
        )
        self._post(descriptor)
        return descriptor

    def test_query_by_id_short(self) -> None:
        descriptor = self._post_matching()
        self._post_matching(id_short=_unique_id_short())

        page = aas_registry.query_asset_administration_shell_descriptors(
            self.server, aas_types.Query(condition=self.condition)
        )
        self.assertEqual(
            [aas_jsonization.to_jsonable(descriptor)],
            [aas_jsonization.to_jsonable(got) for got in page.over_result_or_empty()],
        )

    def test_query_ids(self) -> None:
        aas_identifiers = sorted(self._post_matching().id for _ in range(2))

        page = aas_registry.query_asset_administration_shell_descriptor_ids(
            self.server,
            aas_types.Query(select=aas_types.QuerySelect.ID, condition=self.condition),
        )
        self.assertEqual(aas_identifiers, sorted(page.over_result_or_empty()))

    def test_pagination(self) -> None:
        aas_identifiers = sorted(self._post_matching().id for _ in range(3))

        query = aas_types.Query(condition=self.condition)
        got = sorted(
            descriptor.id
            for descriptor in live_tests_common.iterate(
                lambda cursor: aas_registry.query_asset_administration_shell_descriptors(
                    self.server, query, limit=1, cursor=cursor
                )
            )
        )
        self.assertEqual(aas_identifiers, got)


class TestBulk(_Case):
    def _exists(self, aas_identifier: str) -> bool:
        try:
            aas_registry.get_asset_administration_shell_descriptor_by_id(
                self.server, aas_identifier
            )
        except errors.NotFound:
            return False

        return True

    def test_post_put_and_delete(self) -> None:
        aas_identifiers = [live_tests_common.unique_identifier("aas") for _ in range(2)]
        for aas_identifier in aas_identifiers:
            self.addCleanup(self._delete_if_exists, aas_identifier)

        handle = aas_registry.bulk_post_asset_administration_shell_descriptor(
            self.server,
            [_shell_descriptor(aas_identifier) for aas_identifier in aas_identifiers],
        )
        live_tests_common.wait_for_bulk(self.server, handle.handle_id)
        self.assertTrue(all(self._exists(an_id) for an_id in aas_identifiers))

        replacements = [
            _shell_descriptor(aas_identifier, id_short="replaced")
            for aas_identifier in aas_identifiers
        ]
        handle = aas_registry.bulk_put_asset_administration_shell_descriptor_by_id(
            self.server, replacements
        )
        live_tests_common.wait_for_bulk(self.server, handle.handle_id)
        for aas_identifier in aas_identifiers:
            got = aas_registry.get_asset_administration_shell_descriptor_by_id(
                self.server, aas_identifier
            )
            self.assertEqual("replaced", got.id_short)

        handle = aas_registry.bulk_delete_asset_administration_shell_descriptor_by_id(
            self.server, aas_identifiers
        )
        live_tests_common.wait_for_bulk(self.server, handle.handle_id)
        self.assertFalse(any(self._exists(an_id) for an_id in aas_identifiers))

    def test_failed_bulk_is_atomic(self) -> None:
        existing = live_tests_common.unique_identifier("aas")
        self._post(_shell_descriptor(existing))
        new = live_tests_common.unique_identifier("aas")
        self.addCleanup(self._delete_if_exists, new)

        handle = aas_registry.bulk_post_asset_administration_shell_descriptor(
            self.server, [_shell_descriptor(new), _shell_descriptor(existing)]
        )
        with self.assertRaises(errors.BadRequest):
            live_tests_common.wait_for_bulk(self.server, handle.handle_id)

        self.assertFalse(self._exists(new))

    def test_failed_bulk_post_leaves_the_existing_descriptor(self) -> None:
        existing = _shell_descriptor(
            live_tests_common.unique_identifier("aas"), id_short="original"
        )
        self._post(existing)

        handle = aas_registry.bulk_post_asset_administration_shell_descriptor(
            self.server,
            [
                _shell_descriptor(
                    live_tests_common.unique_identifier("aas"), id_short="other"
                ),
                _shell_descriptor(existing.id, id_short="replaced"),
            ],
        )
        with self.assertRaises(errors.BadRequest):
            live_tests_common.wait_for_bulk(self.server, handle.handle_id)

        # NOTE (mristin):
        # Part 2 asks the bulk operations to be atomic: "A client must not expect
        # that any part of the request has been persisted". The conflicting item
        # must not have overwritten the existing descriptor either.
        got = aas_registry.get_asset_administration_shell_descriptor_by_id(
            self.server, existing.id
        )
        self.assertTrue(_checks.same(existing, got))

    def test_failed_bulk_delete_is_atomic(self) -> None:
        existing = live_tests_common.unique_identifier("aas")
        self._post(_shell_descriptor(existing))
        unknown = live_tests_common.unique_identifier("aas")

        handle = aas_registry.bulk_delete_asset_administration_shell_descriptor_by_id(
            self.server, [existing, unknown]
        )
        with self.assertRaises((errors.BadRequest, errors.NotFound)):
            live_tests_common.wait_for_bulk(self.server, handle.handle_id)

        self.assertTrue(self._exists(existing))

    def test_failed_bulk_gives_a_result(self) -> None:
        existing = live_tests_common.unique_identifier("aas")
        self._post(_shell_descriptor(existing))

        handle = aas_registry.bulk_post_asset_administration_shell_descriptor(
            self.server, [_shell_descriptor(existing)]
        )
        with self.assertRaises(errors.BadRequest) as context:
            live_tests_common.wait_for_bulk(self.server, handle.handle_id)

        # NOTE (mristin):
        # The result endpoint gives the error as the response bad-request of
        # the OpenAPI, which is a Result with at least one message per failed item.
        self.assertIsNotNone(
            context.exception.result,
            f"Expected a Result in the body, but got: {context.exception.response.body!r}",
        )

    def test_status_while_running(self) -> None:
        # NOTE (mristin):
        # A large bulk request keeps the server busy long enough for us to see
        # the status while it runs; the contracts of the testing client check it.
        descriptors = [
            _shell_descriptor(live_tests_common.unique_identifier("aas"))
            for _ in range(1000)
        ]
        handle = aas_registry.bulk_post_asset_administration_shell_descriptor(
            self.server, descriptors
        )

        status = async_bulk.bulk_get_async_status(self.server, handle.handle_id)
        live_tests_common.wait_for_bulk(self.server, handle.handle_id, timeout=120.0)

        handle = aas_registry.bulk_delete_asset_administration_shell_descriptor_by_id(
            self.server, [descriptor.id for descriptor in descriptors]
        )
        live_tests_common.wait_for_bulk(self.server, handle.handle_id, timeout=120.0)

        if status.finished:
            raise unittest.SkipTest(
                "The server finished the bulk operation before we asked for its status"
            )

        assert status.running is not None
        self.assertEqual(
            aas_types.ExecutionState.RUNNING, status.running.execution_state
        )

    def test_result_of_an_unknown_handle(self) -> None:
        with self.assertRaises(errors.NotFound):
            async_bulk.bulk_get_async_status(self.server, str(uuid.uuid4()))
        with self.assertRaises(errors.NotFound):
            async_bulk.bulk_get_async_result(self.server, str(uuid.uuid4()))


if __name__ == "__main__":
    unittest.main()
