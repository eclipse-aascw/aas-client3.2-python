# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the contracts of the testing client for the Submodel Repository API."""

import datetime
import unittest
from typing import Final, List, Mapping, Optional

import aas_core3_2.types as aas_types
import icontract

import tests.common as tests_common
from aas_client3_2 import _json
from aas_client3_2 import errors
from aas_client3_2 import http
from aas_testing_client3_2 import _checks
from aas_testing_client3_2 import submodel_repository

_SUBMODEL_ID: Final[str] = "urn:example:submodel:1"


def _semantic_id(value: str) -> aas_types.Reference:
    return aas_types.Reference(
        type=aas_types.ReferenceTypes.EXTERNAL_REFERENCE,
        keys=[aas_types.Key(type=aas_types.KeyTypes.GLOBAL_REFERENCE, value=value)],
    )


def _blob(value: Optional[bytes]) -> aas_types.Blob:
    return aas_types.Blob(id_short="image", content_type="image/png", value=value)


def _submodel(
    an_id: str = _SUBMODEL_ID,
    semantic_id: Optional[aas_types.Reference] = None,
    supplemental_semantic_ids: Optional[List[aas_types.Reference]] = None,
    blob_value: Optional[bytes] = None,
) -> aas_types.Submodel:
    return aas_types.Submodel(
        id=an_id,
        semantic_id=semantic_id,
        supplemental_semantic_ids=supplemental_semantic_ids,
        submodel_elements=[
            aas_types.SubmodelElementCollection(
                id_short="images", value=[_blob(blob_value)]
            )
        ],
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
        transport=tests_common.FakeTransport(responses),
        base_url=tests_common.BASE_URL,
    )


def _page(*submodels: aas_types.Submodel) -> aas_types.GetSubmodelsResult:
    return aas_types.GetSubmodelsResult(
        paging_metadata=aas_types.PagingMetadata(), result=list(submodels)
    )


class TestGetAllSubmodels(unittest.TestCase):
    def test_semantic_id_or_supplemental_semantic_id(self) -> None:
        wanted = _semantic_id("urn:example:wanted")
        page = submodel_repository.get_all_submodels(
            _server(
                _response(
                    200,
                    _page(
                        _submodel("urn:x:1", semantic_id=wanted),
                        _submodel(
                            "urn:x:2",
                            semantic_id=_semantic_id("urn:example:other"),
                            supplemental_semantic_ids=[wanted],
                        ),
                    ),
                )
            ),
            semantic_id=wanted,
        )
        self.assertEqual(2, len(list(page.over_result_or_empty())))

    def test_semantic_id_not_matching(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_all_submodels(
                _server(
                    _response(
                        200,
                        _page(_submodel(semantic_id=_semantic_id("urn:x:other"))),
                    )
                ),
                semantic_id=_semantic_id("urn:example:wanted"),
            )
        self.assertIn("has_semantic_id", str(context.exception))

    def test_blob_values_by_default(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_all_submodels(
                _server(_response(200, _page(_submodel(blob_value=b"\x89PNG"))))
            )
        self.assertIn("blob_values_omitted", str(context.exception))

    def test_blob_values_requested(self) -> None:
        submodel_repository.get_all_submodels(
            _server(_response(200, _page(_submodel(blob_value=b"\x89PNG")))),
            extent=aas_types.Extent.WITH_BLOB_VALUE,
        )


class TestSame(unittest.TestCase):
    def test_order_of_collection_is_ignored(self) -> None:
        def collection(*id_shorts: str) -> aas_types.SubmodelElementCollection:
            return aas_types.SubmodelElementCollection(
                id_short="motor",
                value=[
                    aas_types.Property(
                        id_short=id_short, value_type=aas_types.DataTypeDefXSD.INT
                    )
                    for id_short in id_shorts
                ],
            )

        self.assertTrue(_checks.same(collection("a", "b"), collection("b", "a")))
        self.assertFalse(_checks.same(collection("a", "b"), collection("a", "c")))

    def test_order_of_list_matters(self) -> None:
        def a_list(*values: str) -> aas_types.SubmodelElementList:
            return aas_types.SubmodelElementList(
                id_short="readings",
                type_value_list_element=aas_types.AASSubmodelElements.PROPERTY,
                value=[
                    aas_types.Property(
                        value_type=aas_types.DataTypeDefXSD.INT, value=value
                    )
                    for value in values
                ],
            )

        self.assertTrue(_checks.same(a_list("1", "2"), a_list("1", "2")))
        self.assertFalse(_checks.same(a_list("1", "2"), a_list("2", "1")))

    def test_defaults_are_the_same_as_unset(self) -> None:
        def submodel(
            kind: Optional[aas_types.ModellingKind],
            order_relevant: Optional[bool],
            qualifier_kind: Optional[aas_types.QualifierKind],
            extension_value_type: Optional[aas_types.DataTypeDefXSD],
        ) -> aas_types.Submodel:
            return aas_types.Submodel(
                id="urn:example:sm:1",
                kind=kind,
                extensions=[
                    aas_types.Extension(name="note", value_type=extension_value_type)
                ],
                qualifiers=[
                    aas_types.Qualifier(
                        type="q",
                        kind=qualifier_kind,
                        value_type=aas_types.DataTypeDefXSD.INT,
                    )
                ],
                submodel_elements=[
                    aas_types.SubmodelElementList(
                        id_short="readings",
                        order_relevant=order_relevant,
                        type_value_list_element=aas_types.AASSubmodelElements.PROPERTY,
                        value_type_list_element=aas_types.DataTypeDefXSD.INT,
                    )
                ],
            )

        unset = submodel(None, None, None, None)
        defaults = submodel(
            aas_types.ModellingKind.INSTANCE,
            True,
            aas_types.QualifierKind.CONCEPT_QUALIFIER,
            aas_types.DataTypeDefXSD.STRING,
        )
        self.assertTrue(_checks.same(unset, defaults))
        self.assertTrue(_checks.same(defaults, unset))

        # NOTE (mristin):
        # A value other than the default is a difference.
        self.assertFalse(
            _checks.same(
                unset, submodel(aas_types.ModellingKind.TEMPLATE, None, None, None)
            )
        )
        self.assertFalse(_checks.same(unset, submodel(None, False, None, None)))

        # NOTE (mristin):
        # The comparison does not change the instances.
        self.assertIsNone(unset.kind)
        (readings,) = unset.over_submodel_elements_or_empty()
        assert isinstance(readings, aas_types.SubmodelElementList)
        self.assertIsNone(readings.order_relevant)


class TestLevelCore(unittest.TestCase):
    @staticmethod
    def _motor(with_grandchildren: bool) -> aas_types.SubmodelElementCollection:
        return aas_types.SubmodelElementCollection(
            id_short="motor",
            value=[
                aas_types.SubmodelElementCollection(
                    id_short="gearbox",
                    value=(
                        [
                            aas_types.Property(
                                id_short="ratio",
                                value_type=aas_types.DataTypeDefXSD.INT,
                            )
                        ]
                        if with_grandchildren
                        else None
                    ),
                )
            ],
        )

    def test_direct_children_without_their_children(self) -> None:
        submodel_repository.get_submodel_element_by_path(
            _server(_response(200, self._motor(with_grandchildren=False))),
            _SUBMODEL_ID,
            "motor",
            level=aas_types.Level.CORE,
        )

    def test_grandchildren(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_submodel_element_by_path(
                _server(_response(200, self._motor(with_grandchildren=True))),
                _SUBMODEL_ID,
                "motor",
                level=aas_types.Level.CORE,
            )
        self.assertIn("respects_level", str(context.exception))

    def test_grandchildren_with_level_deep(self) -> None:
        submodel_repository.get_submodel_element_by_path(
            _server(_response(200, self._motor(with_grandchildren=True))),
            _SUBMODEL_ID,
            "motor",
            level=aas_types.Level.DEEP,
        )

    def test_submodel(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            submodel_repository.get_submodel_by_id(
                _server(_response(200, _submodel())),
                _SUBMODEL_ID,
                level=aas_types.Level.CORE,
            )


class TestGetSubmodelElementByPath(unittest.TestCase):
    def test_conformant(self) -> None:
        got = submodel_repository.get_submodel_element_by_path(
            _server(_response(200, _blob(None))), _SUBMODEL_ID, "images.image"
        )
        self.assertEqual("image", got.id_short)

    def test_other_element(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            submodel_repository.get_submodel_element_by_path(
                _server(_response(200, _blob(None))), _SUBMODEL_ID, "images.other"
            )

    def test_element_of_a_list(self) -> None:
        # NOTE (mristin):
        # The elements of a list have no ID-short, so there is nothing to compare.
        element = aas_types.Property(value_type=aas_types.DataTypeDefXSD.INT, value="1")
        submodel_repository.get_submodel_element_by_path(
            _server(_response(200, element)), _SUBMODEL_ID, "numbers[0]"
        )


class TestPostSubmodelElement(unittest.TestCase):
    def test_element_without_id_short(self) -> None:
        server = _server()
        element = aas_types.Property(value_type=aas_types.DataTypeDefXSD.INT, value="1")
        with self.assertRaises(icontract.ViolationError):
            submodel_repository.post_submodel_element(server, _SUBMODEL_ID, element)

        assert isinstance(server.transport, tests_common.FakeTransport)
        self.assertEqual([], server.transport.requests)


class TestPutSubmodelElementByPath(unittest.TestCase):
    def test_id_short_must_match_the_path(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            submodel_repository.put_submodel_element_by_path(
                _server(), _SUBMODEL_ID, "images.other", _blob(None)
            )


class TestPatchSubmodelById(unittest.TestCase):
    def test_identifier_must_match(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            submodel_repository.patch_submodel_by_id(
                _server(), "urn:example:other", _submodel()
            )

    def test_conformant(self) -> None:
        submodel_repository.patch_submodel_by_id(
            _server(_response(204, headers={})), _SUBMODEL_ID, _submodel()
        )


class TestGetSubmodelByIdMetadata(unittest.TestCase):
    def test_conformant(self) -> None:
        got = submodel_repository.get_submodel_by_id_metadata(
            _server(
                tests_common.respond_metadata(
                    aas_types.SubmodelMetadata(id=_SUBMODEL_ID)
                )
            ),
            _SUBMODEL_ID,
        )
        self.assertEqual(_SUBMODEL_ID, got.id)

    def test_other_submodel(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            submodel_repository.get_submodel_by_id_metadata(
                _server(
                    tests_common.respond_metadata(
                        aas_types.SubmodelMetadata(id="urn:example:other")
                    )
                ),
                _SUBMODEL_ID,
            )


class TestGetAllSubmodelsMetadata(unittest.TestCase):
    def test_id_short_not_matching(self) -> None:
        page = aas_types.GetSubmodelsMetadataResult(
            paging_metadata=aas_types.PagingMetadata(),
            result=[aas_types.SubmodelMetadata(id=_SUBMODEL_ID, id_short="other")],
        )
        response = tests_common.respond_metadata_page(page)
        with self.assertRaises(icontract.ViolationError):
            submodel_repository.get_all_submodels_metadata(
                _server(response), id_short="wanted"
            )


class TestSubmodelElementByPathMetadata(unittest.TestCase):
    def test_other_element(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            submodel_repository.get_submodel_element_by_path_metadata(
                _server(
                    tests_common.respond_metadata(
                        aas_types.BlobMetadata(id_short="image")
                    )
                ),
                _SUBMODEL_ID,
                "images.other",
            )

    def test_patch_id_short_must_match_the_path(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            submodel_repository.patch_submodel_element_by_path_metadata(
                _server(),
                _SUBMODEL_ID,
                "images.other",
                aas_types.BlobMetadata(id_short="image"),
            )


def _json_response(body: bytes) -> http.Response:
    return http.Response(
        status_code=200, headers={"Content-Type": "application/json"}, body=body
    )


class TestValueOnly(unittest.TestCase):
    def test_element_listing_conformant(self) -> None:
        page = submodel_repository.get_all_submodel_elements_value_only(
            _server(
                _json_response(
                    b'{"paging_metadata": {}, "result": [{"aa": 1}, {"bb": [1, null]}]}'
                )
            ),
            _SUBMODEL_ID,
        )
        self.assertEqual(2, len(list(page.over_result_or_empty())))

    def test_element_listing_with_several_elements_in_an_item(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_all_submodel_elements_value_only(
                _server(
                    _json_response(
                        b'{"paging_metadata": {}, "result": [{"aa": 1, "bb": 2}]}'
                    )
                ),
                _SUBMODEL_ID,
            )
        self.assertIn("are_single_entry_objects", str(context.exception))

    def test_listing_over_the_limit(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            submodel_repository.get_all_submodels_value_only(
                _server(_json_response(b'{"paging_metadata": {}, "result": [{}, {}]}')),
                limit=1,
            )

    def test_submodel_without_content_type(self) -> None:
        with self.assertRaises(errors.UnexpectedResponse):
            submodel_repository.get_submodel_by_id_value_only(
                _server(http.Response(status_code=200, headers={}, body=b"{}")),
                _SUBMODEL_ID,
            )

    def test_patch_of_an_operation(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.patch_submodel_element_by_path_value_only(
                _server(),
                _SUBMODEL_ID,
                "operation",
                aas_types.Operation(id_short="operation"),
            )
        self.assertIn("value_only_serializable", str(context.exception))

    def test_patch_conformant(self) -> None:
        submodel_repository.patch_submodel_by_id_value_only(
            _server(_response(204, headers={})), _SUBMODEL_ID, _submodel()
        )


def _reference(*values: str) -> aas_types.Reference:
    keys = [aas_types.Key(type=aas_types.KeyTypes.SUBMODEL, value=_SUBMODEL_ID)]
    keys.extend(
        aas_types.Key(type=aas_types.KeyTypes.SUBMODEL_ELEMENT_COLLECTION, value=value)
        for value in values
    )
    return aas_types.Reference(type=aas_types.ReferenceTypes.MODEL_REFERENCE, keys=keys)


class TestReferenceAndPath(unittest.TestCase):
    def test_element_reference_conformant(self) -> None:
        got = submodel_repository.get_submodel_element_by_path_reference(
            _server(_response(200, _reference("motor", "gearbox"))),
            _SUBMODEL_ID,
            "motor.gearbox",
        )
        self.assertEqual(3, len(got.keys))

    def test_element_reference_to_another_element(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_submodel_element_by_path_reference(
                _server(_response(200, _reference("motor"))),
                _SUBMODEL_ID,
                "motor.gearbox",
            )
        self.assertIn("is_model_reference_to_element", str(context.exception))

    def test_element_listing_reference_to_a_nested_element(self) -> None:
        page = aas_types.GetReferencesResult(
            paging_metadata=aas_types.PagingMetadata(),
            result=[_reference("motor", "gearbox")],
        )
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_all_submodel_elements_reference(
                _server(_response(200, page)), _SUBMODEL_ID
            )
        self.assertIn("top-level element", str(context.exception))

    def test_submodel_paths_conformant(self) -> None:
        got = submodel_repository.get_submodel_by_id_path(
            _server(_json_response(b'["motor", "motor.list[0]"]')), _SUBMODEL_ID
        )
        self.assertEqual(["motor", "motor.list[0]"], got)

    def test_submodel_path_which_is_invalid(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_submodel_by_id_path(
                _server(_json_response(b'["motor..speed"]')), _SUBMODEL_ID
            )
        self.assertIn("are_path_items", str(context.exception))

    def test_submodel_paths_too_deep_for_core(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_submodel_by_id_path(
                _server(_json_response(b'["motor", "motor.speed"]')),
                _SUBMODEL_ID,
                level=aas_types.Level.CORE,
            )
        self.assertIn("respects_level_of_paths", str(context.exception))

    def test_listing_paths_too_deep_for_core(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            submodel_repository.get_all_submodels_path(
                _server(
                    _json_response(
                        b'{"paging_metadata": {}, "result": ["motor.speed"]}'
                    )
                ),
                level=aas_types.Level.CORE,
            )

    def test_listing_paths_over_the_limit(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            submodel_repository.get_all_submodel_elements_path(
                _server(
                    _json_response(
                        b'{"paging_metadata": {}, "result": ["motor", "speed"]}'
                    )
                ),
                _SUBMODEL_ID,
                limit=1,
            )

    def test_element_paths_conformant_for_core(self) -> None:
        got = submodel_repository.get_submodel_element_by_path_path(
            _server(_json_response(b'["motor", "motor.speed", "motor.list"]')),
            _SUBMODEL_ID,
            "motor",
            level=aas_types.Level.CORE,
        )
        self.assertEqual(3, len(got))

    def test_element_paths_without_the_element(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_submodel_element_by_path_path(
                _server(_json_response(b'["motor.speed"]')), _SUBMODEL_ID, "motor"
            )
        self.assertIn("path of the element itself", str(context.exception))

    def test_element_paths_outside_of_the_element(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_submodel_element_by_path_path(
                _server(_json_response(b'["motor", "motorbike"]')),
                _SUBMODEL_ID,
                "motor",
            )
        self.assertIn("descendants", str(context.exception))

    def test_element_paths_too_deep_for_core(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_submodel_element_by_path_path(
                _server(_json_response(b'["motor", "motor.list", "motor.list[0]"]')),
                _SUBMODEL_ID,
                "motor",
                level=aas_types.Level.CORE,
            )
        self.assertIn("respects_level_of_paths", str(context.exception))


class TestFiles(unittest.TestCase):
    def test_download_conformant(self) -> None:
        with submodel_repository.get_file_by_path(
            _server(
                http.Response(
                    status_code=200,
                    headers={"Content-Type": "application/pdf"},
                    body=b"%PDF",
                )
            ),
            _SUBMODEL_ID,
            "manual",
        ) as download:
            self.assertEqual([b"%PDF"], list(download.iter_chunks()))

    def test_download_without_content_type(self) -> None:
        server = _server(http.Response(status_code=200, headers={}, body=b"%PDF"))
        with (
            self.assertRaises(icontract.ViolationError) as context,
            submodel_repository.get_file_by_path(server, _SUBMODEL_ID, "manual"),
        ):
            pass
        self.assertIn("content type of the file", str(context.exception))

    def test_upload_and_delete_conformant(self) -> None:
        submodel_repository.put_file_by_path(
            _server(_response(204, headers={})), _SUBMODEL_ID, "manual", b"%PDF"
        )
        submodel_repository.delete_file_by_path(
            _server(_response(200, headers={})), _SUBMODEL_ID, "manual"
        )


class TestInvocation(unittest.TestCase):
    _RUNNING = aas_types.BaseOperationResult(
        execution_state=aas_types.ExecutionState.RUNNING, success=True
    )

    _COMPLETED = aas_types.OperationResult(
        execution_state=aas_types.ExecutionState.COMPLETED, success=True
    )

    def test_status_conformant(self) -> None:
        status = submodel_repository.get_operation_async_status(
            _server(_response(200, self._RUNNING)), _SUBMODEL_ID, "op", "h"
        )
        self.assertEqual(aas_types.ExecutionState.RUNNING, status.execution_state)

    def test_status_follows_the_redirect(self) -> None:
        status = submodel_repository.get_operation_async_status(
            _server(
                _response(302, headers={"Location": "../operation-results/h"}),
                _response(200, self._COMPLETED),
            ),
            _SUBMODEL_ID,
            "op",
            "h",
        )
        self.assertEqual(aas_types.ExecutionState.COMPLETED, status.execution_state)

    def test_result_which_is_still_running(self) -> None:
        running = aas_types.OperationResult(
            execution_state=aas_types.ExecutionState.RUNNING
        )
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_operation_async_result(
                _server(_response(200, running)), _SUBMODEL_ID, "op", "h"
            )
        self.assertIn("is_finished", str(context.exception))

    def test_accepted_conformant(self) -> None:
        handle = submodel_repository.invoke_operation_async(
            _server(_response(202, headers={"Location": "/x/op/operation-status/h-1"})),
            _SUBMODEL_ID,
            "op",
            aas_types.OperationRequestAsync(client_timeout_duration="PT1S"),
        )
        self.assertEqual("h-1", handle.handle_id)

    def test_request_with_an_invalid_timeout(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            submodel_repository.invoke_operation_async(
                _server(),
                _SUBMODEL_ID,
                "op",
                aas_types.OperationRequestAsync(client_timeout_duration="1 second"),
            )


class TestSigned(unittest.TestCase):
    def _jws(self, identifier: str = _SUBMODEL_ID) -> str:
        return tests_common.fake_jws({"id": identifier, "modelType": "Submodel"})

    def _respond(self, body: bytes, content_type: str = "text/plain") -> http.Response:
        return http.Response(
            status_code=200, headers={"Content-Type": content_type}, body=body
        )

    def test_conformant(self) -> None:
        jws = self._jws()
        self.assertEqual(
            jws,
            submodel_repository.get_submodel_by_id_signed(
                _server(self._respond(jws.encode())), _SUBMODEL_ID
            ),
        )

    def test_another_content_type(self) -> None:
        with self.assertRaises(errors.UnexpectedResponse) as context:
            submodel_repository.get_submodel_by_id_signed(
                _server(self._respond(self._jws().encode(), "application/jwt")),
                _SUBMODEL_ID,
            )
        self.assertIn("text/plain", str(context.exception))

    def test_payload_of_another_submodel(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_submodel_by_id_signed(
                _server(self._respond(self._jws("urn:another").encode())),
                _SUBMODEL_ID,
            )
        self.assertIn("jws_payload_is", str(context.exception))

    def test_header_without_the_certificate(self) -> None:
        jws = tests_common.fake_jws(
            {"id": _SUBMODEL_ID, "modelType": "Submodel"}, header={"alg": "RS256"}
        )
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_submodel_by_id_signed(
                _server(self._respond(jws.encode())), _SUBMODEL_ID
            )
        self.assertIn("jws_has_header_parameters", str(context.exception))


class TestHistory(unittest.TestCase):
    def test_version_of_another_submodel(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            submodel_repository.get_submodel_version_by_id_and_date(
                _server(_response(200, aas_types.Submodel(id="urn:another"))),
                _SUBMODEL_ID,
            )

    def test_date_without_a_time_zone(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_submodel_version_by_id_and_date(
                _server(),
                _SUBMODEL_ID,
                date=datetime.datetime(2026, 11, 2),  # noqa: DTZ001
            )
        self.assertIn("time zone", str(context.exception))


class TestRecentChanges(unittest.TestCase):
    @staticmethod
    def _page(
        updated_at: str = "2026-06-01T00:00:00Z",
        semantic_id: Optional[aas_types.Reference] = None,
    ) -> aas_types.GetAllSubmodelsRecentChangesResult:
        return aas_types.GetAllSubmodelsRecentChangesResult(
            paging_metadata=aas_types.PagingMetadata(),
            result=[
                aas_types.SubmodelRecentChange(
                    created_at="2026-01-01T00:00:00Z",
                    updated_at=updated_at,
                    id=_SUBMODEL_ID,
                    semantic_id=semantic_id,
                )
            ],
        )

    def test_created_or_updated(self) -> None:
        # NOTE (mristin):
        # The change was not created after createdFrom, but updated after
        # updatedFrom, which suffices.
        page = submodel_repository.get_all_submodels_recent_changes(
            _server(_response(200, self._page())),
            created_from=datetime.datetime(2026, 3, 1, tzinfo=datetime.timezone.utc),
            updated_from=datetime.datetime(2026, 3, 1, tzinfo=datetime.timezone.utc),
        )
        self.assertEqual(1, len(list(page.over_result_or_empty())))

    def test_change_before_the_dates(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_all_submodels_recent_changes(
                _server(_response(200, self._page(updated_at="2026-02-01T00:00:00Z"))),
                created_from=datetime.datetime(
                    2026, 3, 1, tzinfo=datetime.timezone.utc
                ),
                updated_from=datetime.datetime(
                    2026, 3, 1, tzinfo=datetime.timezone.utc
                ),
            )
        self.assertIn("createdFrom or updatedFrom", str(context.exception))

    def test_change_with_another_semantic_id(self) -> None:
        def reference(value: str) -> aas_types.Reference:
            return aas_types.Reference(
                type=aas_types.ReferenceTypes.EXTERNAL_REFERENCE,
                keys=[
                    aas_types.Key(type=aas_types.KeyTypes.GLOBAL_REFERENCE, value=value)
                ],
            )

        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_all_submodels_recent_changes(
                _server(
                    _response(200, self._page(semantic_id=reference("urn:another")))
                ),
                semantic_id=reference("urn:requested"),
            )
        self.assertIn("change_has_semantic_id", str(context.exception))


class TestQuery(unittest.TestCase):
    def test_submodels(self) -> None:
        page = submodel_repository.query_submodels(
            _server(_response(200, _page(_submodel()))), tests_common.example_query()
        )
        self.assertEqual(1, len(list(page.over_result_or_empty())))

    def test_submodel_with_empty_elements(self) -> None:
        # NOTE (mristin):
        # Part 1 requires at least one submodel element, if the list is given.
        body = b'{"paging_metadata": {}, "result": [{"modelType": "Submodel", '
        body += b'"id": "urn:example:submodel:1", "submodelElements": []}]}'
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.query_submodels(
                _server(_json_response(body)), tests_common.example_query()
            )
        self.assertIn("verifies", str(context.exception))

    def test_more_submodels_than_the_limit(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.query_submodels(
                _server(_response(200, _page(_submodel("urn:a"), _submodel("urn:b")))),
                tests_common.example_query(),
                limit=1,
            )
        self.assertIn("at_most", str(context.exception))

    def test_ids(self) -> None:
        page = submodel_repository.query_submodel_ids(
            _server(
                _json_response(b'{"paging_metadata": {}, "result": ["urn:a", "urn:b"]}')
            ),
            tests_common.example_query(aas_types.QuerySelect.ID),
            limit=2,
        )
        self.assertEqual(["urn:a", "urn:b"], list(page.over_result_or_empty()))

    def test_empty_id(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.query_submodel_ids(
                _server(_json_response(b'{"paging_metadata": {}, "result": [""]}')),
                tests_common.example_query(aas_types.QuerySelect.ID),
            )
        self.assertIn("are_identifiers", str(context.exception))

    def test_more_ids_than_the_limit(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.query_submodel_ids(
                _server(
                    _json_response(
                        b'{"paging_metadata": {}, "result": ["urn:a", "urn:b"]}'
                    )
                ),
                tests_common.example_query(aas_types.QuerySelect.ID),
                limit=1,
            )
        self.assertIn("at_most", str(context.exception))

    def test_select_mismatch(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            submodel_repository.query_submodels(
                _server(), tests_common.example_query(aas_types.QuerySelect.ID)
            )
        with self.assertRaises(icontract.ViolationError):
            submodel_repository.query_submodel_ids(
                _server(), tests_common.example_query()
            )


if __name__ == "__main__":
    unittest.main()
