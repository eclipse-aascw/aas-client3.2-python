# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the mapping of the responses to the errors."""

import json
import unittest
from typing import Final, Iterator, List, Tuple

import aas_core3_2.types as aas_types

from aas_client3_2 import errors
from aas_client3_2 import http

_RESULT_BODY: Final[bytes] = json.dumps(
    {
        "messages": [
            {
                "messageType": "Error",
                "text": "Submodel not found",
                "code": "AAS-404",
            }
        ]
    }
).encode("utf-8")


def _response(
    status_code: int, body: bytes = b"", content_type: str = "application/json"
) -> http.Response:
    return http.Response(
        status_code=status_code, headers={"Content-Type": content_type}, body=body
    )


class TestErrorFromResponse(unittest.TestCase):
    def test_mapping_of_status_codes(self) -> None:
        for status_code, expected_type in [
            (400, errors.BadRequest),
            (401, errors.Unauthorized),
            (403, errors.Forbidden),
            (404, errors.NotFound),
            (405, errors.MethodNotAllowed),
            (409, errors.Conflict),
            (501, errors.NotImplementedByServer),
            (500, errors.HttpError),
            (418, errors.HttpError),
            (302, errors.HttpError),
        ]:
            error = errors.error_from_response(_response(status_code))
            self.assertIs(expected_type, type(error), status_code)
            self.assertIsInstance(error, errors.Error)
            self.assertEqual(status_code, error.response.status_code)

    def test_result_is_parsed(self) -> None:
        error = errors.error_from_response(_response(404, _RESULT_BODY))

        assert error.result is not None
        messages = list(error.result.over_messages_or_empty())
        self.assertEqual(1, len(messages))
        self.assertEqual(aas_types.MessageTypeEnum.ERROR, messages[0].message_type)
        self.assertEqual("Submodel not found", messages[0].text)

        self.assertEqual(
            "Unexpected status code 404; Error (AAS-404): Submodel not found",
            str(error),
        )

    def test_result_with_another_content_type_is_not_parsed(self) -> None:
        error = errors.error_from_response(
            _response(404, _RESULT_BODY, content_type="text/plain")
        )
        self.assertIsNone(error.result)
        self.assertEqual("Unexpected status code 404", str(error))

    def test_body_which_is_not_a_result(self) -> None:
        for body in [
            b"",
            b"<html>Bad Gateway</html>",
            b"\xff\xfe",
            b"[1, 2, 3]",
            b'{"messages": "oops"}',
        ]:
            error = errors.error_from_response(_response(502, body))
            self.assertIsNone(error.result, body)
            self.assertEqual("Unexpected status code 502", str(error))


class TestRaiseForUnexpectedStatus(unittest.TestCase):
    def test_expected(self) -> None:
        errors.raise_for_unexpected_status(_response(201), {200, 201})

    def test_unexpected(self) -> None:
        with self.assertRaises(errors.Conflict):
            errors.raise_for_unexpected_status(_response(409), {200, 201})


class _CountingChunks:
    """Iterate over the chunks, and count how many have been consumed."""

    def __init__(self, chunks: List[bytes]) -> None:
        self._iterator = iter(chunks)
        self.consumed = 0

    def __iter__(self) -> Iterator[bytes]:
        return self

    def __next__(self) -> bytes:
        chunk = next(self._iterator)
        self.consumed += 1
        return chunk


def _streamed(
    status_code: int, chunks: List[bytes]
) -> Tuple[http.StreamedResponse, _CountingChunks]:
    counting = _CountingChunks(chunks)
    return (
        http.StreamedResponse(
            status_code=status_code,
            headers={"Content-Type": "application/json"},
            chunks=counting,
        ),
        counting,
    )


class TestErrorFromStreamedResponse(unittest.TestCase):
    def test_small_body(self) -> None:
        streamed, _ = _streamed(
            404, [_RESULT_BODY[:10], _RESULT_BODY[10:20], _RESULT_BODY[20:]]
        )
        error = errors.error_from_streamed_response(streamed)

        self.assertIsInstance(error, errors.NotFound)
        self.assertEqual(_RESULT_BODY, error.response.body)
        self.assertIsNotNone(error.result)
        self.assertEqual(
            "application/json",
            http.find_header(error.response.headers, "content-type"),
        )

    def test_body_is_truncated(self) -> None:
        streamed, counting = _streamed(500, [b"x" * 7] * 100)
        error = errors.error_from_streamed_response(streamed, max_body_size=20)

        self.assertEqual(b"x" * 20, error.response.body)
        self.assertIsNone(error.result)

        # NOTE (mristin):
        # The rest of the body must not be read.
        self.assertEqual(3, counting.consumed)

    def test_default_limit(self) -> None:
        chunk = b"x" * (64 * 1024)
        streamed, counting = _streamed(500, [chunk] * 1000)
        error = errors.error_from_streamed_response(streamed)

        self.assertEqual(errors.MAX_STREAMED_ERROR_BODY_SIZE, len(error.response.body))
        self.assertEqual(16, counting.consumed)


class TestUnexpectedResponse(unittest.TestCase):
    def test_message(self) -> None:
        error = errors.UnexpectedResponse(
            _response(200, b"{"), ValueError("Expecting value")
        )
        self.assertEqual(
            "Failed to de-serialize the response with the status code 200: "
            "Expecting value",
            str(error),
        )
        self.assertIsInstance(error, errors.Error)


if __name__ == "__main__":
    unittest.main()
