# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Discovery, AASX File Server, Serialization and Description
APIs.
"""

import io
import json
import unittest
import unittest.mock
from typing import Callable, Final, List

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

import tests.common as tests_common
from aas_client3_2 import _files
from aas_client3_2 import aasx_file_server
from aas_client3_2 import description
from aas_client3_2 import discovery
from aas_client3_2 import errors
from aas_client3_2 import http
from aas_client3_2 import serialization

_AAS_ID: Final[str] = "https://example.com/ids/aas/1?x=ü"

_BASE_URL: Final[str] = tests_common.BASE_URL

_respond = tests_common.respond

_no_content = tests_common.no_content


def _server(*responses: http.Response) -> http.Server:
    return http.Server(
        transport=tests_common.FakeTransport(responses), base_url=_BASE_URL
    )


class _Case(tests_common.OperationCase):
    golden_dir_name = "small_apis"


class TestDescription(_Case):
    def test_get_self_description(self) -> None:
        got = self.call(
            description.get_self_description,
            tests_common.raw_json_response(
                {
                    "profiles": [
                        "https://admin-shell.io/aas/API/3/2/DiscoveryServiceSpecification/SSP-001"
                    ]
                }
            ),
            "get_self_description",
        )
        self.assertEqual(
            [
                aas_types.ServiceSpecificationProfileEnum.DISCOVERY_SERVICE_SPECIFICATION_SSP_001_V3_2
            ],
            got.profiles,
        )

    def test_unknown_profiles_and_properties_are_ignored(self) -> None:
        got = description.get_self_description(
            _server(
                tests_common.raw_json_response(
                    {
                        "profiles": [
                            "https://example.com/proprietary/SSP-001",
                            "https://admin-shell.io/aas/API/3/2/DiscoveryServiceSpecification/SSP-001",
                        ],
                        "vendor": "Example",
                    }
                )
            )
        )
        self.assertEqual(1, len(got.profiles))

    def test_invalid_description_is_refused(self) -> None:
        with self.assertRaises(errors.UnexpectedResponse):
            description.get_self_description(
                _server(tests_common.raw_json_response({"profiles": "not an array"}))
            )

    def test_get_self_description_profiles(self) -> None:
        got = self.call(
            description.get_self_description_profiles,
            tests_common.raw_json_response(
                {
                    "profiles": [
                        "https://example.com/proprietary/SSP-001",
                        "https://admin-shell.io/aas/API/3/2/DiscoveryServiceSpecification/SSP-001",
                    ],
                    "vendor": "Example",
                }
            ),
            "get_self_description_profiles",
        )
        self.assertEqual(
            [
                "https://example.com/proprietary/SSP-001",
                "https://admin-shell.io/aas/API/3/2/DiscoveryServiceSpecification/SSP-001",
            ],
            got,
        )

    def test_invalid_profiles_are_refused(self) -> None:
        bodies: List[aas_jsonization.Jsonable] = [
            [],
            {},
            {"profiles": "not an array"},
            {"profiles": []},
            {"profiles": ["https://example.com/a", 1]},
        ]
        for body in bodies:
            with self.subTest(body=body), self.assertRaises(errors.UnexpectedResponse):
                description.get_self_description_profiles(
                    _server(tests_common.raw_json_response(body))
                )


class TestDiscovery(_Case):
    def test_get_all_asset_administration_shell_ids_by_asset_link(self) -> None:
        got = self.call(
            lambda server: discovery.get_all_asset_administration_shell_ids_by_asset_link(
                server,
                asset_ids=[
                    aas_types.SpecificAssetID(name="globalAssetId", value="urn:a:1"),
                    aas_types.SpecificAssetID(name="serialNumber", value="1"),
                ],
                limit=2,
                cursor="abc",
            ),
            tests_common.raw_json_response(
                {"paging_metadata": {"cursor": "next"}, "result": [_AAS_ID]}
            ),
            "get_all_asset_administration_shell_ids_by_asset_link",
        )
        self.assertEqual([_AAS_ID], list(got.over_result_or_empty()))
        self.assertEqual("next", got.paging_metadata.cursor)

    def test_search_all_asset_administration_shell_ids_by_asset_link(self) -> None:
        got = self.call(
            lambda server: discovery.search_all_asset_administration_shell_ids_by_asset_link(
                server,
                [aas_types.AssetLink(name="globalAssetId", value="urn:a:1")],
                limit=2,
            ),
            tests_common.raw_json_response({"paging_metadata": {}, "result": []}),
            "search_all_asset_administration_shell_ids_by_asset_link",
        )
        self.assertEqual([], list(got.over_result_or_empty()))

    def test_get_all_asset_links_by_id(self) -> None:
        links = [aas_types.SpecificAssetID(name="serialNumber", value="1")]
        got = self.call(
            lambda server: discovery.get_all_asset_links_by_id(server, _AAS_ID),
            tests_common.raw_json_response(
                [aas_jsonization.to_jsonable(link) for link in links]
            ),
            "get_all_asset_links_by_id",
        )
        self.assertEqual(
            [aas_jsonization.to_jsonable(link) for link in links],
            [aas_jsonization.to_jsonable(link) for link in got],
        )

    def test_post_all_asset_links_by_id(self) -> None:
        links = [aas_types.SpecificAssetID(name="globalAssetId", value="urn:a:1")]
        response = tests_common.raw_json_response(
            [aas_jsonization.to_jsonable(link) for link in links]
        )
        got = self.call(
            lambda server: discovery.post_all_asset_links_by_id(server, _AAS_ID, links),
            http.Response(
                status_code=201, headers=response.headers, body=response.body
            ),
            "post_all_asset_links_by_id",
        )
        self.assertEqual(1, len(got))

    def test_delete_all_asset_links_by_id(self) -> None:
        self.call(
            lambda server: discovery.delete_all_asset_links_by_id(server, _AAS_ID),
            _no_content(),
            "delete_all_asset_links_by_id",
        )

    def test_invalid_links_are_refused(self) -> None:
        invalid: List[aas_jsonization.Jsonable] = [
            {"name": "x", "value": "y"},
            [{"name": "x"}],
            ["x"],
        ]
        for jsonable in invalid:
            with (
                self.subTest(jsonable=jsonable),
                self.assertRaises(errors.UnexpectedResponse),
            ):
                discovery.get_all_asset_links_by_id(
                    _server(tests_common.raw_json_response(jsonable)), _AAS_ID
                )


def _package_description() -> aas_types.PackageDescription:
    return aas_types.PackageDescription(package_id="package-1", aas_ids=[_AAS_ID])


class TestAasxFileServer(_Case):
    def setUp(self) -> None:
        patcher = unittest.mock.patch.object(
            _files, "new_boundary", return_value="boundary"
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_get_all_aasx_package_ids(self) -> None:
        page = aas_types.GetPackageDescriptionsResult(
            paging_metadata=aas_types.PagingMetadata(),
            result=[_package_description()],
        )
        got = self.call(
            lambda server: aasx_file_server.get_all_aasx_package_ids(
                server, aas_id=_AAS_ID, limit=1, cursor="abc"
            ),
            _respond(page),
            "get_all_aasx_package_ids",
        )
        self.assert_same_instance(page, got)

    def test_post_aasx_package(self) -> None:
        got = self.call(
            lambda server: aasx_file_server.post_aasx_package(
                server,
                io.BytesIO(b"PK\x03\x04"),
                aas_ids=[_AAS_ID, "urn:example:aas:2"],
                file_name="package.aasx",
            ),
            _respond(_package_description(), status_code=201),
            "post_aasx_package",
        )
        self.assert_same_instance(_package_description(), got)

    def test_get_aasx_by_package_id(self) -> None:
        def read(server: http.Server) -> bytes:
            with aasx_file_server.get_aasx_by_package_id(
                server, "package-1"
            ) as download:
                return b"".join(download.iter_chunks())

        got = self.call(
            read,
            http.Response(
                status_code=200,
                headers={"Content-Type": aasx_file_server.CONTENT_TYPE},
                body=b"PK\x03\x04",
            ),
            "get_aasx_by_package_id",
        )
        self.assertEqual(b"PK\x03\x04", got)

    def test_put_aasx_by_package_id(self) -> None:
        for response in [_no_content(), _respond(_package_description(), 201)]:
            self.call(
                lambda server: aasx_file_server.put_aasx_by_package_id(
                    server, "package-1", b"PK\x03\x04"
                ),
                response,
                "put_aasx_by_package_id",
            )

    def test_delete_aasx_by_package_id(self) -> None:
        self.call(
            lambda server: aasx_file_server.delete_aasx_by_package_id(
                server, "package-1"
            ),
            _no_content(),
            "delete_aasx_by_package_id",
        )

    def test_post_async_aasx_package(self) -> None:
        response = tests_common.raw_json_response({"handleId": "handle/1"})
        got = self.call(
            lambda server: aasx_file_server.post_async_aasx_package(
                server, b"PK\x03\x04"
            ),
            http.Response(
                status_code=202, headers=response.headers, body=response.body
            ),
            "post_async_aasx_package",
        )
        self.assertEqual("handle/1", got.handle_id)

    def test_get_aasx_async_status(self) -> None:
        got = self.call(
            lambda server: aasx_file_server.get_aasx_async_status(server, "handle/1"),
            _respond(
                aas_types.BaseOperationResult(
                    execution_state=aas_types.ExecutionState.RUNNING
                )
            ),
            "get_aasx_async_status",
        )
        self.assertEqual(aas_types.ExecutionState.RUNNING, got.execution_state)

    def test_status_follows_the_redirect_at_the_same_origin(self) -> None:
        transport = tests_common.FakeTransport(
            [
                http.Response(
                    status_code=302,
                    headers={"Location": "/packages-async/result/abc"},
                    body=b"",
                ),
                _respond(
                    aas_types.BaseOperationResult(
                        execution_state=aas_types.ExecutionState.COMPLETED, success=True
                    )
                ),
            ]
        )
        got = aasx_file_server.get_aasx_async_status(
            http.Server(transport=transport, base_url=_BASE_URL), "handle/1"
        )
        self.assertEqual(aas_types.ExecutionState.COMPLETED, got.execution_state)
        self.assertEqual(
            "https://example.com/packages-async/result/abc", transport.requests[1].url
        )

    def test_get_aasx_async_result(self) -> None:
        got = self.call(
            lambda server: aasx_file_server.get_aasx_async_result(server, "handle/1"),
            _respond(
                aas_types.BaseOperationResult(
                    execution_state=aas_types.ExecutionState.FAILED, success=False
                )
            ),
            "get_aasx_async_result",
        )
        self.assertEqual(aas_types.ExecutionState.FAILED, got.execution_state)

    def test_aas_id_with_the_boundary_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            aasx_file_server.post_aasx_package(
                _server(), b"x", aas_ids=["urn:x:--boundary"]
            )


class TestSerialization(_Case):
    def test_generate_serialization_by_ids(self) -> None:
        environment = aas_types.Environment(
            asset_administration_shells=[
                aas_types.AssetAdministrationShell(
                    id=_AAS_ID,
                    asset_information=aas_types.AssetInformation(
                        asset_kind=aas_types.AssetKind.INSTANCE
                    ),
                )
            ]
        )

        def read(server: http.Server) -> aas_types.Environment:
            with serialization.generate_serialization_by_ids(
                server,
                aas_ids=[_AAS_ID],
                submodel_ids=["urn:example:sm:1", "urn:example:sm:2"],
                include_concept_descriptions=False,
                serialization_format=serialization.SerializationFormat.JSON,
            ) as download:
                return aas_jsonization.environment_from_jsonable(
                    _json_loads(b"".join(download.iter_chunks()))
                )

        got = self.call(read, _respond(environment), "generate_serialization_by_ids")
        self.assert_same_instance(environment, got)

    def test_xml_by_default(self) -> None:
        def read(server: http.Server) -> bytes:
            with serialization.generate_serialization_by_ids(server) as download:
                return b"".join(download.iter_chunks())

        self.call(
            read,
            http.Response(
                status_code=200,
                headers={"Content-Type": "application/xml"},
                body=b"<x/>",
            ),
            "generate_serialization_by_ids_by_default",
        )


def _json_loads(body: bytes) -> aas_jsonization.Jsonable:
    result: aas_jsonization.Jsonable = json.loads(body)
    return result


class TestMultipartFields(unittest.TestCase):
    def test_fields_precede_the_file(self) -> None:
        with unittest.mock.patch.object(_files, "new_boundary", return_value="b"):
            _, body = _files.build_multipart(
                b"x", None, "text/plain", [("aasIds", "urn:ä:1"), ("aasIds", "urn:2")]
            )

        content = b"".join(body)
        self.assertEqual(len(content), len(body))
        self.assertTrue(
            content.startswith(
                '--b\r\nContent-Disposition: form-data; name="aasIds"\r\n'
                "Content-Type: text/plain; charset=utf-8\r\n\r\nurn:ä:1\r\n".encode()
            )
        )
        self.assertLess(content.index(b"urn:2"), content.index(b'name="file"'))


class TestEmptyIdentifiers(unittest.TestCase):
    def test_refused_before_sending(self) -> None:
        # NOTE (mristin):
        # An empty segment would address the collection instead of the item.
        transport = tests_common.FakeTransport([])
        server = http.Server(transport=transport, base_url=tests_common.BASE_URL)

        calls: List[Callable[[], object]] = [
            lambda: aasx_file_server.get_aasx_async_status(server, ""),
            lambda: aasx_file_server.get_aasx_async_result(server, ""),
            lambda: aasx_file_server.delete_aasx_by_package_id(server, ""),
            lambda: discovery.get_all_asset_links_by_id(server, ""),
        ]
        for call in calls:
            with self.assertRaises(ValueError):
                call()

        self.assertEqual([], transport.requests)


if __name__ == "__main__":
    unittest.main()
