# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the handling of the asynchronous invocation of operations."""

import json
import unittest
from typing import Any, Mapping, Optional

import aas_core3_2.types as aas_types

from aas_client3_2 import _invocation
from aas_client3_2 import errors
from aas_client3_2 import http


def _response(
    status_code: int,
    headers: Optional[Mapping[str, str]] = None,
    jsonable: Optional[Any] = None,
) -> http.Response:
    if headers is None:
        headers = {"Content-Type": "application/json"} if jsonable is not None else {}

    return http.Response(
        status_code=status_code,
        headers=headers,
        body=json.dumps(jsonable).encode("utf-8") if jsonable is not None else b"",
    )


class TestHandle(unittest.TestCase):
    def test_from_absolute_location(self) -> None:
        self.assertEqual(
            "SMREPO-ASYNC-0WWh_q3M",
            _invocation.handle_from_location(
                "http://example.com/submodels/c20x/submodel-elements/op"
                "/operation-status/SMREPO-ASYNC-0WWh_q3M"
            ),
        )

    def test_from_relative_location_with_a_query(self) -> None:
        self.assertEqual(
            "h-1",
            _invocation.handle_from_location(
                "/submodel-elements/op/operation-status/h-1?x=1"
            ),
        )

    def test_url_decoded_and_encoded_again(self) -> None:
        handle_id = _invocation.handle_from_location(
            "/submodel-elements/op/operation-status/h%2F1%20x"
        )
        self.assertEqual("h/1 x", handle_id)
        self.assertEqual("h%2F1%20x", _invocation.encode_handle_id(handle_id))

    def test_base64url_handle_is_not_encoded_again(self) -> None:
        self.assertEqual("aDE", _invocation.encode_handle_id("aDE"))

    def test_from_value_only_location(self) -> None:
        self.assertEqual(
            "h-1",
            _invocation.handle_from_location(
                "/submodel-elements/op/operation-status/h-1/$value"
            ),
        )

    def test_handle_which_is_no_segment(self) -> None:
        for handle_id in ["", ".", ".."]:
            with self.subTest(handle_id=handle_id), self.assertRaises(ValueError):
                _invocation.encode_handle_id(handle_id)

    def test_location_without_a_handle(self) -> None:
        for location in [
            "/submodel-elements/op",
            "/submodel-elements/op/operation-status/",
            "/submodel-elements/op/operation-status/h/more",
            "/submodel-elements/op/operation-status/$value",
        ]:
            with self.subTest(location=location), self.assertRaises(ValueError):
                _invocation.handle_from_location(location)

    def test_accepted(self) -> None:
        handle = _invocation.parse_accepted(
            _response(202, {"Location": "/op/operation-status/h-1"})
        )
        self.assertEqual("h-1", handle.handle_id)

    def test_accepted_with_a_dot_segment_as_handle(self) -> None:
        # NOTE (mristin):
        # The client could not send such a handle back.
        for location in ["/op/operation-status/%2E%2E", "/op/operation-status/."]:
            with (
                self.subTest(location=location),
                self.assertRaises(errors.UnexpectedResponse),
            ):
                _invocation.parse_accepted(_response(202, {"Location": location}))

    def test_value_suffix_only_for_the_operations(self) -> None:
        # NOTE (mristin):
        # Part 2 defines no /$value for the status of the bulk operations.
        with self.assertRaises(ValueError):
            _invocation.handle_from_location("/bulk/status/h-1/$value", "/bulk/status/")
        self.assertEqual(
            "h-1", _invocation.handle_from_location("/bulk/status/h-1", "/bulk/status/")
        )

    def test_accepted_without_location(self) -> None:
        with self.assertRaises(errors.UnexpectedResponse) as context:
            _invocation.parse_accepted(_response(202))
        self.assertIn("Location", str(context.exception))

    def test_accepted_with_another_status(self) -> None:
        with self.assertRaises(errors.HttpError):
            _invocation.parse_accepted(
                _response(200, {"Location": "/op/operation-status/h-1"})
            )


class TestStatus(unittest.TestCase):
    def test_running(self) -> None:
        status = _invocation.parse_status(
            _response(200, jsonable={"executionState": "Running", "success": True})
        )
        assert isinstance(status, aas_types.BaseOperationResult)
        self.assertEqual(aas_types.ExecutionState.RUNNING, status.execution_state)

    def test_result_after_a_followed_redirect(self) -> None:
        status = _invocation.parse_status(
            _response(
                200,
                jsonable={
                    "executionState": "Completed",
                    "success": True,
                    "outputArguments": [],
                },
            )
        )
        assert isinstance(status, aas_types.BaseOperationResult)
        self.assertEqual(aas_types.ExecutionState.COMPLETED, status.execution_state)

    def test_redirect(self) -> None:
        self.assertEqual(
            "/op/operation-results/h",
            _invocation.parse_status(
                _response(302, {"Location": "/op/operation-results/h"})
            ),
        )

    def test_redirect_without_location(self) -> None:
        with self.assertRaises(errors.UnexpectedResponse):
            _invocation.parse_status(_response(302))

    def test_invalid_state(self) -> None:
        with self.assertRaises(errors.UnexpectedResponse):
            _invocation.parse_status(_response(200, jsonable={"executionState": "?"}))


class TestResolveResultUrl(unittest.TestCase):
    _STATUS_URL = "https://example.com/api/op/operation-status/h"

    def test_relative(self) -> None:
        self.assertEqual(
            "https://example.com/api/op/operation-results/h",
            _invocation.resolve_result_url(
                "https://example.com/api", self._STATUS_URL, "../operation-results/h"
            ),
        )

    def test_default_port_is_the_same_origin(self) -> None:
        url = "https://EXAMPLE.com:443/api/op/operation-results/h"
        self.assertEqual(
            url,
            _invocation.resolve_result_url(
                "https://example.com/api", self._STATUS_URL, url
            ),
        )

    def test_other_origins_are_refused(self) -> None:
        for location in [
            "https://elsewhere.com/api/op/operation-results/h",
            "http://example.com/api/op/operation-results/h",
            "https://example.com:8443/api/op/operation-results/h",
            "//elsewhere.com/op/operation-results/h",
            # NOTE (mristin):
            # urlsplit reads example.com as the host, requests elsewhere.com.
            "http://elsewhere.com\\@example.com/api/op/operation-results/h",
            "//elsewhere.com\\@example.com/api/op/operation-results/h",
        ]:
            with self.subTest(location=location), self.assertRaises(ValueError):
                _invocation.resolve_result_url(
                    "https://example.com/api", self._STATUS_URL, location
                )


if __name__ == "__main__":
    unittest.main()
