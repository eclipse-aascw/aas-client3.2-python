# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the contracts of the testing client for the AAS Repository API."""

import unittest
from typing import Final, Mapping, Optional

import aas_core3_2.types as aas_types
import icontract

import tests.common as tests_common
from aas_client3_2 import _json
from aas_client3_2 import errors
from aas_client3_2 import http
from aas_testing_client3_2 import aas_repository

_AAS_ID: Final[str] = "urn:example:aas:1"

_BASE_URL: Final[str] = "https://example.com/api/v3.2"


def _example_shell(an_id: str = _AAS_ID) -> aas_types.AssetAdministrationShell:
    return aas_types.AssetAdministrationShell(
        id=an_id,
        asset_information=aas_types.AssetInformation(
            asset_kind=aas_types.AssetKind.INSTANCE,
            global_asset_id="urn:example:asset:1",
        ),
    )


def _response(
    status_code: int,
    instance: Optional[aas_types.Class] = None,
    headers: Optional[Mapping[str, str]] = None,
) -> http.Response:
    return http.Response(
        status_code=status_code,
        headers=(
            headers if headers is not None else {"Content-Type": "application/json"}
        ),
        body=_json.serialize(instance) if instance is not None else b"",
    )


def _server(*responses: http.Response) -> http.Server:
    return http.Server(
        transport=tests_common.FakeTransport(responses), base_url=_BASE_URL
    )


class TestPostAssetAdministrationShell(unittest.TestCase):
    def test_conformant(self) -> None:
        got = aas_repository.post_asset_administration_shell(
            _server(
                _response(
                    201,
                    _example_shell(),
                    headers={
                        "Content-Type": "application/json; charset=utf-8",
                        "Location": "/shells/dXJuOmV4YW1wbGU6YWFzOjE",
                    },
                )
            ),
            _example_shell(),
        )
        self.assertEqual(_AAS_ID, got.id)

    def test_missing_location(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            aas_repository.post_asset_administration_shell(
                _server(_response(201, _example_shell())), _example_shell()
            )
        self.assertIn("has_location", str(context.exception))

    def test_different_shell(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            aas_repository.post_asset_administration_shell(
                _server(
                    _response(
                        201,
                        _example_shell("urn:example:aas:other"),
                        headers={
                            "Content-Type": "application/json",
                            "Location": "/somewhere",
                        },
                    )
                ),
                _example_shell(),
            )
        self.assertIn("_checks.same", str(context.exception))

    def test_unexpected_status_code(self) -> None:
        with self.assertRaises(errors.HttpError):
            aas_repository.post_asset_administration_shell(
                _server(_response(200, _example_shell())), _example_shell()
            )

    def test_invalid_payload_is_rejected_before_sending(self) -> None:
        server = _server()
        with self.assertRaises(icontract.ViolationError):
            aas_repository.post_asset_administration_shell(server, _example_shell(""))

        assert isinstance(server.transport, tests_common.FakeTransport)
        self.assertEqual([], server.transport.requests)


class TestGetAssetAdministrationShellById(unittest.TestCase):
    def test_conformant(self) -> None:
        got = aas_repository.get_asset_administration_shell_by_id(
            _server(_response(200, _example_shell())), _AAS_ID
        )
        self.assertEqual(_AAS_ID, got.id)

    def test_wrong_shell(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            aas_repository.get_asset_administration_shell_by_id(
                _server(_response(200, _example_shell("urn:example:aas:other"))),
                _AAS_ID,
            )

    def test_missing_content_type(self) -> None:
        # NOTE (mristin):
        # The client itself refuses the response already.
        with self.assertRaises(errors.UnexpectedResponse) as context:
            aas_repository.get_asset_administration_shell_by_id(
                _server(_response(200, _example_shell(), headers={})), _AAS_ID
            )
        self.assertIn("Content-Type", str(context.exception))

    def test_empty_identifier(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            aas_repository.get_asset_administration_shell_by_id(_server(), "")


class TestPutAssetAdministrationShellById(unittest.TestCase):
    def test_updated(self) -> None:
        aas_repository.put_asset_administration_shell_by_id(
            _server(_response(204, headers={})), _AAS_ID, _example_shell()
        )

    def test_created_without_location(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            aas_repository.put_asset_administration_shell_by_id(
                _server(_response(201, _example_shell())), _AAS_ID, _example_shell()
            )

    def test_identifier_must_match_the_shell(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            aas_repository.put_asset_administration_shell_by_id(
                _server(), "urn:example:aas:other", _example_shell()
            )


class TestGetAllAssetAdministrationShells(unittest.TestCase):
    def test_page_exceeds_the_limit(self) -> None:
        page = aas_types.GetAssetAdministrationShellsResult(
            paging_metadata=aas_types.PagingMetadata(),
            result=[_example_shell("urn:example:aas:1"), _example_shell("urn:x:2")],
        )
        with self.assertRaises(icontract.ViolationError):
            aas_repository.get_all_asset_administration_shells(
                _server(_response(200, page)), limit=1
            )

    def test_empty_page(self) -> None:
        # NOTE (mristin):
        # The OpenAPI of Part 2 allows an empty array as the result of a page, and
        # so does aas-core3.2 since 1.0.0rc2.
        page = aas_repository.get_all_asset_administration_shells(
            _server(
                http.Response(
                    status_code=200,
                    headers={"Content-Type": "application/json"},
                    body=b'{"paging_metadata": {}, "result": []}',
                )
            )
        )
        self.assertEqual([], list(page.over_result_or_empty()))

    def test_limit_must_be_positive(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            aas_repository.get_all_asset_administration_shells(_server(), limit=0)


class TestGetAssetAdministrationShellByIdReference(unittest.TestCase):
    def test_reference_to_another_shell(self) -> None:
        reference = aas_types.Reference(
            type=aas_types.ReferenceTypes.MODEL_REFERENCE,
            keys=[
                aas_types.Key(
                    type=aas_types.KeyTypes.ASSET_ADMINISTRATION_SHELL,
                    value="urn:example:aas:other",
                )
            ],
        )
        with self.assertRaises(icontract.ViolationError):
            aas_repository.get_asset_administration_shell_by_id_reference(
                _server(_response(200, reference)), _AAS_ID
            )


class TestThumbnail(unittest.TestCase):
    def test_download_conformant(self) -> None:
        with aas_repository.get_thumbnail(
            _server(
                http.Response(
                    status_code=200, headers={"Content-Type": "image/png"}, body=b"x"
                )
            ),
            _AAS_ID,
        ) as download:
            self.assertEqual([b"x"], list(download.iter_chunks()))

    def test_download_without_content_type(self) -> None:
        server = _server(http.Response(status_code=200, headers={}, body=b"x"))
        with (
            self.assertRaises(icontract.ViolationError) as context,
            aas_repository.get_thumbnail(server, _AAS_ID),
        ):
            pass
        self.assertIn("content type of the file", str(context.exception))

    def test_upload_and_delete_conformant(self) -> None:
        aas_repository.put_thumbnail(_server(_response(204, headers={})), _AAS_ID, b"x")
        aas_repository.delete_thumbnail(_server(_response(204, headers={})), _AAS_ID)


class TestQuery(unittest.TestCase):
    def test_shells(self) -> None:
        page = aas_repository.query_asset_administration_shells(
            _server(
                _response(
                    200,
                    aas_types.GetAssetAdministrationShellsResult(
                        paging_metadata=aas_types.PagingMetadata(),
                        result=[_example_shell()],
                    ),
                )
            ),
            tests_common.example_query(),
        )
        self.assertEqual(1, len(list(page.over_result_or_empty())))

    def test_empty_id(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            aas_repository.query_asset_administration_shell_ids(
                _server(
                    http.Response(
                        status_code=200,
                        headers={"Content-Type": "application/json"},
                        body=b'{"result": [""]}',
                    )
                ),
                tests_common.example_query(aas_types.QuerySelect.ID),
            )
        self.assertIn("are_identifiers", str(context.exception))


if __name__ == "__main__":
    unittest.main()
