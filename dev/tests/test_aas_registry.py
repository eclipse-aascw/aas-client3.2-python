# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the operations of the Asset Administration Shell Registry API."""

from typing import Final
import collections.abc
import datetime
import unittest

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

import tests.common as tests_common
from aas_client3_2 import aas_registry
from aas_client3_2 import errors
from aas_client3_2 import http

_AAS_ID: Final[str] = "urn:example:aas:1"

_SUBMODEL_ID: Final[str] = "https://example.com/ids/sm/1?x=ü"

_BASE_URL: Final[str] = tests_common.BASE_URL


def _endpoint(interface: str, href: str) -> aas_types.Endpoint:
    return aas_types.Endpoint(
        interface=interface,
        protocol_information=aas_types.ProtocolInformation(href=href),
    )


def _example_submodel_descriptor() -> aas_types.SubmodelDescriptor:
    return aas_types.SubmodelDescriptor(
        id=_SUBMODEL_ID,
        endpoints=[
            _endpoint(
                "SUBMODEL-3.2",
                "https://example.com/submodels/aHR0cHM6Ly9leGFtcGxlLmNvbS9pZHMvc20vMT94PcO8",
            )
        ],
    )


def _example_shell_descriptor() -> aas_types.AssetAdministrationShellDescriptor:
    return aas_types.AssetAdministrationShellDescriptor(
        id=_AAS_ID,
        id_short="someShell",
        asset_kind=aas_types.AssetKind.INSTANCE,
        global_asset_id="urn:example:asset:1",
        endpoints=[
            _endpoint("AAS-3.2", "https://example.com/shells/dXJuOmV4YW1wbGU6YWFzOjE")
        ],
        submodel_descriptors=[_example_submodel_descriptor()],
    )


def _accepted() -> http.Response:
    return http.Response(
        status_code=202,
        headers={"Location": "/bulk/status/some%2Fhandle"},
        body=b"",
    )


class _Case(tests_common.OperationCase):
    golden_dir_name = "aas_registry"


_respond = tests_common.respond

_no_content = tests_common.no_content


class TestShellDescriptors(_Case):
    def test_get_all_asset_administration_shell_descriptors(self) -> None:
        page = aas_types.GetAssetAdministrationShellDescriptorsResult(
            paging_metadata=aas_types.PagingMetadata(cursor="next"),
            result=[_example_shell_descriptor()],
        )
        got = self.call(
            lambda server: aas_registry.get_all_asset_administration_shell_descriptors(
                server,
                asset_kind=aas_types.AssetKind.INSTANCE,
                asset_type="urn:example:type:1",
                asset_ids=[aas_types.SpecificAssetID(name="serialNumber", value="1")],
                created_from=datetime.datetime(
                    2026, 1, 2, 3, 4, 5, tzinfo=datetime.timezone.utc
                ),
                updated_from=datetime.datetime(
                    2026, 6, 7, 8, 9, 10, tzinfo=datetime.timezone.utc
                ),
                limit=10,
                cursor="abc",
            ),
            _respond(page),
            "get_all_asset_administration_shell_descriptors",
        )
        self.assert_same_instance(page, got)

    def test_get_all_asset_administration_shell_descriptors_without_query(
        self,
    ) -> None:
        page = aas_types.GetAssetAdministrationShellDescriptorsResult(
            paging_metadata=aas_types.PagingMetadata()
        )
        got = self.call(
            aas_registry.get_all_asset_administration_shell_descriptors,
            _respond(page),
            "get_all_asset_administration_shell_descriptors_without_query",
        )
        self.assert_same_instance(page, got)

    def test_post_asset_administration_shell_descriptor(self) -> None:
        got = self.call(
            lambda server: aas_registry.post_asset_administration_shell_descriptor(
                server, _example_shell_descriptor()
            ),
            _respond(_example_shell_descriptor(), status_code=201),
            "post_asset_administration_shell_descriptor",
        )
        self.assert_same_instance(_example_shell_descriptor(), got)

    def test_get_asset_administration_shell_descriptor_by_id(self) -> None:
        got = self.call(
            lambda server: aas_registry.get_asset_administration_shell_descriptor_by_id(
                server, _AAS_ID
            ),
            _respond(_example_shell_descriptor()),
            "get_asset_administration_shell_descriptor_by_id",
        )
        self.assert_same_instance(_example_shell_descriptor(), got)

    def test_put_asset_administration_shell_descriptor_by_id(self) -> None:
        for response in [
            _no_content(),
            _respond(_example_shell_descriptor(), status_code=201),
        ]:
            self.call(
                lambda server: (
                    aas_registry.put_asset_administration_shell_descriptor_by_id(
                        server, _AAS_ID, _example_shell_descriptor()
                    )
                ),
                response,
                "put_asset_administration_shell_descriptor_by_id",
            )

    def test_delete_asset_administration_shell_descriptor_by_id(self) -> None:
        self.call(
            lambda server: (
                aas_registry.delete_asset_administration_shell_descriptor_by_id(
                    server, _AAS_ID
                )
            ),
            _no_content(),
            "delete_asset_administration_shell_descriptor_by_id",
        )


class TestSuperpath(_Case):
    def test_get_all_submodel_descriptors_through_superpath(self) -> None:
        page = aas_types.GetSubmodelDescriptorsResult(
            paging_metadata=aas_types.PagingMetadata(),
            result=[_example_submodel_descriptor()],
        )
        got = self.call(
            lambda server: aas_registry.get_all_submodel_descriptors_through_superpath(
                server, _AAS_ID, limit=1, cursor="abc"
            ),
            _respond(page),
            "get_all_submodel_descriptors_through_superpath",
        )
        self.assert_same_instance(page, got)

    def test_post_submodel_descriptor_through_superpath(self) -> None:
        got = self.call(
            lambda server: aas_registry.post_submodel_descriptor_through_superpath(
                server, _AAS_ID, _example_submodel_descriptor()
            ),
            _respond(_example_submodel_descriptor(), status_code=201),
            "post_submodel_descriptor_through_superpath",
        )
        self.assert_same_instance(_example_submodel_descriptor(), got)

    def test_get_submodel_descriptor_by_id_through_superpath(self) -> None:
        got = self.call(
            lambda server: aas_registry.get_submodel_descriptor_by_id_through_superpath(
                server, _AAS_ID, _SUBMODEL_ID
            ),
            _respond(_example_submodel_descriptor()),
            "get_submodel_descriptor_by_id_through_superpath",
        )
        self.assert_same_instance(_example_submodel_descriptor(), got)

    def test_put_submodel_descriptor_by_id_through_superpath(self) -> None:
        for response in [
            _no_content(),
            _respond(_example_submodel_descriptor(), status_code=201),
        ]:
            self.call(
                lambda server: (
                    aas_registry.put_submodel_descriptor_by_id_through_superpath(
                        server, _AAS_ID, _SUBMODEL_ID, _example_submodel_descriptor()
                    )
                ),
                response,
                "put_submodel_descriptor_by_id_through_superpath",
            )

    def test_delete_submodel_descriptor_by_id_through_superpath(self) -> None:
        self.call(
            lambda server: (
                aas_registry.delete_submodel_descriptor_by_id_through_superpath(
                    server, _AAS_ID, _SUBMODEL_ID
                )
            ),
            _no_content(),
            "delete_submodel_descriptor_by_id_through_superpath",
        )


class TestQuery(_Case):
    def test_query_asset_administration_shell_descriptors(self) -> None:
        page = aas_types.GetAssetAdministrationShellDescriptorsResult(
            paging_metadata=aas_types.PagingMetadata(cursor="next"),
            result=[_example_shell_descriptor()],
        )
        jsonable = aas_jsonization.to_jsonable(page)
        assert isinstance(jsonable, collections.abc.MutableMapping)
        jsonable["paging_metadata"]["resultType"] = "AssetAdministrationShellDescriptor"

        got = self.call(
            lambda server: aas_registry.query_asset_administration_shell_descriptors(
                server, tests_common.example_query(), limit=5, cursor="abc"
            ),
            tests_common.raw_json_response(jsonable),
            "query_asset_administration_shell_descriptors",
        )
        self.assert_same_instance(page, got)

    def test_query_asset_administration_shell_descriptor_ids(self) -> None:
        got = self.call(
            lambda server: (
                aas_registry.query_asset_administration_shell_descriptor_ids(
                    server, tests_common.example_query(aas_types.QuerySelect.ID)
                )
            ),
            tests_common.raw_json_response(
                {
                    "paging_metadata": {"resultType": "Identifier"},
                    "result": [_AAS_ID],
                }
            ),
            "query_asset_administration_shell_descriptor_ids",
        )
        self.assertEqual([_AAS_ID], list(got.over_result_or_empty()))

    def test_refuses_the_other_select(self) -> None:
        server = http.Server(
            transport=tests_common.FakeTransport([]), base_url=_BASE_URL
        )
        with self.assertRaises(ValueError):
            aas_registry.query_asset_administration_shell_descriptors(
                server, tests_common.example_query(aas_types.QuerySelect.ID)
            )
        with self.assertRaises(ValueError):
            aas_registry.query_asset_administration_shell_descriptor_ids(
                server, tests_common.example_query()
            )


class TestBulk(_Case):
    def test_bulk_post_asset_administration_shell_descriptor(self) -> None:
        got = self.call(
            lambda server: aas_registry.bulk_post_asset_administration_shell_descriptor(
                server, [_example_shell_descriptor()]
            ),
            _accepted(),
            "bulk_post_asset_administration_shell_descriptor",
        )
        self.assertEqual("some/handle", got.handle_id)

    def test_bulk_put_asset_administration_shell_descriptor_by_id(self) -> None:
        got = self.call(
            lambda server: (
                aas_registry.bulk_put_asset_administration_shell_descriptor_by_id(
                    server, [_example_shell_descriptor()]
                )
            ),
            _accepted(),
            "bulk_put_asset_administration_shell_descriptor_by_id",
        )
        self.assertEqual("some/handle", got.handle_id)

    def test_bulk_delete_asset_administration_shell_descriptor_by_id(self) -> None:
        got = self.call(
            lambda server: (
                aas_registry.bulk_delete_asset_administration_shell_descriptor_by_id(
                    server, [_AAS_ID, "urn:example:aas:2"]
                )
            ),
            _accepted(),
            "bulk_delete_asset_administration_shell_descriptor_by_id",
        )
        self.assertEqual("some/handle", got.handle_id)

    def test_empty_bulk_is_rejected_before_sending(self) -> None:
        transport = tests_common.FakeTransport([])
        server = http.Server(transport=transport, base_url=_BASE_URL)
        with self.assertRaises(ValueError):
            aas_registry.bulk_post_asset_administration_shell_descriptor(server, [])
        with self.assertRaises(ValueError):
            aas_registry.bulk_delete_asset_administration_shell_descriptor_by_id(
                server, []
            )
        self.assertEqual([], transport.requests)

    def test_location_must_lead_to_the_bulk_status(self) -> None:
        server = http.Server(
            transport=tests_common.FakeTransport(
                [
                    http.Response(
                        status_code=202,
                        headers={"Location": "/operation-status/abc"},
                        body=b"",
                    )
                ]
            ),
            base_url=_BASE_URL,
        )
        with self.assertRaises(errors.UnexpectedResponse):
            aas_registry.bulk_delete_asset_administration_shell_descriptor_by_id(
                server, [_AAS_ID]
            )


if __name__ == "__main__":
    unittest.main()
