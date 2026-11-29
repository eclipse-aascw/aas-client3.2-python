# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the operations of the Asset Administration Shell Repository API."""

import collections.abc
import datetime
import io
import unittest
import unittest.mock
from typing import Final, TypeVar

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

import tests.common as tests_common
from aas_client3_2 import _files
from aas_client3_2 import aas_repository
from aas_client3_2 import errors
from aas_client3_2 import http

#: Identifier of the example shell; its base64url encoding needs padding,
#: so the tests also check that the padding is removed
_AAS_ID: Final[str] = "urn:example:aas:1"

_SUBMODEL_ID: Final[str] = "https://example.com/ids/sm/1?x=ü"

_BASE_URL: Final[str] = tests_common.BASE_URL

T = TypeVar("T")


def _example_shell() -> aas_types.AssetAdministrationShell:
    return aas_types.AssetAdministrationShell(
        id=_AAS_ID,
        id_short="someShell",
        asset_information=_example_asset_information(),
    )


def _example_asset_information() -> aas_types.AssetInformation:
    return aas_types.AssetInformation(
        asset_kind=aas_types.AssetKind.INSTANCE,
        global_asset_id="urn:example:asset:1",
    )


def _example_submodel_reference() -> aas_types.Reference:
    return aas_types.Reference(
        type=aas_types.ReferenceTypes.MODEL_REFERENCE,
        keys=[aas_types.Key(type=aas_types.KeyTypes.SUBMODEL, value=_SUBMODEL_ID)],
    )


def _example_asset_id() -> aas_types.SpecificAssetID:
    return aas_types.SpecificAssetID(name="serialNumber", value="1234")


class _Case(tests_common.OperationCase):
    golden_dir_name = "aas_repository"


_respond = tests_common.respond

_no_content = tests_common.no_content


class TestShells(_Case):
    def test_get_all_asset_administration_shells(self) -> None:
        page = aas_types.GetAssetAdministrationShellsResult(
            paging_metadata=aas_types.PagingMetadata(cursor="next"),
            result=[_example_shell()],
        )

        got = self.call(
            lambda server: aas_repository.get_all_asset_administration_shells(
                server,
                asset_ids=[_example_asset_id(), _example_asset_id()],
                id_short="someShell",
                created_from=datetime.datetime(
                    2026, 1, 2, 3, 4, 5, tzinfo=datetime.timezone.utc
                ),
                updated_from=datetime.datetime(
                    2026,
                    6,
                    7,
                    8,
                    9,
                    10,
                    tzinfo=datetime.timezone(datetime.timedelta(hours=2)),
                ),
                limit=10,
                cursor="some cursor/with+special&chars",
            ),
            _respond(page),
            "get_all_asset_administration_shells",
        )
        self.assert_same_instance(page, got)

    def test_get_all_asset_administration_shells_without_query(self) -> None:
        page = aas_types.GetAssetAdministrationShellsResult(
            paging_metadata=aas_types.PagingMetadata()
        )
        got = self.call(
            aas_repository.get_all_asset_administration_shells,
            _respond(page),
            "get_all_asset_administration_shells_without_query",
        )
        self.assert_same_instance(page, got)

    def test_naive_date_time_is_rejected(self) -> None:
        transport = tests_common.FakeTransport([])
        with self.assertRaises(ValueError):
            aas_repository.get_all_asset_administration_shells(
                http.Server(transport=transport, base_url=_BASE_URL),
                created_from=datetime.datetime(2026, 1, 2),  # noqa: DTZ001
            )
        self.assertEqual([], transport.requests)

    def test_post_asset_administration_shell(self) -> None:
        got = self.call(
            lambda server: aas_repository.post_asset_administration_shell(
                server, _example_shell()
            ),
            _respond(_example_shell(), status_code=201),
            "post_asset_administration_shell",
        )
        self.assert_same_instance(_example_shell(), got)

    def test_get_all_asset_administration_shells_reference(self) -> None:
        page = aas_types.GetReferencesResult(
            paging_metadata=aas_types.PagingMetadata(),
            result=[_example_submodel_reference()],
        )
        got = self.call(
            lambda server: aas_repository.get_all_asset_administration_shells_reference(
                server, id_short="someShell", limit=1
            ),
            _respond(page),
            "get_all_asset_administration_shells_reference",
        )
        self.assert_same_instance(page, got)

    def test_get_asset_administration_shell_by_id(self) -> None:
        got = self.call(
            lambda server: aas_repository.get_asset_administration_shell_by_id(
                server, _AAS_ID
            ),
            _respond(_example_shell()),
            "get_asset_administration_shell_by_id",
        )
        self.assert_same_instance(_example_shell(), got)

    def test_put_asset_administration_shell_by_id(self) -> None:
        for response in [_no_content(), _respond(_example_shell(), status_code=201)]:
            self.call(
                lambda server: aas_repository.put_asset_administration_shell_by_id(
                    server, _AAS_ID, _example_shell()
                ),
                response,
                "put_asset_administration_shell_by_id",
            )

    def test_delete_asset_administration_shell_by_id(self) -> None:
        self.call(
            lambda server: aas_repository.delete_asset_administration_shell_by_id(
                server, _AAS_ID
            ),
            _no_content(),
            "delete_asset_administration_shell_by_id",
        )

    def test_get_asset_administration_shell_by_id_reference(self) -> None:
        reference = aas_types.Reference(
            type=aas_types.ReferenceTypes.MODEL_REFERENCE,
            keys=[
                aas_types.Key(
                    type=aas_types.KeyTypes.ASSET_ADMINISTRATION_SHELL, value=_AAS_ID
                )
            ],
        )
        got = self.call(
            lambda server: aas_repository.get_asset_administration_shell_by_id_reference(
                server, _AAS_ID
            ),
            _respond(reference),
            "get_asset_administration_shell_by_id_reference",
        )
        self.assert_same_instance(reference, got)


class TestAssetInformation(_Case):
    def test_get_asset_information(self) -> None:
        got = self.call(
            lambda server: aas_repository.get_asset_information(server, _AAS_ID),
            _respond(_example_asset_information()),
            "get_asset_information",
        )
        self.assert_same_instance(_example_asset_information(), got)

    def test_put_asset_information(self) -> None:
        self.call(
            lambda server: aas_repository.put_asset_information(
                server, _AAS_ID, _example_asset_information()
            ),
            _no_content(),
            "put_asset_information",
        )


class TestSubmodelReferences(_Case):
    def test_get_all_submodel_references(self) -> None:
        page = aas_types.GetReferencesResult(
            paging_metadata=aas_types.PagingMetadata(cursor="next"),
            result=[_example_submodel_reference()],
        )
        got = self.call(
            lambda server: aas_repository.get_all_submodel_references(
                server, _AAS_ID, limit=5, cursor="abc"
            ),
            _respond(page),
            "get_all_submodel_references",
        )
        self.assert_same_instance(page, got)

    def test_post_submodel_reference(self) -> None:
        got = self.call(
            lambda server: aas_repository.post_submodel_reference(
                server, _AAS_ID, _example_submodel_reference()
            ),
            _respond(_example_submodel_reference(), status_code=201),
            "post_submodel_reference",
        )
        self.assert_same_instance(_example_submodel_reference(), got)

    def test_delete_submodel_reference(self) -> None:
        self.call(
            lambda server: aas_repository.delete_submodel_reference(
                server, _AAS_ID, _SUBMODEL_ID
            ),
            _no_content(),
            "delete_submodel_reference",
        )


class TestThumbnail(_Case):
    def test_get_thumbnail(self) -> None:
        def read(server: http.Server) -> bytes:
            with aas_repository.get_thumbnail(server, _AAS_ID) as download:
                self.assertEqual("image/png", download.content_type)
                self.assertEqual("thumbnail.png", download.file_name)
                return b"".join(download.iter_chunks())

        got = self.call(
            read,
            http.Response(
                status_code=200,
                headers={
                    "Content-Type": "image/png",
                    "Content-Disposition": "attachment; filename=thumbnail.png",
                },
                body=b"\x89PNG",
            ),
            "get_thumbnail",
        )
        self.assertEqual(b"\x89PNG", got)

    def test_put_thumbnail(self) -> None:
        with unittest.mock.patch.object(
            _files, "new_boundary", return_value="boundary"
        ):
            self.call(
                lambda server: aas_repository.put_thumbnail(
                    server,
                    _AAS_ID,
                    io.BytesIO(b"\x89PNG"),
                    file_name="thumbnail.png",
                    content_type="image/png",
                ),
                _no_content(),
                "put_thumbnail",
            )

    def test_delete_thumbnail(self) -> None:
        self.call(
            lambda server: aas_repository.delete_thumbnail(server, _AAS_ID),
            _no_content(),
            "delete_thumbnail",
        )

    def test_delete_thumbnail_with_the_deprecated_200(self) -> None:
        transport = tests_common.FakeTransport(
            [http.Response(status_code=200, headers={}, body=b"")]
        )
        aas_repository.delete_thumbnail(
            http.Server(transport=transport, base_url=_BASE_URL), _AAS_ID
        )

    def test_get_missing_thumbnail(self) -> None:
        transport = tests_common.FakeTransport(
            [tests_common.json_response(404, b'{"messages": []}')]
        )
        server = http.Server(transport=transport, base_url=_BASE_URL)
        with (
            self.assertRaises(errors.NotFound),
            aas_repository.get_thumbnail(server, _AAS_ID),
        ):
            self.fail("No download is expected on an error")


class TestHistoryAndSigned(_Case):
    def test_get_asset_administration_shell_version_by_id_and_date(self) -> None:
        got = self.call(
            lambda server: (
                aas_repository.get_asset_administration_shell_version_by_id_and_date(
                    server,
                    _AAS_ID,
                    date=datetime.datetime(
                        2026,
                        11,
                        2,
                        13,
                        30,
                        tzinfo=datetime.timezone(datetime.timedelta(hours=1)),
                    ),
                )
            ),
            _respond(_example_shell()),
            "get_asset_administration_shell_version_by_id_and_date",
        )
        self.assert_same_instance(_example_shell(), got)

    def test_get_asset_administration_shell_by_id_signed(self) -> None:
        jws = tests_common.fake_jws(aas_jsonization.to_jsonable(_example_shell()))
        got = self.call(
            lambda server: aas_repository.get_asset_administration_shell_by_id_signed(
                server, _AAS_ID
            ),
            http.Response(
                status_code=200,
                headers={"Content-Type": "text/plain"},
                body=jws.encode("ascii"),
            ),
            "get_asset_administration_shell_by_id_signed",
        )
        self.assertEqual(jws, got)


class TestRecentChanges(_Case):
    def test_get_all_asset_administration_shells_recent_changes(self) -> None:
        page = aas_types.GetAllAssetAdministrationShellsRecentChangesResult(
            paging_metadata=aas_types.PagingMetadata(),
            result=[
                aas_types.AssetAdministrationShellRecentChange(
                    created_at="2026-01-01T00:00:00Z",
                    updated_at="2026-01-01T00:00:00Z",
                    id=_AAS_ID,
                    global_asset_id="urn:example:asset:1",
                )
            ],
        )
        got = self.call(
            lambda server: (
                aas_repository.get_all_asset_administration_shells_recent_changes(
                    server,
                    asset_ids=[_example_asset_id()],
                    id_short="someShell",
                    created_from=datetime.datetime(
                        2026, 1, 1, tzinfo=datetime.timezone.utc
                    ),
                    limit=5,
                    cursor="abc",
                )
            ),
            _respond(page),
            "get_all_asset_administration_shells_recent_changes",
        )
        self.assert_same_instance(page, got)


class TestQuery(_Case):
    def test_query_asset_administration_shells(self) -> None:
        page = aas_types.GetAssetAdministrationShellsResult(
            paging_metadata=aas_types.PagingMetadata(cursor="next"),
            result=[_example_shell()],
        )
        jsonable = aas_jsonization.to_jsonable(page)
        assert isinstance(jsonable, collections.abc.MutableMapping)
        jsonable["paging_metadata"]["resultType"] = "AssetAdministrationShell"

        got = self.call(
            lambda server: aas_repository.query_asset_administration_shells(
                server, tests_common.example_query(), limit=5, cursor="abc"
            ),
            tests_common.raw_json_response(jsonable),
            "query_asset_administration_shells",
        )
        self.assert_same_instance(page, got)

    def test_query_asset_administration_shell_ids(self) -> None:
        got = self.call(
            lambda server: aas_repository.query_asset_administration_shell_ids(
                server,
                tests_common.example_query(aas_types.QuerySelect.ID),
                limit=5,
                cursor="abc",
            ),
            tests_common.raw_json_response(
                {
                    "paging_metadata": {"cursor": "next", "resultType": "Identifier"},
                    "result": [_AAS_ID],
                }
            ),
            "query_asset_administration_shell_ids",
        )
        self.assertEqual("next", got.paging_metadata.cursor)
        self.assertEqual([_AAS_ID], list(got.over_result_or_empty()))

    def test_without_paging_metadata(self) -> None:
        # NOTE (mristin):
        # Unlike the other query results, QueryResultAssetAdministrationShell
        # does not require the paging metadata in the OpenAPI.
        transport = tests_common.FakeTransport(
            [
                tests_common.raw_json_response(
                    {"result": [aas_jsonization.to_jsonable(_example_shell())]}
                ),
                tests_common.raw_json_response({"result": [_AAS_ID]}),
            ]
        )
        server = http.Server(transport=transport, base_url=_BASE_URL)

        shells = aas_repository.query_asset_administration_shells(
            server, tests_common.example_query()
        )
        self.assertIsNone(shells.paging_metadata.cursor)
        self.assertEqual(1, len(list(shells.over_result_or_empty())))

        ids = aas_repository.query_asset_administration_shell_ids(
            server, tests_common.example_query(aas_types.QuerySelect.ID)
        )
        self.assertIsNone(ids.paging_metadata.cursor)
        self.assertEqual([_AAS_ID], list(ids.over_result_or_empty()))

    def test_refuses_the_other_select(self) -> None:
        server = http.Server(
            transport=tests_common.FakeTransport([]), base_url=_BASE_URL
        )
        with self.assertRaises(ValueError):
            aas_repository.query_asset_administration_shells(
                server, tests_common.example_query(aas_types.QuerySelect.ID)
            )
        with self.assertRaises(ValueError):
            aas_repository.query_asset_administration_shell_ids(
                server, tests_common.example_query()
            )


class TestErrors(unittest.TestCase):
    def _server(self, response: http.Response) -> http.Server:
        return http.Server(
            transport=tests_common.FakeTransport([response]), base_url=_BASE_URL
        )

    def test_not_found(self) -> None:
        result = aas_types.Result(
            messages=[
                aas_types.Message(
                    message_type=aas_types.MessageTypeEnum.ERROR, text="Not found"
                )
            ]
        )
        with self.assertRaises(errors.NotFound) as context:
            aas_repository.get_asset_administration_shell_by_id(
                self._server(_respond(result, status_code=404)), _AAS_ID
            )

        assert context.exception.result is not None
        self.assertEqual(
            ["Not found"],
            [
                message.text
                for message in context.exception.result.over_messages_or_empty()
            ],
        )

    def test_unexpected_success_status_code(self) -> None:
        # NOTE (mristin):
        # The specification mandates 201 for creating a shell, so 200 is an error.
        with self.assertRaises(errors.HttpError) as context:
            aas_repository.post_asset_administration_shell(
                self._server(_respond(_example_shell(), status_code=200)),
                _example_shell(),
            )
        self.assertEqual(200, context.exception.response.status_code)

    def test_invalid_json(self) -> None:
        with self.assertRaises(errors.UnexpectedResponse) as context:
            aas_repository.get_asset_information(
                self._server(tests_common.json_response(200, b"{not json")), _AAS_ID
            )
        self.assertIsInstance(context.exception.error, ValueError)

    def test_invalid_instance(self) -> None:
        with self.assertRaises(errors.UnexpectedResponse) as context:
            aas_repository.get_asset_information(
                self._server(
                    tests_common.json_response(200, b'{"assetKind": "Unknown"}')
                ),
                _AAS_ID,
            )
        self.assertIsInstance(
            context.exception.error, aas_jsonization.DeserializationException
        )
        self.assertIn("assetKind", str(context.exception))


if __name__ == "__main__":
    unittest.main()
