# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the operations of the Submodel Repository API."""

from typing import Final
import collections.abc
import datetime
import io
import json
import unittest
import unittest.mock

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

import tests.common as tests_common
from aas_client3_2 import _files
from aas_client3_2 import _metadata
from aas_client3_2 import discovery
from aas_client3_2 import errors
from aas_client3_2 import http
from aas_client3_2 import submodel_repository

#: Identifier of the example submodel; it contains characters which need encoding
_SUBMODEL_ID: Final[str] = "https://example.com/ids/sm/1?x=ü"

#: ID-short path with an index, so that the tests also check its URL-encoding
_ID_SHORT_PATH: Final[str] = "motor.list[0]"


def _server(response: http.Response) -> http.Server:
    return http.Server(
        transport=tests_common.FakeTransport([response]),
        base_url=tests_common.BASE_URL,
    )


def _example_semantic_id() -> aas_types.Reference:
    return aas_types.Reference(
        type=aas_types.ReferenceTypes.EXTERNAL_REFERENCE,
        keys=[
            aas_types.Key(
                type=aas_types.KeyTypes.GLOBAL_REFERENCE,
                value="https://example.com/semantics/nameplate",
            )
        ],
    )


def _example_property() -> aas_types.Property:
    return aas_types.Property(
        id_short="speed",
        value_type=aas_types.DataTypeDefXSD.DOUBLE,
        value="1.5",
    )


def _example_submodel() -> aas_types.Submodel:
    return aas_types.Submodel(
        id=_SUBMODEL_ID,
        id_short="someSubmodel",
        semantic_id=_example_semantic_id(),
        submodel_elements=[
            _example_property(),
            aas_types.SubmodelElementCollection(
                id_short="motor", value=[_example_property()]
            ),
        ],
    )


def _example_submodel_metadata() -> aas_types.SubmodelMetadata:
    return aas_types.SubmodelMetadata(
        id=_SUBMODEL_ID, id_short="someSubmodel", semantic_id=_example_semantic_id()
    )


def _example_property_metadata() -> aas_types.PropertyMetadata:
    return aas_types.PropertyMetadata(
        id_short="speed", value_type=aas_types.DataTypeDefXSD.DOUBLE
    )


class _Case(tests_common.OperationCase):
    golden_dir_name = "submodel_repository"


class TestSubmodels(_Case):
    def test_get_all_submodels(self) -> None:
        page = aas_types.GetSubmodelsResult(
            paging_metadata=aas_types.PagingMetadata(cursor="next"),
            result=[_example_submodel()],
        )
        got = self.call(
            lambda server: submodel_repository.get_all_submodels(
                server,
                semantic_id=_example_semantic_id(),
                id_short="someSubmodel",
                created_from=datetime.datetime(
                    2026, 1, 2, 3, 4, 5, tzinfo=datetime.timezone.utc
                ),
                updated_from=datetime.datetime(
                    2026, 6, 7, 8, 9, 10, tzinfo=datetime.timezone.utc
                ),
                limit=10,
                cursor="abc",
                level=aas_types.Level.CORE,
                extent=aas_types.Extent.WITH_BLOB_VALUE,
            ),
            tests_common.respond(page),
            "get_all_submodels",
        )
        self.assert_same_instance(page, got)

    def test_get_all_submodels_without_query(self) -> None:
        page = aas_types.GetSubmodelsResult(
            paging_metadata=aas_types.PagingMetadata(), result=[]
        )
        got = self.call(
            submodel_repository.get_all_submodels,
            tests_common.respond(page),
            "get_all_submodels_without_query",
        )
        self.assert_same_instance(page, got)

    def test_post_submodel(self) -> None:
        got = self.call(
            lambda server: submodel_repository.post_submodel(
                server, _example_submodel()
            ),
            tests_common.respond(_example_submodel(), status_code=201),
            "post_submodel",
        )
        self.assert_same_instance(_example_submodel(), got)

    def test_get_all_submodels_metadata(self) -> None:
        page = aas_types.GetSubmodelsMetadataResult(
            paging_metadata=aas_types.PagingMetadata(cursor="next"),
            result=[_example_submodel_metadata()],
        )
        got = self.call(
            lambda server: submodel_repository.get_all_submodels_metadata(
                server, id_short="someSubmodel", limit=1, cursor="abc"
            ),
            tests_common.respond_metadata_page(page),
            "get_all_submodels_metadata",
        )
        self.assert_same_instance(page, got)

    def test_get_all_submodels_reference(self) -> None:
        page = aas_types.GetReferencesResult(
            paging_metadata=aas_types.PagingMetadata(),
            result=[
                aas_types.Reference(
                    type=aas_types.ReferenceTypes.MODEL_REFERENCE,
                    keys=[
                        aas_types.Key(
                            type=aas_types.KeyTypes.SUBMODEL, value=_SUBMODEL_ID
                        )
                    ],
                )
            ],
        )
        got = self.call(
            lambda server: submodel_repository.get_all_submodels_reference(
                server, semantic_id=_example_semantic_id(), limit=1
            ),
            tests_common.respond(page),
            "get_all_submodels_reference",
        )
        self.assert_same_instance(page, got)

    def test_get_submodel_by_id(self) -> None:
        got = self.call(
            lambda server: submodel_repository.get_submodel_by_id(
                server,
                _SUBMODEL_ID,
                level=aas_types.Level.DEEP,
                extent=aas_types.Extent.WITHOUT_BLOB_VALUE,
            ),
            tests_common.respond(_example_submodel()),
            "get_submodel_by_id",
        )
        self.assert_same_instance(_example_submodel(), got)

    def test_put_submodel_by_id(self) -> None:
        for response in [
            tests_common.no_content(),
            tests_common.respond(_example_submodel(), status_code=201),
        ]:
            self.call(
                lambda server: submodel_repository.put_submodel_by_id(
                    server, _SUBMODEL_ID, _example_submodel()
                ),
                response,
                "put_submodel_by_id",
            )

    def test_patch_submodel_by_id(self) -> None:
        self.call(
            lambda server: submodel_repository.patch_submodel_by_id(
                server, _SUBMODEL_ID, _example_submodel()
            ),
            tests_common.no_content(),
            "patch_submodel_by_id",
        )

    def test_delete_submodel_by_id(self) -> None:
        self.call(
            lambda server: submodel_repository.delete_submodel_by_id(
                server, _SUBMODEL_ID
            ),
            tests_common.no_content(),
            "delete_submodel_by_id",
        )

    def test_get_submodel_by_id_metadata(self) -> None:
        got = self.call(
            lambda server: submodel_repository.get_submodel_by_id_metadata(
                server, _SUBMODEL_ID
            ),
            tests_common.respond_metadata(_example_submodel_metadata()),
            "get_submodel_by_id_metadata",
        )
        self.assert_same_instance(_example_submodel_metadata(), got)

    def test_patch_submodel_by_id_metadata(self) -> None:
        self.call(
            lambda server: submodel_repository.patch_submodel_by_id_metadata(
                server, _SUBMODEL_ID, _example_submodel_metadata()
            ),
            tests_common.no_content(),
            "patch_submodel_by_id_metadata",
        )

    def test_get_submodel_by_id_reference(self) -> None:
        reference = aas_types.Reference(
            type=aas_types.ReferenceTypes.MODEL_REFERENCE,
            keys=[aas_types.Key(type=aas_types.KeyTypes.SUBMODEL, value=_SUBMODEL_ID)],
        )
        got = self.call(
            lambda server: submodel_repository.get_submodel_by_id_reference(
                server, _SUBMODEL_ID
            ),
            tests_common.respond(reference),
            "get_submodel_by_id_reference",
        )
        self.assert_same_instance(reference, got)


class TestSubmodelElements(_Case):
    def test_get_all_submodel_elements(self) -> None:
        page = aas_types.GetSubmodelElementsResult(
            paging_metadata=aas_types.PagingMetadata(cursor="next"),
            result=[_example_property()],
        )
        got = self.call(
            lambda server: submodel_repository.get_all_submodel_elements(
                server,
                _SUBMODEL_ID,
                limit=5,
                cursor="abc",
                level=aas_types.Level.DEEP,
                extent=aas_types.Extent.WITH_BLOB_VALUE,
            ),
            tests_common.respond(page),
            "get_all_submodel_elements",
        )
        self.assert_same_instance(page, got)

    def test_post_submodel_element(self) -> None:
        got = self.call(
            lambda server: submodel_repository.post_submodel_element(
                server, _SUBMODEL_ID, _example_property()
            ),
            tests_common.respond(_example_property(), status_code=201),
            "post_submodel_element",
        )
        self.assert_same_instance(_example_property(), got)

    def test_get_all_submodel_elements_metadata(self) -> None:
        page = aas_types.GetSubmodelElementsMetadataResult(
            paging_metadata=aas_types.PagingMetadata(),
            result=[
                _example_property_metadata(),
                aas_types.SubmodelElementCollectionMetadata(id_short="motor"),
            ],
        )
        got = self.call(
            lambda server: submodel_repository.get_all_submodel_elements_metadata(
                server, _SUBMODEL_ID, limit=5, cursor="abc"
            ),
            tests_common.respond_metadata_page(page),
            "get_all_submodel_elements_metadata",
        )
        self.assert_same_instance(page, got)

    def test_get_submodel_element_by_path(self) -> None:
        got = self.call(
            lambda server: submodel_repository.get_submodel_element_by_path(
                server, _SUBMODEL_ID, _ID_SHORT_PATH, level=aas_types.Level.CORE
            ),
            tests_common.respond(_example_property()),
            "get_submodel_element_by_path",
        )
        self.assert_same_instance(_example_property(), got)

    def test_post_submodel_element_by_path(self) -> None:
        got = self.call(
            lambda server: submodel_repository.post_submodel_element_by_path(
                server, _SUBMODEL_ID, "motor", _example_property()
            ),
            tests_common.respond(_example_property(), status_code=201),
            "post_submodel_element_by_path",
        )
        self.assert_same_instance(_example_property(), got)

    def test_put_submodel_element_by_path(self) -> None:
        for response in [
            tests_common.no_content(),
            tests_common.respond(_example_property(), status_code=201),
        ]:
            self.call(
                lambda server: submodel_repository.put_submodel_element_by_path(
                    server, _SUBMODEL_ID, "motor.speed", _example_property()
                ),
                response,
                "put_submodel_element_by_path",
            )

    def test_patch_submodel_element_by_path(self) -> None:
        self.call(
            lambda server: submodel_repository.patch_submodel_element_by_path(
                server, _SUBMODEL_ID, "motor.speed", _example_property()
            ),
            tests_common.no_content(),
            "patch_submodel_element_by_path",
        )

    def test_delete_submodel_element_by_path(self) -> None:
        self.call(
            lambda server: submodel_repository.delete_submodel_element_by_path(
                server, _SUBMODEL_ID, _ID_SHORT_PATH
            ),
            tests_common.no_content(),
            "delete_submodel_element_by_path",
        )

    def test_get_submodel_element_by_path_metadata(self) -> None:
        got = self.call(
            lambda server: submodel_repository.get_submodel_element_by_path_metadata(
                server, _SUBMODEL_ID, _ID_SHORT_PATH
            ),
            tests_common.respond_metadata(_example_property_metadata()),
            "get_submodel_element_by_path_metadata",
        )
        self.assert_same_instance(_example_property_metadata(), got)

    def test_patch_submodel_element_by_path_metadata(self) -> None:
        self.call(
            lambda server: (
                submodel_repository.patch_submodel_element_by_path_metadata(
                    server, _SUBMODEL_ID, "motor.speed", _example_property_metadata()
                )
            ),
            tests_common.no_content(),
            "patch_submodel_element_by_path_metadata",
        )


class TestMetadataModelType(unittest.TestCase):
    def test_sent_with_the_model_type_of_the_normal_class(self) -> None:
        jsonable = json.loads(_metadata.serialize(_example_property_metadata()))
        self.assertEqual("Property", jsonable["modelType"])

    def test_round_trip(self) -> None:
        expected = aas_jsonization.to_jsonable(_example_submodel_metadata())
        jsonable = aas_jsonization.to_jsonable(_example_submodel_metadata())
        _metadata.strip_metadata_suffix_from_model_type_in_situ(jsonable)
        _metadata.append_metadata_suffix_to_model_type_in_situ(jsonable)
        self.assertEqual(expected, jsonable)

    def test_page_without_result(self) -> None:
        page = aas_types.GetSubmodelsMetadataResult(
            paging_metadata=aas_types.PagingMetadata()
        )
        got = submodel_repository.get_all_submodels_metadata(
            http.Server(
                transport=tests_common.FakeTransport([tests_common.respond(page)]),
                base_url=tests_common.BASE_URL,
            )
        )
        self.assertIsNone(got.result)


class TestValueOnly(_Case):
    def test_get_all_submodels_value_only(self) -> None:
        page = aas_types.GetSubmodelsValueResult(
            paging_metadata=aas_types.PagingMetadata(cursor="next"),
            result=[{"speed": 1.5, "motor": {"speed": 1.5}}],
        )
        got = self.call(
            lambda server: submodel_repository.get_all_submodels_value_only(
                server,
                semantic_id=_example_semantic_id(),
                id_short="someSubmodel",
                limit=10,
                cursor="abc",
                level=aas_types.Level.CORE,
                extent=aas_types.Extent.WITH_BLOB_VALUE,
            ),
            tests_common.respond(page),
            "get_all_submodels_value_only",
        )
        self.assert_same_instance(page, got)

    def test_get_submodel_by_id_value_only(self) -> None:
        got = self.call(
            lambda server: submodel_repository.get_submodel_by_id_value_only(
                server, _SUBMODEL_ID, level=aas_types.Level.CORE
            ),
            tests_common.json_response(200, b'{"speed": 1.5, "motor": {"n": 5}}'),
            "get_submodel_by_id_value_only",
        )
        self.assertEqual({"speed": 1.5, "motor": {"n": 5.0}}, got)

    def test_patch_submodel_by_id_value_only(self) -> None:
        self.call(
            lambda server: submodel_repository.patch_submodel_by_id_value_only(
                server, _SUBMODEL_ID, _example_submodel()
            ),
            tests_common.no_content(),
            "patch_submodel_by_id_value_only",
        )

    def test_get_all_submodel_elements_value_only(self) -> None:
        page = aas_types.GetSubmodelElementsValueResult(
            paging_metadata=aas_types.PagingMetadata(),
            result=[{"speed": 1.5}, {"readings": [10.0, None]}],
        )
        got = self.call(
            lambda server: submodel_repository.get_all_submodel_elements_value_only(
                server, _SUBMODEL_ID, limit=2, cursor="abc"
            ),
            tests_common.respond(page),
            "get_all_submodel_elements_value_only",
        )
        self.assert_same_instance(page, got)

    def test_get_submodel_element_by_path_value_only(self) -> None:
        got = self.call(
            lambda server: (
                submodel_repository.get_submodel_element_by_path_value_only(
                    server,
                    _SUBMODEL_ID,
                    _ID_SHORT_PATH,
                    extent=aas_types.Extent.WITH_BLOB_VALUE,
                )
            ),
            tests_common.json_response(200, b"5"),
            "get_submodel_element_by_path_value_only",
        )

        # NOTE (mristin):
        # aas-core3.2 parses every JSON number as a float.
        self.assertIsInstance(got, float)
        self.assertEqual(5.0, got)

    def test_patch_submodel_element_by_path_value_only(self) -> None:
        self.call(
            lambda server: (
                submodel_repository.patch_submodel_element_by_path_value_only(
                    server, _SUBMODEL_ID, "motor.speed", _example_property()
                )
            ),
            tests_common.no_content(),
            "patch_submodel_element_by_path_value_only",
        )

    def test_patch_of_an_operation_is_refused(self) -> None:
        transport = tests_common.FakeTransport([])
        with self.assertRaises(ValueError):
            submodel_repository.patch_submodel_element_by_path_value_only(
                http.Server(transport=transport, base_url=tests_common.BASE_URL),
                _SUBMODEL_ID,
                "operation",
                aas_types.Operation(id_short="operation"),
            )
        self.assertEqual([], transport.requests)


def _element_reference(*keys: aas_types.Key) -> aas_types.Reference:
    return aas_types.Reference(
        type=aas_types.ReferenceTypes.MODEL_REFERENCE,
        keys=[aas_types.Key(type=aas_types.KeyTypes.SUBMODEL, value=_SUBMODEL_ID)]
        + list(keys),
    )


class TestReferenceAndPath(_Case):
    def test_get_all_submodels_path(self) -> None:
        page = aas_types.GetPathItemsResult(
            paging_metadata=aas_types.PagingMetadata(cursor="next"),
            result=["motor", "motor.speed"],
        )
        got = self.call(
            lambda server: submodel_repository.get_all_submodels_path(
                server,
                semantic_id=_example_semantic_id(),
                id_short="someSubmodel",
                limit=10,
                cursor="abc",
                level=aas_types.Level.CORE,
            ),
            tests_common.respond(page),
            "get_all_submodels_path",
        )
        self.assert_same_instance(page, got)

    def test_get_submodel_by_id_path(self) -> None:
        got = self.call(
            lambda server: submodel_repository.get_submodel_by_id_path(
                server, _SUBMODEL_ID, level=aas_types.Level.DEEP
            ),
            tests_common.json_response(200, b'["motor", "motor.list[0]"]'),
            "get_submodel_by_id_path",
        )
        self.assertEqual(["motor", "motor.list[0]"], got)

    def test_get_all_submodel_elements_reference(self) -> None:
        page = aas_types.GetReferencesResult(
            paging_metadata=aas_types.PagingMetadata(),
            result=[
                _element_reference(
                    aas_types.Key(type=aas_types.KeyTypes.PROPERTY, value="speed")
                )
            ],
        )
        got = self.call(
            lambda server: submodel_repository.get_all_submodel_elements_reference(
                server, _SUBMODEL_ID, limit=2, cursor="abc"
            ),
            tests_common.respond(page),
            "get_all_submodel_elements_reference",
        )
        self.assert_same_instance(page, got)

    def test_get_all_submodel_elements_path(self) -> None:
        page = aas_types.GetPathItemsResult(
            paging_metadata=aas_types.PagingMetadata(),
            result=["motor", "motor.speed"],
        )
        got = self.call(
            lambda server: submodel_repository.get_all_submodel_elements_path(
                server,
                _SUBMODEL_ID,
                limit=2,
                cursor="abc",
                level=aas_types.Level.CORE,
            ),
            tests_common.respond(page),
            "get_all_submodel_elements_path",
        )
        self.assert_same_instance(page, got)

    def test_get_submodel_element_by_path_reference(self) -> None:
        reference = _element_reference(
            aas_types.Key(
                type=aas_types.KeyTypes.SUBMODEL_ELEMENT_COLLECTION, value="motor"
            ),
            aas_types.Key(type=aas_types.KeyTypes.SUBMODEL_ELEMENT_LIST, value="list"),
            aas_types.Key(type=aas_types.KeyTypes.PROPERTY, value="0"),
        )
        got = self.call(
            lambda server: (
                submodel_repository.get_submodel_element_by_path_reference(
                    server, _SUBMODEL_ID, _ID_SHORT_PATH
                )
            ),
            tests_common.respond(reference),
            "get_submodel_element_by_path_reference",
        )
        self.assert_same_instance(reference, got)

    def test_get_submodel_element_by_path_path(self) -> None:
        got = self.call(
            lambda server: submodel_repository.get_submodel_element_by_path_path(
                server, _SUBMODEL_ID, "motor", level=aas_types.Level.CORE
            ),
            tests_common.json_response(200, b'["motor", "motor.speed"]'),
            "get_submodel_element_by_path_path",
        )
        self.assertEqual(["motor", "motor.speed"], got)


class TestFiles(_Case):
    def test_get_file_by_path(self) -> None:
        def read(server: http.Server) -> bytes:
            with submodel_repository.get_file_by_path(
                server, _SUBMODEL_ID, _ID_SHORT_PATH
            ) as download:
                self.assertEqual("application/pdf", download.content_type)
                self.assertEqual("manual.pdf", download.file_name)
                return b"".join(download.iter_chunks())

        got = self.call(
            read,
            http.Response(
                status_code=200,
                headers={
                    "Content-Type": "application/pdf",
                    "Content-Disposition": "attachment; filename=manual.pdf",
                },
                body=b"%PDF",
            ),
            "get_file_by_path",
        )
        self.assertEqual(b"%PDF", got)

    def test_put_file_by_path(self) -> None:
        with unittest.mock.patch.object(
            _files, "new_boundary", return_value="boundary"
        ):
            self.call(
                lambda server: submodel_repository.put_file_by_path(
                    server,
                    _SUBMODEL_ID,
                    _ID_SHORT_PATH,
                    io.BytesIO(b"%PDF"),
                    file_name="manual.pdf",
                    content_type="application/pdf",
                ),
                tests_common.no_content(),
                "put_file_by_path",
            )

    def test_delete_file_by_path(self) -> None:
        self.call(
            lambda server: submodel_repository.delete_file_by_path(
                server, _SUBMODEL_ID, _ID_SHORT_PATH
            ),
            http.Response(status_code=200, headers={}, body=b""),
            "delete_file_by_path",
        )

    def test_put_of_a_pipe_is_refused(self) -> None:
        class Pipe(io.BytesIO):
            def seekable(self) -> bool:
                return False

        transport = tests_common.FakeTransport([])
        with self.assertRaises(ValueError):
            submodel_repository.put_file_by_path(
                http.Server(transport=transport, base_url=tests_common.BASE_URL),
                _SUBMODEL_ID,
                _ID_SHORT_PATH,
                Pipe(b"%PDF"),
            )
        self.assertEqual([], transport.requests)

    def test_get_file_of_an_element_which_is_not_a_file(self) -> None:
        transport = tests_common.FakeTransport(
            [tests_common.json_response(405, b'{"messages": []}')]
        )
        server = http.Server(transport=transport, base_url=tests_common.BASE_URL)
        with (
            self.assertRaises(errors.MethodNotAllowed),
            submodel_repository.get_file_by_path(server, _SUBMODEL_ID, "speed"),
        ):
            self.fail("No download is expected on an error")


def _example_operation_variable() -> aas_types.OperationVariable:
    return aas_types.OperationVariable(
        value=aas_types.Property(
            id_short="count", value_type=aas_types.DataTypeDefXSD.INT, value="5"
        )
    )


def _example_operation_result() -> aas_types.OperationResult:
    return aas_types.OperationResult(
        execution_state=aas_types.ExecutionState.COMPLETED,
        success=True,
        output_arguments=[_example_operation_variable()],
    )


def _example_operation_result_value_only() -> aas_types.OperationResultValueOnly:
    return aas_types.OperationResultValueOnly(
        execution_state=aas_types.ExecutionState.COMPLETED,
        success=True,
        output_arguments={"count": 5.0},
    )


_OPERATION_PATH: Final[str] = "control.start"

_HANDLE_ID: Final[str] = "SMREPO-ASYNC-0WWh_q3M"


def _accepted() -> http.Response:
    return http.Response(
        status_code=202,
        headers={
            "Location": (
                "http://localhost/submodels/x/submodel-elements/control.start"
                f"/operation-status/{_HANDLE_ID}"
            )
        },
        body=b"",
    )


class TestInvocation(_Case):
    def test_invoke_operation(self) -> None:
        got = self.call(
            lambda server: submodel_repository.invoke_operation(
                server,
                _SUBMODEL_ID,
                _OPERATION_PATH,
                aas_types.OperationRequest(
                    input_arguments=[_example_operation_variable()],
                    client_timeout_duration="PT30S",
                ),
            ),
            tests_common.respond(_example_operation_result()),
            "invoke_operation",
        )
        self.assert_same_instance(_example_operation_result(), got)

    def test_invoke_operation_value_only(self) -> None:
        got = self.call(
            lambda server: submodel_repository.invoke_operation_value_only(
                server,
                _SUBMODEL_ID,
                _OPERATION_PATH,
                aas_types.OperationRequestValueOnly(input_arguments={"count": 5}),
            ),
            tests_common.respond(_example_operation_result_value_only()),
            "invoke_operation_value_only",
        )
        self.assert_same_instance(_example_operation_result_value_only(), got)

    def test_invoke_operation_async(self) -> None:
        got = self.call(
            lambda server: submodel_repository.invoke_operation_async(
                server,
                _SUBMODEL_ID,
                _OPERATION_PATH,
                aas_types.OperationRequestAsync(
                    client_timeout_duration="PT30S",
                    input_arguments=[_example_operation_variable()],
                ),
            ),
            _accepted(),
            "invoke_operation_async",
        )
        self.assertEqual(_HANDLE_ID, got.handle_id)

    def test_invoke_operation_async_value_only(self) -> None:
        got = self.call(
            lambda server: submodel_repository.invoke_operation_async_value_only(
                server,
                _SUBMODEL_ID,
                _OPERATION_PATH,
                aas_types.OperationRequestAsyncValueOnly(
                    client_timeout_duration="PT30S", input_arguments={"count": 5}
                ),
            ),
            _accepted(),
            "invoke_operation_async_value_only",
        )
        self.assertEqual(_HANDLE_ID, got.handle_id)

    def test_get_operation_async_status(self) -> None:
        running = aas_types.BaseOperationResult(
            execution_state=aas_types.ExecutionState.RUNNING, success=True
        )
        got = self.call(
            lambda server: submodel_repository.get_operation_async_status(
                server, _SUBMODEL_ID, _OPERATION_PATH, _HANDLE_ID
            ),
            tests_common.respond(running),
            "get_operation_async_status",
        )
        self.assert_same_instance(running, got)

    def test_get_operation_async_result(self) -> None:
        got = self.call(
            lambda server: submodel_repository.get_operation_async_result(
                server, _SUBMODEL_ID, _OPERATION_PATH, _HANDLE_ID
            ),
            tests_common.respond(_example_operation_result()),
            "get_operation_async_result",
        )
        self.assert_same_instance(_example_operation_result(), got)

    def test_get_operation_async_result_value_only(self) -> None:
        got = self.call(
            lambda server: submodel_repository.get_operation_async_result_value_only(
                server, _SUBMODEL_ID, _OPERATION_PATH, _HANDLE_ID
            ),
            tests_common.respond(_example_operation_result_value_only()),
            "get_operation_async_result_value_only",
        )
        self.assert_same_instance(_example_operation_result_value_only(), got)

    def test_status_follows_a_redirect_which_the_transport_did_not(self) -> None:
        failed = aas_types.OperationResult(
            execution_state=aas_types.ExecutionState.FAILED, success=False
        )
        transport = tests_common.FakeTransport(
            [
                http.Response(
                    status_code=302,
                    headers={"Location": f"../operation-results/{_HANDLE_ID}"},
                    body=b"",
                ),
                tests_common.respond(failed),
            ]
        )
        status = submodel_repository.get_operation_async_status(
            http.Server(transport=transport, base_url=tests_common.BASE_URL),
            _SUBMODEL_ID,
            _OPERATION_PATH,
            _HANDLE_ID,
        )
        self.assertEqual(aas_types.ExecutionState.FAILED, status.execution_state)

        status_request, result_request = transport.requests
        self.assertEqual(
            status_request.url.replace("/operation-status/", "/operation-results/"),
            result_request.url,
        )

    def test_status_does_not_follow_a_redirect_to_another_origin(self) -> None:
        transport = tests_common.FakeTransport(
            [
                http.Response(
                    status_code=302,
                    headers={"Location": "https://elsewhere.com/operation-results/h"},
                    body=b"",
                )
            ]
        )
        with self.assertRaises(errors.UnexpectedResponse) as context:
            submodel_repository.get_operation_async_status(
                http.Server(transport=transport, base_url=tests_common.BASE_URL),
                _SUBMODEL_ID,
                _OPERATION_PATH,
                _HANDLE_ID,
            )
        self.assertIn("elsewhere.com", str(context.exception))
        self.assertEqual(1, len(transport.requests))

    def test_invoke_of_an_element_which_is_not_an_operation(self) -> None:
        transport = tests_common.FakeTransport(
            [tests_common.json_response(405, b'{"messages": []}')]
        )
        with self.assertRaises(errors.MethodNotAllowed):
            submodel_repository.invoke_operation(
                http.Server(transport=transport, base_url=tests_common.BASE_URL),
                _SUBMODEL_ID,
                "speed",
                aas_types.OperationRequest(),
            )


class TestHistoryAndSigned(_Case):
    def test_get_submodel_version_by_id_and_date(self) -> None:
        got = self.call(
            lambda server: submodel_repository.get_submodel_version_by_id_and_date(
                server,
                _SUBMODEL_ID,
                date=datetime.datetime(
                    2026, 11, 2, 12, 30, 15, 250000, tzinfo=datetime.timezone.utc
                ),
                level=aas_types.Level.CORE,
                extent=aas_types.Extent.WITHOUT_BLOB_VALUE,
            ),
            tests_common.respond(_example_submodel()),
            "get_submodel_version_by_id_and_date",
        )
        self.assert_same_instance(_example_submodel(), got)

    def test_get_submodel_version_by_id_and_date_latest(self) -> None:
        self.call(
            lambda server: submodel_repository.get_submodel_version_by_id_and_date(
                server, _SUBMODEL_ID
            ),
            tests_common.respond(_example_submodel()),
            "get_submodel_version_by_id_and_date_latest",
        )

    def test_date_without_a_time_zone(self) -> None:
        transport = tests_common.FakeTransport([])
        with self.assertRaises(ValueError):
            submodel_repository.get_submodel_version_by_id_and_date(
                http.Server(transport=transport, base_url=tests_common.BASE_URL),
                _SUBMODEL_ID,
                date=datetime.datetime(2026, 11, 2),  # noqa: DTZ001
            )
        self.assertEqual([], transport.requests)

    def test_get_submodel_by_id_signed(self) -> None:
        jws = tests_common.fake_jws(aas_jsonization.to_jsonable(_example_submodel()))
        got = self.call(
            lambda server: submodel_repository.get_submodel_by_id_signed(
                server, _SUBMODEL_ID
            ),
            http.Response(
                status_code=200,
                headers={"Content-Type": "text/plain"},
                body=jws.encode("ascii"),
            ),
            "get_submodel_by_id_signed",
        )
        self.assertEqual(jws, got)


class TestRecentChanges(_Case):
    def test_get_all_submodels_recent_changes(self) -> None:
        page = aas_types.GetAllSubmodelsRecentChangesResult(
            paging_metadata=aas_types.PagingMetadata(cursor="next"),
            result=[
                aas_types.SubmodelRecentChange(
                    created_at="2026-01-01T00:00:00Z",
                    updated_at="2026-06-01T00:00:00Z",
                    id=_SUBMODEL_ID,
                    semantic_id=_example_semantic_id(),
                )
            ],
        )
        got = self.call(
            lambda server: submodel_repository.get_all_submodels_recent_changes(
                server,
                semantic_id=_example_semantic_id(),
                id_short="motor",
                created_from=datetime.datetime(
                    2026, 1, 1, tzinfo=datetime.timezone.utc
                ),
                updated_from=datetime.datetime(
                    2026, 3, 1, tzinfo=datetime.timezone.utc
                ),
                limit=5,
                cursor="abc",
            ),
            tests_common.respond(page),
            "get_all_submodels_recent_changes",
        )
        self.assert_same_instance(page, got)


class TestQuery(_Case):
    def test_query_submodels(self) -> None:
        page = aas_types.GetSubmodelsResult(
            paging_metadata=aas_types.PagingMetadata(cursor="next"),
            result=[_example_submodel()],
        )
        jsonable = aas_jsonization.to_jsonable(page)
        assert isinstance(jsonable, collections.abc.MutableMapping)
        jsonable["paging_metadata"]["resultType"] = "Submodel"

        got = self.call(
            lambda server: submodel_repository.query_submodels(
                server, tests_common.example_query(), limit=5, cursor="abc"
            ),
            tests_common.raw_json_response(jsonable),
            "query_submodels",
        )
        self.assert_same_instance(page, got)

    def test_query_submodels_without_result_type(self) -> None:
        page = aas_types.GetSubmodelsResult(
            paging_metadata=aas_types.PagingMetadata(), result=[_example_submodel()]
        )
        got = submodel_repository.query_submodels(
            _server(tests_common.respond(page)), tests_common.example_query()
        )
        self.assert_same_instance(page, got)

    def test_query_submodel_ids(self) -> None:
        got = self.call(
            lambda server: submodel_repository.query_submodel_ids(
                server,
                tests_common.example_query(aas_types.QuerySelect.ID),
                limit=5,
                cursor="abc",
            ),
            tests_common.raw_json_response(
                {
                    "paging_metadata": {"cursor": "next", "resultType": "Identifier"},
                    "result": [_SUBMODEL_ID],
                }
            ),
            "query_submodel_ids",
        )
        self.assertEqual("next", got.paging_metadata.cursor)
        self.assertEqual([_SUBMODEL_ID], list(got.over_result_or_empty()))

    def test_query_submodels_refuses_to_select_ids(self) -> None:
        transport = tests_common.FakeTransport([])
        with self.assertRaises(ValueError) as context:
            submodel_repository.query_submodels(
                http.Server(transport=transport, base_url=tests_common.BASE_URL),
                tests_common.example_query(aas_types.QuerySelect.ID),
            )
        self.assertIn("query_submodel_ids", str(context.exception))
        self.assertEqual([], transport.requests)

    def test_query_submodel_ids_refuses_to_select_objects(self) -> None:
        transport = tests_common.FakeTransport([])
        with self.assertRaises(ValueError) as context:
            submodel_repository.query_submodel_ids(
                http.Server(transport=transport, base_url=tests_common.BASE_URL),
                tests_common.example_query(),
            )
        self.assertIn("query_submodels", str(context.exception))
        self.assertEqual([], transport.requests)

    def test_query_submodels_with_another_result_type(self) -> None:
        with self.assertRaises(errors.UnexpectedResponse) as context:
            submodel_repository.query_submodels(
                _server(
                    tests_common.raw_json_response(
                        {
                            "paging_metadata": {"resultType": "Identifier"},
                            "result": [],
                        }
                    )
                ),
                tests_common.example_query(),
            )
        self.assertIn("resultType", str(context.exception.__cause__))

    def test_query_submodels_without_paging_metadata(self) -> None:
        # NOTE (mristin):
        # The OpenAPI requires the paging metadata in QueryResultSubmodel.
        with self.assertRaises(errors.UnexpectedResponse):
            submodel_repository.query_submodels(
                _server(tests_common.raw_json_response({"result": []})),
                tests_common.example_query(),
            )

    def test_query_submodel_ids_with_an_object(self) -> None:
        with self.assertRaises(errors.UnexpectedResponse) as context:
            submodel_repository.query_submodel_ids(
                _server(
                    tests_common.respond(
                        aas_types.GetSubmodelsResult(
                            paging_metadata=aas_types.PagingMetadata(),
                            result=[_example_submodel()],
                        )
                    )
                ),
                tests_common.example_query(aas_types.QuerySelect.ID),
            )
        self.assertIn("index 0", str(context.exception.__cause__))


class TestErrors(unittest.TestCase):
    def _server(self, response: http.Response) -> http.Server:
        return http.Server(
            transport=tests_common.FakeTransport([response]),
            base_url=tests_common.BASE_URL,
        )

    def test_conflict_on_post_submodel_element(self) -> None:
        with self.assertRaises(errors.Conflict):
            submodel_repository.post_submodel_element(
                self._server(tests_common.json_response(409, b"")),
                _SUBMODEL_ID,
                _example_property(),
            )

    def test_element_which_is_not_a_submodel_element(self) -> None:
        with self.assertRaises(errors.UnexpectedResponse):
            submodel_repository.get_submodel_element_by_path(
                self._server(tests_common.respond(_example_submodel())),
                _SUBMODEL_ID,
                _ID_SHORT_PATH,
            )

    def test_metadata_with_the_model_type_of_aas_core(self) -> None:
        # NOTE (mristin):
        # Part 2 sends the metadata with the model types of the normal classes,
        # so the model types of the metadata classes of aas-core3.2 are invalid
        # over HTTP.
        with self.assertRaises(errors.UnexpectedResponse):
            submodel_repository.get_submodel_by_id_metadata(
                self._server(tests_common.respond(_example_submodel_metadata())),
                _SUBMODEL_ID,
            )

    def test_value_only_of_a_submodel_which_is_not_an_object(self) -> None:
        with self.assertRaises(errors.UnexpectedResponse):
            submodel_repository.get_submodel_by_id_value_only(
                self._server(tests_common.json_response(200, b"[1, 2]")),
                _SUBMODEL_ID,
            )

    def test_value_only_with_a_not_a_number(self) -> None:
        # NOTE (mristin):
        # Python's json accepts NaN, but JSON does not.
        with self.assertRaises(errors.UnexpectedResponse):
            submodel_repository.get_submodel_element_by_path_value_only(
                self._server(tests_common.json_response(200, b"NaN")),
                _SUBMODEL_ID,
                _ID_SHORT_PATH,
            )

    def test_value_only_with_an_unsafe_integer(self) -> None:
        with self.assertRaises(errors.UnexpectedResponse):
            submodel_repository.get_submodel_element_by_path_value_only(
                self._server(tests_common.json_response(200, b"9007199254740992")),
                _SUBMODEL_ID,
                _ID_SHORT_PATH,
            )

    def test_paths_which_are_not_an_array(self) -> None:
        with self.assertRaises(errors.UnexpectedResponse):
            submodel_repository.get_submodel_by_id_path(
                self._server(tests_common.json_response(200, b'{"result": []}')),
                _SUBMODEL_ID,
            )

    def test_path_which_is_not_a_string(self) -> None:
        with self.assertRaises(errors.UnexpectedResponse):
            submodel_repository.get_submodel_element_by_path_path(
                self._server(tests_common.json_response(200, b'["motor", 1]')),
                _SUBMODEL_ID,
                "motor",
            )


class TestPagesWithPropertiesOfTheServer(unittest.TestCase):
    def test_properties_of_the_server_are_ignored(self) -> None:
        # NOTE (mristin):
        # Part 2 allows the servers to add properties of their own.
        server = http.Server(
            transport=tests_common.FakeTransport(
                [
                    tests_common.json_response(
                        200,
                        b'{"paging_metadata": {"cursor": "c1", "totalCount": 2}, '
                        b'"result": [{"modelType": "Submodel", "id": "urn:a"}], '
                        b'"self": "/submodels"}',
                    ),
                    tests_common.json_response(
                        200,
                        b'{"paging_metadata": {"totalCount": 2}, '
                        b'"result": [{"modelType": "Submodel", "id": "urn:b"}], '
                        b'"self": "/submodels"}',
                    ),
                ]
            ),
            base_url=tests_common.BASE_URL,
        )

        first = submodel_repository.get_all_submodels(server)
        self.assertEqual("c1", first.paging_metadata.cursor)
        second = submodel_repository.get_all_submodels(server, cursor="c1")
        self.assertIsNone(second.paging_metadata.cursor)

        self.assertEqual(
            ["urn:a", "urn:b"],
            [
                submodel.id
                for page in (first, second)
                for submodel in (page.result or [])
            ],
        )

    def test_metadata_page(self) -> None:
        server = _server(
            tests_common.json_response(
                200,
                b'{"paging_metadata": {"totalCount": 1}, "total": 1, '
                b'"result": [{"modelType": "Submodel", "id": "urn:a"}]}',
            )
        )
        page = submodel_repository.get_all_submodels_metadata(server)
        self.assertEqual(["urn:a"], [item.id for item in page.result or []])


class TestGetAllSubmodelElementsValueOnlyAsAnObject(unittest.TestCase):
    def test_object_keyed_by_id_shorts(self) -> None:
        # NOTE (mristin):
        # The OpenAPI gives the result as an object keyed by the ID-shorts; the
        # order of its keys is kept, also where it is not alphabetical.
        got = submodel_repository.get_all_submodel_elements_value_only(
            _server(
                tests_common.json_response(
                    200,
                    b'{"paging_metadata": {}, "result": '
                    b'{"speed": 1.5, "readings": [10, null], "active": true}}',
                )
            ),
            _SUBMODEL_ID,
        )
        self.assertEqual(
            [{"speed": 1.5}, {"readings": [10.0, None]}, {"active": True}],
            got.result,
        )


class TestPageWithoutResult(unittest.TestCase):
    def test_misnamed_result_is_refused(self) -> None:
        # NOTE (mristin):
        # Dropping the unknown key would give an empty page instead of an error.
        server = http.Server(
            transport=tests_common.FakeTransport(
                [
                    tests_common.json_response(
                        200, b'{"paging_metadata": {}, "results": []}'
                    )
                ]
            ),
            base_url=tests_common.BASE_URL,
        )
        with self.assertRaises(errors.UnexpectedResponse):
            submodel_repository.get_all_submodels(server)

    def test_misnamed_result_of_identifiers_is_refused(self) -> None:
        # NOTE (mristin):
        # The pages of identifiers are parsed by the client, not by aas-core3.2.
        server = http.Server(
            transport=tests_common.FakeTransport(
                [
                    tests_common.json_response(
                        200, b'{"paging_metadata": {}, "results": ["urn:a"]}'
                    )
                ]
            ),
            base_url=tests_common.BASE_URL,
        )
        with self.assertRaises(errors.UnexpectedResponse):
            discovery.get_all_asset_administration_shell_ids_by_asset_link(server)


class TestIdShortPathWhichIsNoSegment(unittest.TestCase):
    def test_refused_before_sending(self) -> None:
        # NOTE (mristin):
        # ".." would address the submodel itself, after the server resolves the
        # dot segment, so the deletion would delete the submodel.
        for path in ["", ".", ".."]:
            with self.subTest(path=path):
                transport = tests_common.FakeTransport([])
                server = http.Server(
                    transport=transport, base_url=tests_common.BASE_URL
                )
                with self.assertRaises(ValueError):
                    submodel_repository.delete_submodel_element_by_path(
                        server, _SUBMODEL_ID, path
                    )
                with self.assertRaises(ValueError):
                    submodel_repository.get_operation_async_status(
                        server, _SUBMODEL_ID, path, _HANDLE_ID
                    )
                with self.assertRaises(ValueError):
                    submodel_repository.get_operation_async_status(
                        server, _SUBMODEL_ID, _OPERATION_PATH, path
                    )
                self.assertEqual([], transport.requests)


if __name__ == "__main__":
    unittest.main()
