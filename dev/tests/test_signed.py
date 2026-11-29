# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the parsing of the signed identifiables."""

import json
import unittest

import tests.common as tests_common
from aas_client3_2 import _signed
from aas_client3_2 import errors
from aas_client3_2 import http


def _response(body: bytes, content_type: str = "text/plain") -> http.Response:
    return http.Response(
        status_code=200, headers={"Content-Type": content_type}, body=body
    )


class TestParse(unittest.TestCase):
    _JWS = tests_common.fake_jws({"id": "urn:x", "modelType": "Submodel"})

    def test_plain_text(self) -> None:
        self.assertEqual(self._JWS, _signed.parse(_response(self._JWS.encode())))

    def test_trailing_newline(self) -> None:
        self.assertEqual(
            self._JWS, _signed.parse(_response(self._JWS.encode() + b"\n"))
        )

    def test_json_string_is_refused(self) -> None:
        body = json.dumps(self._JWS).encode()
        with self.assertRaises(errors.UnexpectedResponse):
            _signed.parse(_response(body, "application/json"))

    def test_not_a_jws(self) -> None:
        for body in [
            b"",
            b"not a jws",
            b"a.b",
            b"a.b.c.d.e",
            b'{"payload": "x"}',
            b'"not.a jws.x"',
            b"[1]",
        ]:
            with self.subTest(body=body), self.assertRaises(errors.UnexpectedResponse):
                _signed.parse(_response(body))

    def test_not_utf_8(self) -> None:
        with self.assertRaises(errors.UnexpectedResponse):
            _signed.parse(_response(b"\xff\xfe"))

    def test_error_status(self) -> None:
        with self.assertRaises(errors.NotFound):
            _signed.parse(tests_common.json_response(404, b'{"messages": []}'))


if __name__ == "__main__":
    unittest.main()
