# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the snapshot contracts of the sequential testing client."""

import copy
import unittest
from typing import Final, List, Optional, Sequence

import aas_core3_2.types as aas_types
import icontract

import tests.common as tests_common
from aas_client3_2 import aasx_file_server as client_aasx_file_server
from aas_client3_2 import errors
from aas_client3_2 import http
from aas_testing_client3_2 import _checks
from aas_testing_client3_2 import _snapshots
from aas_testing_client3_2.sequential import aasx_file_server
from aas_testing_client3_2.sequential import async_bulk
from aas_testing_client3_2.sequential import submodel_registry
from aas_testing_client3_2.sequential import submodel_repository

_SUBMODEL_ID: Final[str] = "urn:example:submodel:1"


def _property(id_short: Optional[str], value: str = "1") -> aas_types.Property:
    return aas_types.Property(
        id_short=id_short, value_type=aas_types.DataTypeDefXSD.INT, value=value
    )


def _submodel(*elements: aas_types.SubmodelElement) -> aas_types.Submodel:
    return aas_types.Submodel(
        id=_SUBMODEL_ID,
        submodel_elements=list(elements) if len(elements) > 0 else None,
    )


def _motor() -> aas_types.Submodel:
    return _submodel(
        _property("speed"),
        aas_types.SubmodelElementCollection(
            id_short="limits", value=[_property("max", "10")]
        ),
        aas_types.SubmodelElementList(
            id_short="readings",
            type_value_list_element=aas_types.AASSubmodelElements.PROPERTY,
            value_type_list_element=aas_types.DataTypeDefXSD.INT,
            value=[_property(None, "1"), _property(None, "2")],
        ),
    )


def _not_found() -> http.Response:
    return tests_common.json_response(404, b'{"messages": []}')


def _bad_request() -> http.Response:
    return tests_common.json_response(400, b'{"messages": []}')


def _created(instance: aas_types.Class) -> http.Response:
    response = tests_common.respond(instance, status_code=201)
    return http.Response(
        status_code=201,
        headers={**response.headers, "Location": "http://example.com/created"},
        body=response.body,
    )


class _Case(unittest.TestCase):
    transport: tests_common.FakeTransport

    def server(self, *responses: http.Response) -> http.Server:
        self.transport = tests_common.FakeTransport(responses)
        return http.Server(transport=self.transport, base_url=tests_common.BASE_URL)

    def assert_all_responses_used(self) -> None:
        self.assertEqual([], self.transport.responses)

    def assert_methods(self, expected: Sequence[str]) -> None:
        self.assertEqual(
            list(expected), [request.method for request in self.transport.requests]
        )


class TestDeleteSubmodelById(_Case):
    def test_gone(self) -> None:
        server = self.server(
            # The check of the rejection, the deletion, and the read afterwards
            tests_common.respond(_motor()),
            tests_common.no_content(),
            _not_found(),
        )
        submodel_repository.delete_submodel_by_id(server, _SUBMODEL_ID)
        self.assert_methods(["GET", "DELETE", "GET"])
        self.assert_all_responses_used()

    def test_still_there(self) -> None:
        server = self.server(
            tests_common.respond(_motor()),
            tests_common.no_content(),
            tests_common.respond(_motor()),
        )
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.delete_submodel_by_id(server, _SUBMODEL_ID)
        self.assertIn("The deleted submodel is gone", str(context.exception))


class TestPutSubmodelById(_Case):
    def test_created(self) -> None:
        server = self.server(
            # The check of the rejection, the snapshot, the put, the read afterwards
            _not_found(),
            _not_found(),
            _created(_motor()),
            tests_common.respond(_motor()),
        )
        submodel_repository.put_submodel_by_id(server, _SUBMODEL_ID, _motor())
        self.assert_methods(["GET", "GET", "PUT", "GET"])
        self.assert_all_responses_used()

    def test_replaced(self) -> None:
        server = self.server(
            tests_common.respond(_submodel()),
            tests_common.respond(_submodel()),
            tests_common.no_content(),
            tests_common.respond(_motor()),
        )
        submodel_repository.put_submodel_by_id(server, _SUBMODEL_ID, _motor())

    def test_204_although_created(self) -> None:
        server = self.server(
            _not_found(),
            _not_found(),
            tests_common.no_content(),
            tests_common.respond(_motor()),
        )
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.put_submodel_by_id(server, _SUBMODEL_ID, _motor())
        self.assertIn("201 if it created", str(context.exception))

    def test_not_stored_as_sent(self) -> None:
        server = self.server(
            tests_common.respond(_submodel()),
            tests_common.respond(_submodel()),
            tests_common.no_content(),
            tests_common.respond(_submodel()),
        )
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.put_submodel_by_id(server, _SUBMODEL_ID, _motor())
        self.assertIn("stores the submodel as sent", str(context.exception))

    def test_rejected_without_effect(self) -> None:
        server = self.server(
            tests_common.respond(_submodel()),
            tests_common.respond(_submodel()),
            _bad_request(),
            tests_common.respond(_submodel()),
        )
        with self.assertRaises(errors.BadRequest):
            submodel_repository.put_submodel_by_id(server, _SUBMODEL_ID, _motor())
        self.assert_all_responses_used()

    def test_rejected_with_effect(self) -> None:
        server = self.server(
            tests_common.respond(_submodel()),
            tests_common.respond(_submodel()),
            _bad_request(),
            tests_common.respond(_motor()),
        )
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.put_submodel_by_id(server, _SUBMODEL_ID, _motor())
        self.assertIn("rejected the request", str(context.exception))
        self.assertIsInstance(context.exception.__cause__, errors.BadRequest)


class TestPatchSubmodelById(_Case):
    def test_created_by_patch(self) -> None:
        server = self.server(
            _not_found(),
            _not_found(),
            tests_common.no_content(),
            tests_common.respond(_motor()),
        )
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.patch_submodel_by_id(server, _SUBMODEL_ID, _motor())
        self.assertIn("does not create", str(context.exception))


class TestElements(_Case):
    def respond_around(
        self, before: aas_types.Submodel, after: aas_types.Submodel
    ) -> List[http.Response]:
        """Prepare the reads around an operation which gives no content."""
        return [
            tests_common.respond(before),
            tests_common.respond(before),
            tests_common.no_content(),
            tests_common.respond(after),
        ]

    def test_delete_element(self) -> None:
        after = _snapshots.without(_motor(), "limits.max")
        assert after is not None
        submodel_repository.delete_submodel_element_by_path(
            self.server(*self.respond_around(_motor(), after)),
            _SUBMODEL_ID,
            "limits.max",
        )
        self.assert_all_responses_used()

    def test_delete_element_also_changes_a_sibling(self) -> None:
        after = _snapshots.without(_motor(), "limits.max")
        assert after is not None
        speed = _snapshots.find(after, "speed")
        assert isinstance(speed, aas_types.Property)
        speed.value = "2"

        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.delete_submodel_element_by_path(
                self.server(*self.respond_around(_motor(), after)),
                _SUBMODEL_ID,
                "limits.max",
            )
        self.assertIn("removes the element", str(context.exception))

    def test_post_element(self) -> None:
        element = _property("torque")
        after = _snapshots.with_element(_motor(), "torque", element)
        assert after is not None
        submodel_repository.post_submodel_element(
            self.server(
                tests_common.respond(_motor()),
                tests_common.respond(_motor()),
                _created(element),
                tests_common.respond(after),
            ),
            _SUBMODEL_ID,
            element,
        )
        self.assert_all_responses_used()

    def test_post_element_not_stored(self) -> None:
        element = _property("torque")
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.post_submodel_element(
                self.server(
                    tests_common.respond(_motor()),
                    tests_common.respond(_motor()),
                    _created(element),
                    tests_common.respond(_motor()),
                ),
                _SUBMODEL_ID,
                element,
            )
        self.assertIn("adds the element", str(context.exception))

    def test_put_element_created_with_204(self) -> None:
        element = _property("torque")
        after = _snapshots.with_element(_motor(), "torque", element)
        assert after is not None
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.put_submodel_element_by_path(
                self.server(*self.respond_around(_motor(), after)),
                _SUBMODEL_ID,
                "torque",
                element,
            )
        self.assertIn("201 if it created", str(context.exception))

    def test_put_element_replaced(self) -> None:
        element = _property("speed", "7")
        after = _snapshots.with_element(_motor(), "speed", element)
        assert after is not None
        submodel_repository.put_submodel_element_by_path(
            self.server(*self.respond_around(_motor(), after)),
            _SUBMODEL_ID,
            "speed",
            element,
        )

    def test_patch_metadata_changes_the_value(self) -> None:
        after = _snapshots.with_element(_motor(), "speed", _property("speed", "9"))
        assert after is not None
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.patch_submodel_element_by_path_metadata(
                self.server(*self.respond_around(_motor(), after)),
                _SUBMODEL_ID,
                "speed",
                aas_types.PropertyMetadata(
                    id_short="speed",
                    value_type=aas_types.DataTypeDefXSD.INT,
                    category="PARAMETER",
                ),
            )
        self.assertIn("metadata leaves the value", str(context.exception))

    def test_patch_value_changes_the_value(self) -> None:
        after = _snapshots.with_element(_motor(), "speed", _property("speed", "9"))
        assert after is not None
        submodel_repository.patch_submodel_element_by_path_value_only(
            self.server(*self.respond_around(_motor(), after)),
            _SUBMODEL_ID,
            "speed",
            _property("speed", "9"),
        )

    def test_patch_value_changes_the_category(self) -> None:
        changed = _property("speed", "9")
        changed.category = "PARAMETER"
        after = _snapshots.with_element(_motor(), "speed", changed)
        assert after is not None
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.patch_submodel_element_by_path_value_only(
                self.server(*self.respond_around(_motor(), after)),
                _SUBMODEL_ID,
                "speed",
                _property("speed", "9"),
            )
        self.assertIn("nothing but the values", str(context.exception))

    def test_element_of_a_missing_submodel(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            submodel_repository.delete_submodel_element_by_path(
                self.server(
                    _not_found(),
                    _not_found(),
                    tests_common.no_content(),
                    _not_found(),
                ),
                _SUBMODEL_ID,
                "speed",
            )


class TestSnapshotHelpers(unittest.TestCase):
    def test_added_to_a_list_at_any_position(self) -> None:
        item = _property(None, "3")
        after = _motor()
        readings = _snapshots.find(after, "readings")
        assert isinstance(readings, aas_types.SubmodelElementList)
        assert readings.value is not None
        readings.value.insert(1, copy.deepcopy(item))

        self.assertTrue(_snapshots.added(_motor(), after, "readings", item))

    def test_added_to_a_list_reordering_the_others(self) -> None:
        item = _property(None, "3")
        after = _motor()
        readings = _snapshots.find(after, "readings")
        assert isinstance(readings, aas_types.SubmodelElementList)
        assert readings.value is not None
        readings.value.reverse()
        readings.value.append(copy.deepcopy(item))

        self.assertFalse(_snapshots.added(_motor(), after, "readings", item))

    def test_find_by_index(self) -> None:
        found = _snapshots.find(_motor(), "readings[1]")
        assert isinstance(found, aas_types.Property)
        self.assertEqual("2", found.value)

    def test_without_the_last_child_unsets_the_list(self) -> None:
        after = _snapshots.without(_motor(), "limits.max")
        limits = _snapshots.find(after, "limits")
        assert isinstance(limits, aas_types.SubmodelElementCollection)
        self.assertIsNone(limits.value)

    def test_metadata_of_the_submodel_patched(self) -> None:
        after = _motor()
        after.category = "CONSTANT"
        self.assertTrue(_snapshots.metadata_patched(_motor(), after, None))

        changed = _snapshots.with_element(after, "speed", _property("speed", "5"))
        assert changed is not None
        self.assertFalse(_snapshots.metadata_patched(_motor(), changed, None))

    def test_values_of_the_submodel_patched(self) -> None:
        after = _snapshots.with_element(_motor(), "readings[0]", _property(None, "8"))
        assert after is not None
        self.assertTrue(_snapshots.values_patched(_motor(), after, None))

        after.category = "CONSTANT"
        self.assertFalse(_snapshots.values_patched(_motor(), after, None))


def _reference(submodel_identifier: str) -> aas_types.Reference:
    return aas_types.Reference(
        type=aas_types.ReferenceTypes.MODEL_REFERENCE,
        keys=[
            aas_types.Key(type=aas_types.KeyTypes.SUBMODEL, value=submodel_identifier)
        ],
    )


def _shell(*submodel_identifiers: str) -> aas_types.AssetAdministrationShell:
    return aas_types.AssetAdministrationShell(
        id="urn:example:aas:1",
        asset_information=aas_types.AssetInformation(
            asset_kind=aas_types.AssetKind.INSTANCE, global_asset_id="urn:x"
        ),
        submodels=(
            [_reference(an_id) for an_id in submodel_identifiers]
            if len(submodel_identifiers) > 0
            else None
        ),
    )


class TestShellHelpers(unittest.TestCase):
    def test_reference_added_in_any_order(self) -> None:
        self.assertTrue(
            _snapshots.reference_added(
                _shell("urn:a"), _shell("urn:b", "urn:a"), _reference("urn:b")
            )
        )

    def test_reference_added_but_another_lost(self) -> None:
        self.assertFalse(
            _snapshots.reference_added(
                _shell("urn:a"), _shell("urn:b"), _reference("urn:b")
            )
        )

    def test_reference_removed(self) -> None:
        self.assertTrue(
            _snapshots.reference_removed(
                _shell("urn:a", "urn:b"), _shell("urn:a"), "urn:b"
            )
        )
        self.assertFalse(
            _snapshots.reference_removed(_shell("urn:a"), _shell("urn:a"), "urn:b")
        )

    def test_same_except_detects_other_changes(self) -> None:
        after = _shell("urn:a")
        after.id_short = "changed"
        self.assertFalse(
            _snapshots.same_except(_shell("urn:a"), after, ["asset_information"])
        )
        self.assertTrue(_snapshots.same_except(_shell("urn:a"), after, ["id_short"]))

    def test_same_state_of_lists_by_value(self) -> None:
        def links() -> List[aas_types.SpecificAssetID]:
            return [
                aas_types.SpecificAssetID(name="batch", value="1"),
                aas_types.SpecificAssetID(name="serial", value="2"),
            ]

        self.assertTrue(
            _snapshots.same_state(
                _snapshots.State(value=links()),
                _snapshots.State(value=list(reversed(links()))),
            )
        )
        self.assertFalse(
            _snapshots.same_state(
                _snapshots.State(value=links()), _snapshots.State(value=links()[:1])
            )
        )


class TestArguments(unittest.TestCase):
    def test_unchanged(self) -> None:
        old = _checks.frozen(_motor())
        self.assertTrue(_checks.unchanged(old, _motor()))

        changed = _motor()
        changed.category = "CONSTANT"
        self.assertFalse(_checks.unchanged(old, changed))


_DESCRIPTOR_ID: Final[str] = "urn:example:submodel:1"

_HANDLE_ID: Final[str] = "some/handle"


def _descriptor(id_short: str = "motor") -> aas_types.SubmodelDescriptor:
    return aas_types.SubmodelDescriptor(
        id=_DESCRIPTOR_ID,
        id_short=id_short,
        endpoints=[
            aas_types.Endpoint(
                interface="SUBMODEL-3.2",
                protocol_information=aas_types.ProtocolInformation(
                    href="https://example.com/submodels/dXJuOmV4YW1wbGU6c3VibW9kZWw6MQ"
                ),
            )
        ],
    )


def _accepted() -> http.Response:
    return http.Response(
        status_code=202,
        headers={"Location": "/bulk/status/some%2Fhandle"},
        body=b"",
    )


def _finished() -> http.Response:
    return http.Response(
        status_code=302,
        headers={"Location": "/bulk/result/some%2Fhandle"},
        body=b"",
    )


class TestBulk(_Case):
    def test_post_stored(self) -> None:
        server = self.server(
            # The snapshot, the submission, the status, the result, the read afterwards
            _not_found(),
            _accepted(),
            _finished(),
            tests_common.no_content(),
            tests_common.respond(_descriptor()),
        )
        handle = submodel_registry.bulk_post_submodel(server, [_descriptor()])
        async_bulk.bulk_get_async_status(server, handle.handle_id)
        async_bulk.bulk_get_async_result(server, handle.handle_id)
        self.assert_methods(["GET", "POST", "GET", "GET", "GET"])
        self.assert_all_responses_used()

    def test_post_not_stored(self) -> None:
        server = self.server(
            _not_found(),
            _accepted(),
            tests_common.no_content(),
            _not_found(),
        )
        handle = submodel_registry.bulk_post_submodel(server, [_descriptor()])
        with self.assertRaises(icontract.ViolationError) as context:
            async_bulk.bulk_get_async_result(server, handle.handle_id)
        self.assertIn("'succeeded'", str(context.exception))
        self.assertIn("does not store the resource", str(context.exception))

    def test_put_stored_differently(self) -> None:
        server = self.server(
            tests_common.respond(_descriptor()),
            _accepted(),
            tests_common.no_content(),
            tests_common.respond(_descriptor()),
        )
        handle = submodel_registry.bulk_put_submodel_descriptors_by_id(
            server, [_descriptor("replaced")]
        )
        with self.assertRaises(icontract.ViolationError) as context:
            async_bulk.bulk_get_async_result(server, handle.handle_id)
        self.assertIn("does not store the resource", str(context.exception))

    def test_duplicates_are_not_compared(self) -> None:
        server = self.server(
            tests_common.respond(_descriptor()),
            _accepted(),
            tests_common.no_content(),
        )
        handle = submodel_registry.bulk_put_submodel_descriptors_by_id(
            server, [_descriptor("first"), _descriptor("second")]
        )
        async_bulk.bulk_get_async_result(server, handle.handle_id)
        self.assert_all_responses_used()

    def test_delete_still_there(self) -> None:
        server = self.server(
            tests_common.respond(_descriptor()),
            _accepted(),
            tests_common.no_content(),
            tests_common.respond(_descriptor()),
        )
        handle = submodel_registry.bulk_delete_submodel_descriptors_by_id(
            server, [_DESCRIPTOR_ID]
        )
        with self.assertRaises(icontract.ViolationError) as context:
            async_bulk.bulk_get_async_result(server, handle.handle_id)
        self.assertIn("is still there", str(context.exception))

    def test_failed_without_effect(self) -> None:
        server = self.server(
            _not_found(),
            _accepted(),
            _bad_request(),
            _not_found(),
        )
        handle = submodel_registry.bulk_post_submodel(server, [_descriptor()])
        with self.assertRaises(errors.BadRequest):
            async_bulk.bulk_get_async_result(server, handle.handle_id)
        self.assert_all_responses_used()

    def test_failed_with_effect(self) -> None:
        server = self.server(
            _not_found(),
            _accepted(),
            _bad_request(),
            tests_common.respond(_descriptor()),
        )
        handle = submodel_registry.bulk_post_submodel(server, [_descriptor()])
        with self.assertRaises(icontract.ViolationError) as context:
            async_bulk.bulk_get_async_result(server, handle.handle_id)
        self.assertIn("'failed'", str(context.exception))
        self.assertIn("changed from None", str(context.exception))
        self.assertIsInstance(context.exception.__cause__, errors.BadRequest)

    def test_rejected_submission_with_effect(self) -> None:
        server = self.server(
            _not_found(),
            _bad_request(),
            tests_common.respond(_descriptor()),
        )
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_registry.bulk_post_submodel(server, [_descriptor()])
        self.assertIn("rejected the request", str(context.exception))

    def test_effect_checked_once(self) -> None:
        server = self.server(
            _not_found(),
            _accepted(),
            tests_common.no_content(),
            tests_common.respond(_descriptor()),
            # The result once more, without reading the descriptor again
            tests_common.no_content(),
        )
        handle = submodel_registry.bulk_post_submodel(server, [_descriptor()])
        async_bulk.bulk_get_async_result(server, handle.handle_id)
        async_bulk.bulk_get_async_result(server, handle.handle_id)
        self.assert_all_responses_used()


def _packages(*package_ids: str) -> http.Response:
    return tests_common.respond(
        aas_types.GetPackageDescriptionsResult(
            paging_metadata=aas_types.PagingMetadata(),
            result=[
                aas_types.PackageDescription(package_id=package_id)
                for package_id in package_ids
            ],
        )
    )


def _upload_accepted() -> http.Response:
    response = tests_common.raw_json_response({"handleId": "handle/1"})
    return http.Response(status_code=202, headers=response.headers, body=response.body)


def _upload_result(execution_state: aas_types.ExecutionState) -> http.Response:
    return tests_common.respond(
        aas_types.BaseOperationResult(
            execution_state=execution_state,
            success=execution_state == aas_types.ExecutionState.COMPLETED,
        )
    )


def _package(content: bytes) -> http.Response:
    return http.Response(
        status_code=200,
        headers={"Content-Type": client_aasx_file_server.CONTENT_TYPE},
        body=content,
    )


_PACKAGE: Final[bytes] = b"PK\x03\x04"


class TestAsyncUpload(_Case):
    def test_completed(self) -> None:
        server = self.server(
            # The listing before, the upload, the result, the listing and the content
            _packages("old"),
            _upload_accepted(),
            _upload_result(aas_types.ExecutionState.COMPLETED),
            _packages("old", "new"),
            _package(_PACKAGE),
        )
        handle = aasx_file_server.post_async_aasx_package(server, _PACKAGE)
        aasx_file_server.get_aasx_async_result(server, handle.handle_id)
        self.assert_all_responses_used()

    def test_completed_without_a_new_package(self) -> None:
        server = self.server(
            _packages("old"),
            _upload_accepted(),
            _upload_result(aas_types.ExecutionState.COMPLETED),
            _packages("old"),
        )
        handle = aasx_file_server.post_async_aasx_package(server, _PACKAGE)
        with self.assertRaises(icontract.ViolationError) as context:
            aasx_file_server.get_aasx_async_result(server, handle.handle_id)
        self.assertIn("no new package", str(context.exception))

    def test_completed_with_other_content(self) -> None:
        server = self.server(
            _packages(),
            _upload_accepted(),
            _upload_result(aas_types.ExecutionState.COMPLETED),
            _packages("new"),
            _package(b"PK\x03\x04 but different"),
        )
        handle = aasx_file_server.post_async_aasx_package(server, _PACKAGE)
        with self.assertRaises(icontract.ViolationError) as context:
            aasx_file_server.get_aasx_async_result(server, handle.handle_id)
        self.assertIn("gives back the uploaded content", str(context.exception))

    def test_failed_with_a_new_package(self) -> None:
        server = self.server(
            _packages(),
            _upload_accepted(),
            _upload_result(aas_types.ExecutionState.FAILED),
            _packages("new"),
        )
        handle = aasx_file_server.post_async_aasx_package(server, _PACKAGE)
        with self.assertRaises(icontract.ViolationError) as context:
            aasx_file_server.get_aasx_async_result(server, handle.handle_id)
        self.assertIn("lists the new packages ['new']", str(context.exception))


if __name__ == "__main__":
    unittest.main()
