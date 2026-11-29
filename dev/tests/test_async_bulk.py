# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the operations of the Async Bulk Status API and the Async Bulk Result API."""

from typing import Final
import unittest

import aas_core3_2.types as aas_types

import tests.common as tests_common
from aas_client3_2 import _json
from aas_client3_2 import async_bulk
from aas_client3_2 import errors
from aas_client3_2 import http

_HANDLE_ID: Final[str] = "some/handle"

_BASE_URL: Final[str] = tests_common.BASE_URL


def _running(retry_after: str = "") -> http.Response:
    headers = {"Content-Type": "application/json"}
    if retry_after != "":
        headers["Retry-After"] = retry_after

    return http.Response(
        status_code=200,
        headers=headers,
        body=_json.serialize(
            aas_types.BaseOperationResult(
                execution_state=aas_types.ExecutionState.RUNNING, success=True
            )
        ),
    )


def _found() -> http.Response:
    return http.Response(
        status_code=302,
        headers={"Location": "/bulk/result/some%2Fhandle"},
        body=b"",
    )


def _server(*responses: http.Response) -> http.Server:
    return http.Server(
        transport=tests_common.FakeTransport(responses), base_url=_BASE_URL
    )


class _Case(tests_common.OperationCase):
    golden_dir_name = "async_bulk"


class TestStatus(_Case):
    def test_running(self) -> None:
        got = self.call(
            lambda server: async_bulk.bulk_get_async_status(server, _HANDLE_ID),
            _running(retry_after="3"),
            "bulk_get_async_status",
        )
        self.assertFalse(got.finished)
        assert got.running is not None
        self.assertEqual(aas_types.ExecutionState.RUNNING, got.running.execution_state)
        self.assertEqual(3, got.retry_after)

    def test_running_without_retry_after(self) -> None:
        got = async_bulk.bulk_get_async_status(_server(_running()), _HANDLE_ID)
        self.assertFalse(got.finished)
        self.assertIsNone(got.retry_after)

    def test_finished(self) -> None:
        got = async_bulk.bulk_get_async_status(_server(_found()), _HANDLE_ID)
        self.assertTrue(got.finished)
        self.assertIsNone(got.running)

    def test_invalid_retry_after(self) -> None:
        # NOTE (mristin):
        # The full-width digit is a digit for Python, but not for HTTP.
        full_width_one = "\uff11"
        for value in ["soon", "-1", "Wed, 21 Oct 2026 07:28:00 GMT", full_width_one]:
            with (
                self.subTest(value=value),
                self.assertRaises(errors.UnexpectedResponse),
            ):
                async_bulk.bulk_get_async_status(
                    _server(_running(retry_after=value)), _HANDLE_ID
                )

    def test_redirect_without_location(self) -> None:
        with self.assertRaises(errors.UnexpectedResponse):
            async_bulk.bulk_get_async_status(
                _server(http.Response(status_code=302, headers={}, body=b"")),
                _HANDLE_ID,
            )

    def test_followed_redirect_is_refused(self) -> None:
        # NOTE (mristin):
        # A transport which follows the redirect against our request gives the 204
        # of the result, which the status endpoint never gives.
        with self.assertRaises(errors.HttpError):
            async_bulk.bulk_get_async_status(
                _server(tests_common.no_content()), _HANDLE_ID
            )


class TestResult(_Case):
    def test_success(self) -> None:
        self.call(
            lambda server: async_bulk.bulk_get_async_result(server, _HANDLE_ID),
            tests_common.no_content(),
            "bulk_get_async_result",
        )

    def test_failure_raises_with_the_messages(self) -> None:
        result = aas_types.Result(
            messages=[
                aas_types.Message(
                    message_type=aas_types.MessageTypeEnum.ERROR,
                    text="Descriptor urn:example:aas:1 already exists",
                )
            ]
        )
        with self.assertRaises(errors.BadRequest) as context:
            async_bulk.bulk_get_async_result(
                _server(tests_common.respond(result, status_code=400)), _HANDLE_ID
            )

        assert context.exception.result is not None
        self.assertEqual(
            ["Descriptor urn:example:aas:1 already exists"],
            [
                message.text
                for message in context.exception.result.over_messages_or_empty()
            ],
        )


if __name__ == "__main__":
    unittest.main()
