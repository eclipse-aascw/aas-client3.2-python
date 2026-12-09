# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the protocol and the encoding of the URLs."""

import contextlib
import datetime
import unittest
from typing import Iterator, List

from aas_client3_2 import http


class TestBase64url(unittest.TestCase):
    def test_no_padding(self) -> None:
        for text in ["a", "ab", "abc", "abcd", "urn:example:submodel:1"]:
            encoded = http.encode_base64url(text)
            self.assertNotIn("=", encoded, text)

    def test_url_safe_alphabet(self) -> None:
        # NOTE (mristin):
        # These bytes give ``+`` and ``/`` in the standard alphabet.
        encoded = http.encode_base64url("ûÿ¿")
        self.assertNotIn("+", encoded)
        self.assertNotIn("/", encoded)

    def test_round_trip(self) -> None:
        for text in [
            "",
            "a",
            "ab",
            "abc",
            "https://example.com/ids/sm/1?x=y&z",
            "urn:über:\U0001f600",
        ]:
            self.assertEqual(text, http.decode_base64url(http.encode_base64url(text)))

    def test_decode_with_padding(self) -> None:
        self.assertEqual("a", http.decode_base64url("YQ=="))

    def test_decode_invalid(self) -> None:
        with self.assertRaises(ValueError):
            http.decode_base64url("not base64!")

        with self.assertRaises(ValueError):
            # NOTE (mristin):
            # This is valid base64url, but not valid UTF-8.
            http.decode_base64url("_w")


class TestEncodeIdShortPath(unittest.TestCase):
    def test_brackets_and_dots(self) -> None:
        self.assertEqual(
            "sme1.sme2%5B0%5D.p1", http.encode_id_short_path("sme1.sme2[0].p1")
        )

    def test_slash_is_encoded(self) -> None:
        self.assertEqual("a%2Fb", http.encode_id_short_path("a/b"))


class TestEncodePathSegment(unittest.TestCase):
    def test_dots_within_a_segment(self) -> None:
        self.assertEqual("motor..speed", http.encode_path_segment("motor..speed", "x"))

    def test_no_single_segment_is_refused(self) -> None:
        # NOTE (mristin):
        # The servers resolve the dot segments, so ".." would address the parent.
        for text in ["", ".", ".."]:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    http.encode_path_segment(text, "handle")
                with self.assertRaises(ValueError):
                    http.encode_id_short_path(text)


class TestEncodeIdSegment(unittest.TestCase):
    def test_empty_identifier_is_refused(self) -> None:
        # NOTE (mristin):
        # An empty segment would address the collection instead of the item.
        with self.assertRaises(ValueError):
            http.encode_id_segment("", "submodel identifier")

    def test_identifier(self) -> None:
        self.assertEqual("YQ", http.encode_id_segment("a", "submodel identifier"))


class TestEncodeDateTime(unittest.TestCase):
    def test_offset_with_minutes(self) -> None:
        offset = datetime.timezone(-datetime.timedelta(hours=5, minutes=30))
        self.assertEqual(
            "2026-01-02T03:04:05-05:30",
            http.encode_date_time(
                datetime.datetime(2026, 1, 2, 3, 4, 5, tzinfo=offset)
            ),
        )

    def test_offset_with_seconds_is_sent_in_utc(self) -> None:
        # NOTE (mristin):
        # RFC 3339 has no offsets with seconds, such as the local mean time of
        # Berlin (+00:53:28), so these times are written in UTC.
        offset = datetime.timezone(datetime.timedelta(minutes=53, seconds=28))
        self.assertEqual(
            "1890-01-02T02:10:37+00:00",
            http.encode_date_time(
                datetime.datetime(1890, 1, 2, 3, 4, 5, tzinfo=offset)
            ),
        )


class TestBuildUrl(unittest.TestCase):
    def test_without_query(self) -> None:
        self.assertEqual(
            "https://example.com/api/submodels",
            http.build_url("https://example.com/api", "/submodels"),
        )

    def test_trailing_slash_of_base_url(self) -> None:
        self.assertEqual(
            "https://example.com/api/submodels",
            http.build_url("https://example.com/api/", "/submodels"),
        )

    def test_empty_query(self) -> None:
        self.assertEqual(
            "https://example.com/submodels",
            http.build_url("https://example.com", "/submodels", []),
        )

    def test_query_is_encoded(self) -> None:
        self.assertEqual(
            "https://example.com/submodels?idShort=a%20b%2Fc&limit=10",
            http.build_url(
                "https://example.com",
                "/submodels",
                [("idShort", "a b/c"), ("limit", "10")],
            ),
        )

    def test_path_without_slash(self) -> None:
        with self.assertRaises(ValueError):
            http.build_url("https://example.com", "submodels")


class TestFindHeader(unittest.TestCase):
    def test_case_insensitive(self) -> None:
        headers = {"WWW-Authenticate": 'Bearer error="invalid_token"'}
        self.assertEqual(
            'Bearer error="invalid_token"',
            http.find_header(headers, "www-authenticate"),
        )

    def test_missing(self) -> None:
        self.assertIsNone(http.find_header({}, "Location"))


class TestStreamedBody(unittest.TestCase):
    def test_length_must_be_positive(self) -> None:
        for length in [-1, 0]:
            with self.assertRaises(ValueError):
                http.StreamedBody(chunks=lambda: iter([]), length=length)

    def test_every_iteration_starts_anew(self) -> None:
        body = http.StreamedBody(chunks=lambda: iter([b"ab", b"c"]), length=3)

        self.assertEqual(3, len(body))
        self.assertEqual([b"ab", b"c"], list(body))
        self.assertEqual([b"ab", b"c"], list(body))


class _FakeTransport:
    def __init__(self) -> None:
        self.requests: List[http.Request] = []
        self.released = False

    @contextlib.contextmanager
    def send(self, request: http.Request) -> Iterator[http.StreamedResponse]:
        self.requests.append(request)
        try:
            yield http.StreamedResponse(
                status_code=200,
                headers={"Content-Type": "application/json"},
                chunks=iter([b"{", b"}"]),
            )
        finally:
            self.released = True


class TestSend(unittest.TestCase):
    def test_reads_the_whole_body(self) -> None:
        transport = _FakeTransport()
        request = http.Request(
            method="GET", url="https://example.com/description", headers={}, body=None
        )

        response = http.send(transport, request)

        self.assertEqual(
            http.Response(
                status_code=200,
                headers={"Content-Type": "application/json"},
                body=b"{}",
            ),
            response,
        )
        self.assertEqual([request], transport.requests)
        self.assertTrue(transport.released)


if __name__ == "__main__":
    unittest.main()
