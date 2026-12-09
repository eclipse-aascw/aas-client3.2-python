# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the contracts which span several calls or a broken connection."""

import inspect
import json
import socket
import threading
import unittest
from typing import List, Optional

import aas_core3_2.types as aas_types
import icontract

import tests.common as tests_common
from aas_client3_2 import errors
from aas_client3_2 import http
from aas_testing_client3_2 import _interruption
from aas_testing_client3_2 import aas as plain_aas
from aas_testing_client3_2 import aas_repository as plain_aas_repository
from aas_testing_client3_2 import aasx_file_server as plain_aasx_file_server
from aas_testing_client3_2 import async_bulk as plain_async_bulk
from aas_testing_client3_2 import submodel as plain_submodel
from aas_testing_client3_2 import submodel_repository as plain_submodel_repository
from aas_testing_client3_2 import _snapshots
from aas_testing_client3_2.sequential import async_bulk
from aas_testing_client3_2.sequential import interrupted
from aas_testing_client3_2.sequential import submodel_repository


def _property(id_short: Optional[str], value: str) -> aas_types.Property:
    return aas_types.Property(
        id_short=id_short, value_type=aas_types.DataTypeDefXSD.INT, value=value
    )


def _submodel(*elements: aas_types.SubmodelElement) -> aas_types.Submodel:
    return aas_types.Submodel(
        id="urn:example:submodel:1", submodel_elements=list(elements)
    )


class TestValuesStored(unittest.TestCase):
    def test_same_values(self) -> None:
        self.assertTrue(
            _snapshots.values_stored(
                _submodel(_property("speed", "2")),
                _submodel(_property("speed", "2")),
                None,
            )
        )

    def test_other_value(self) -> None:
        self.assertFalse(
            _snapshots.values_stored(
                _submodel(_property("speed", "2")),
                _submodel(_property("speed", "1")),
                None,
            )
        )

    def test_elements_not_in_the_patch_may_stay(self) -> None:
        self.assertTrue(
            _snapshots.values_stored(
                _submodel(_property("speed", "2")),
                _submodel(_property("speed", "2"), _property("torque", "3")),
                None,
            )
        )

    def test_element_at_a_path(self) -> None:
        stored = _submodel(
            aas_types.SubmodelElementCollection(
                id_short="limits", value=[_property("maximum", "100")]
            )
        )
        self.assertTrue(
            _snapshots.values_stored(
                _property("maximum", "100"), stored, "limits.maximum"
            )
        )
        self.assertFalse(
            _snapshots.values_stored(
                _property("maximum", "99"), stored, "limits.maximum"
            )
        )

    def test_items_of_a_list_must_match(self) -> None:
        def submodel_with_readings(*values: str) -> aas_types.Submodel:
            return _submodel(
                aas_types.SubmodelElementList(
                    id_short="readings",
                    type_value_list_element=aas_types.AASSubmodelElements.PROPERTY,
                    value_type_list_element=aas_types.DataTypeDefXSD.INT,
                    value=[_property(None, value) for value in values],
                )
            )

        self.assertFalse(
            _snapshots.values_stored(
                submodel_with_readings("1", "2"),
                submodel_with_readings("1", "2", "3"),
                None,
            )
        )


def _status_running() -> http.Response:
    return tests_common.json_response(200, b'{"executionState": "Running"}')


def _status_finished(handle_id: str = "handle") -> http.Response:
    return http.Response(
        status_code=302,
        headers={"Location": f"{tests_common.BASE_URL}/bulk/result/{handle_id}"},
        body=b"",
    )


def _result_succeeded() -> http.Response:
    return http.Response(status_code=204, headers={}, body=b"")


def _result_failed() -> http.Response:
    return tests_common.json_response(400, b'{"messages": []}')


def _not_found() -> http.Response:
    return tests_common.json_response(404, b'{"messages": []}')


def _server(responses: List[http.Response]) -> http.Server:
    return http.Server(
        transport=tests_common.FakeTransport(responses), base_url=tests_common.BASE_URL
    )


class TestBulkProgress(unittest.TestCase):
    def test_forward(self) -> None:
        server = _server(
            [_status_running(), _status_finished(), _result_succeeded(), _not_found()]
        )
        self.assertFalse(async_bulk.bulk_get_async_status(server, "handle").finished)
        self.assertTrue(async_bulk.bulk_get_async_status(server, "handle").finished)
        async_bulk.bulk_get_async_result(server, "handle")

        # NOTE (mristin):
        # Part 2 lets a server remove the result once it was retrieved.
        with self.assertRaises(errors.NotFound):
            async_bulk.bulk_get_async_result(server, "handle")

    def test_running_again_after_finished(self) -> None:
        server = _server([_status_finished(), _status_running()])
        async_bulk.bulk_get_async_status(server, "handle")
        with self.assertRaises(icontract.ViolationError) as context:
            async_bulk.bulk_get_async_status(server, "handle")
        self.assertIn("went back from FINISHED to RUNNING", str(context.exception))

    def test_outcome_changes(self) -> None:
        server = _server([_result_succeeded(), _result_failed()])
        async_bulk.bulk_get_async_result(server, "handle")
        with self.assertRaises(icontract.ViolationError) as context:
            async_bulk.bulk_get_async_result(server, "handle")
        self.assertIn("outcome of the finished request changed", str(context.exception))

    def test_gone_result_comes_back(self) -> None:
        server = _server([_result_succeeded(), _not_found(), _result_succeeded()])
        async_bulk.bulk_get_async_result(server, "handle")
        with self.assertRaises(errors.NotFound):
            async_bulk.bulk_get_async_result(server, "handle")
        with self.assertRaises(icontract.ViolationError):
            async_bulk.bulk_get_async_result(server, "handle")

    def test_not_found_before_the_end_tells_nothing(self) -> None:
        server = _server([_not_found(), _status_running()])
        with self.assertRaises(errors.NotFound):
            async_bulk.bulk_get_async_result(server, "handle")
        async_bulk.bulk_get_async_status(server, "handle")

    def test_handles_are_separate(self) -> None:
        server = _server([_status_finished("one"), _status_running()])
        async_bulk.bulk_get_async_status(server, "one")
        async_bulk.bulk_get_async_status(server, "another")


class TestOperationProgress(unittest.TestCase):
    def test_failed_after_completed(self) -> None:
        def result(state: str) -> http.Response:
            return tests_common.json_response(
                200, json.dumps({"executionState": state, "success": True}).encode()
            )

        server = _server([result("Completed"), result("Failed")])
        submodel_repository.get_operation_async_result(
            server, "urn:example:submodel:1", "start", "handle"
        )
        with self.assertRaises(icontract.ViolationError):
            submodel_repository.get_operation_async_result(
                server, "urn:example:submodel:1", "start", "handle"
            )


class TestSendCut(unittest.TestCase):
    def received(self, fraction: float, body: bytes) -> bytes:
        """Send a request cut at the fraction, and give what the server received."""
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        self.addCleanup(listener.close)
        port = listener.getsockname()[1]

        chunks: List[bytes] = []

        def serve() -> None:
            connection, _ = listener.accept()
            with connection:
                while True:
                    chunk = connection.recv(65536)
                    if len(chunk) == 0:
                        break
                    chunks.append(chunk)

        thread = threading.Thread(target=serve)
        thread.start()

        _interruption.send_cut(
            http.Request(
                method="PUT",
                url=f"http://127.0.0.1:{port}/submodels/abc?level=core",
                headers={"Content-Type": "application/json"},
                body=body,
            ),
            fraction,
            headers={"Authorization": "Bearer token"},
            settle=0.0,
        )
        thread.join(timeout=10)

        return b"".join(chunks)

    def test_cut_in_the_middle(self) -> None:
        received = self.received(0.5, b"0123456789")
        head, _, body = received.partition(b"\r\n\r\n")
        self.assertTrue(head.startswith(b"PUT /submodels/abc?level=core HTTP/1.1"))
        self.assertIn(b"Content-Length: 10", head)
        self.assertIn(b"Authorization: Bearer token", head)
        self.assertEqual(b"01234", body)

    def test_cut_before_the_body(self) -> None:
        _, _, body = self.received(0.0, b"0123456789").partition(b"\r\n\r\n")
        self.assertEqual(b"", body)

    def test_whole_body(self) -> None:
        _, _, body = self.received(1.0, b"0123456789").partition(b"\r\n\r\n")
        self.assertEqual(b"0123456789", body)


class TestOldOrNew(unittest.TestCase):
    def test_states(self) -> None:
        old = _submodel(_property("speed", "1"))
        new = _submodel(_property("speed", "2"))
        mix = _submodel(_property("speed", "2"), _property("torque", "3"))

        def state(
            submodel: Optional[aas_types.Submodel],
        ) -> "_snapshots.State[aas_types.Class]":
            return _snapshots.State(value=submodel)

        self.assertTrue(interrupted.old_or_new(state(old), state(old), new))
        self.assertTrue(interrupted.old_or_new(state(old), state(new), new))
        self.assertTrue(interrupted.old_or_new(state(None), state(None), new))
        self.assertFalse(interrupted.old_or_new(state(old), state(mix), new))
        self.assertFalse(interrupted.old_or_new(state(old), state(None), new))

        self.assertTrue(
            interrupted.old_or_new_bytes(
                _snapshots.State(b"old"), _snapshots.State(b"new"), b"new"
            )
        )
        self.assertFalse(
            interrupted.old_or_new_bytes(
                _snapshots.State(b"old"), _snapshots.State(b"ne"), b"new"
            )
        )


class TestPathSegments(unittest.TestCase):
    def test_id_short_path_and_handle_which_are_no_segment(self) -> None:
        # NOTE (mristin):
        # The servers resolve the dot segments, so deleting the element ".."
        # would delete the whole submodel.
        transport = tests_common.FakeTransport([])
        server = http.Server(transport=transport, base_url=tests_common.BASE_URL)
        for text in ["", ".", ".."]:
            with self.subTest(text=text):
                with self.assertRaises(icontract.ViolationError):
                    plain_submodel_repository.delete_submodel_element_by_path(
                        server, "urn:example:submodel:1", text
                    )
                with self.assertRaises(icontract.ViolationError):
                    plain_async_bulk.bulk_get_async_status(server, text)

        self.assertEqual([], transport.requests)


class TestEveryPathSegmentIsChecked(unittest.TestCase):
    def test_preconditions(self) -> None:
        # NOTE (mristin):
        # The AASX handles are encoded in base64url, so "." and ".." are fine there.
        checked = 0
        for module in [
            plain_aas,
            plain_aas_repository,
            plain_async_bulk,
            plain_submodel,
            plain_submodel_repository,
        ]:
            for name, function in inspect.getmembers(module, inspect.isfunction):
                if name.startswith("_") or function.__module__ != module.__name__:
                    continue
                for parameter in ("id_short_path", "handle_id"):
                    if parameter not in inspect.signature(function).parameters:
                        continue
                    with self.subTest(function=name, parameter=parameter):
                        conditions = [
                            contract.condition
                            for group in getattr(function, "__preconditions__", [])
                            for contract in group
                            if contract.condition_args == [parameter]
                        ]
                        self.assertEqual(1, len(conditions))
                        self.assertFalse(conditions[0](".."))
                        self.assertTrue(conditions[0]("motor..speed"))
                        checked += 1

        self.assertGreater(checked, 90)

    def test_aasx_handles_may_be_dots(self) -> None:
        for function in [
            plain_aasx_file_server.get_aasx_async_status,
            plain_aasx_file_server.get_aasx_async_result,
        ]:
            (condition,) = [
                contract.condition
                for group in function.__preconditions__  # type: ignore[attr-defined]
                for contract in group
                if contract.condition_args == ["handle_id"]
            ]
            self.assertTrue(condition(".."))
            self.assertFalse(condition(""))


class TestStatusLocation(unittest.TestCase):
    def _invoke(self, location: str) -> aas_types.OperationHandle:
        transport = tests_common.FakeTransport(
            [http.Response(status_code=202, headers={"Location": location}, body=b"")]
        )
        return plain_submodel_repository.invoke_operation_async_value_only(
            http.Server(transport=transport, base_url=tests_common.BASE_URL),
            "urn:example:submodel:1",
            "op",
            aas_types.OperationRequestAsyncValueOnly(client_timeout_duration="PT1S"),
        )

    def test_as_part_2_defines_it(self) -> None:
        self.assertEqual("h-1", self._invoke("/op/operation-status/h-1").handle_id)

    def test_value_suffix_is_reported(self) -> None:
        # NOTE (mristin):
        # The client accepts it, but Part 2 does not define it.
        with self.assertRaises(icontract.ViolationError):
            self._invoke("/op/operation-status/h-1/$value")


if __name__ == "__main__":
    unittest.main()
