# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the uploads and downloads of the binary content of the files."""

import contextlib
import io
import tempfile
import unittest
import unittest.mock
from typing import ContextManager, Final, IO, Iterator, List, Mapping, Optional

from aas_client3_2 import _files
from aas_client3_2 import errors
from aas_client3_2 import http

_BOUNDARY: Final[str] = "boundary"


def _envelope(content: bytes, disposition: bytes, content_type: bytes) -> bytes:
    return (
        b"--boundary\r\nContent-Disposition: "
        + disposition
        + b"\r\nContent-Type: "
        + content_type
        + b"\r\n\r\n"
        + content
        + b"\r\n--boundary--\r\n"
    )


def _body(
    content: _files.Content,
    file_name: Optional[str] = "manual.pdf",
    content_type: Optional[str] = "application/pdf",
) -> http.StreamedBody:
    with unittest.mock.patch.object(_files, "new_boundary", return_value=_BOUNDARY):
        request_content_type, body = _files.build_multipart(
            content, file_name, content_type
        )

    assert request_content_type == "multipart/form-data; boundary=boundary"
    return body


class TestUpload(unittest.TestCase):
    def test_bytes(self) -> None:
        body = _body(b"%PDF")
        expected = _envelope(
            b"%PDF",
            b'form-data; name="file"; filename="manual.pdf"',
            b"application/pdf",
        )
        self.assertEqual(expected, b"".join(body))
        self.assertEqual(len(expected), len(body))

    def test_empty_bytes(self) -> None:
        body = _body(b"")
        self.assertEqual(len(b"".join(body)), len(body))

    def test_defaults(self) -> None:
        body = _body(b"x", file_name=None, content_type=None)
        self.assertEqual(
            _envelope(b"x", b'form-data; name="file"', b"application/octet-stream"),
            b"".join(body),
        )

    def test_non_ascii_file_name_in_utf_8(self) -> None:
        body = _body(b"x", file_name="résumé.txt")
        self.assertIn('filename="résumé.txt"'.encode(), b"".join(body))

    def test_file_from_its_current_position(self) -> None:
        fid = io.BytesIO(b"skip-content")
        fid.seek(len(b"skip-"))

        body = _body(fid)

        # NOTE (mristin):
        # Every iteration starts again from the recorded position.
        for _ in range(2):
            got = b"".join(body)
            self.assertTrue(got.endswith(b"content\r\n--boundary--\r\n"), got)
            self.assertNotIn(b"skip", got)
            self.assertEqual(len(got), len(body))

    def test_file_larger_than_a_chunk(self) -> None:
        content = bytes(range(256)) * (2 * _files.CHUNK_SIZE // 256 + 1)
        body = _body(io.BytesIO(content))
        self.assertIn(content, b"".join(body))

    def test_spooled_temporary_file(self) -> None:
        with tempfile.SpooledTemporaryFile(max_size=4) as fid:
            fid.write(b"spooled content")
            fid.seek(0)
            self.assertIn(b"spooled content", b"".join(_body(fid)))

    def test_file_which_grew(self) -> None:
        fid = io.BytesIO(b"content")
        body = _body(fid)
        fid.seek(0, io.SEEK_END)
        fid.write(b" and more")

        with self.assertRaises(ValueError) as context:
            b"".join(body)
        self.assertIn("size of the file changed", str(context.exception))

    def test_file_which_ended_early(self) -> None:
        class Truncated(io.BytesIO):
            def read(self, size: Optional[int] = -1) -> bytes:
                return b""

        with self.assertRaises(ValueError) as context:
            b"".join(_body(Truncated(b"content")))
        self.assertIn("ended", str(context.exception))

    def test_not_seekable(self) -> None:
        class Pipe(io.BytesIO):
            def seekable(self) -> bool:
                return False

        with self.assertRaises(ValueError) as context:
            _body(Pipe(b"content"))
        self.assertIn("not seekable", str(context.exception))

    def test_without_read(self) -> None:
        with self.assertRaises(TypeError):
            _body(object())  # type: ignore[arg-type]

    def test_text_file(self) -> None:
        with self.assertRaises(TypeError) as context:
            _body(io.StringIO("text"))  # type: ignore[arg-type]
        self.assertIn("binary", str(context.exception))

    def test_file_name_which_breaks_the_envelope(self) -> None:
        for file_name in ['a"b.txt', "a\\b.txt", "a\r\nContent-Type: x"]:
            with self.subTest(file_name=file_name), self.assertRaises(ValueError):
                _body(b"x", file_name=file_name)

    def test_content_type_which_breaks_the_envelope(self) -> None:
        with self.assertRaises(ValueError):
            _body(b"x", content_type="text/plain\r\nX-Injected: 1")


class _Transport:
    def __init__(
        self, status_code: int, headers: Mapping[str, str], chunks: List[bytes]
    ) -> None:
        self.status_code = status_code
        self.headers = headers
        self.chunks = chunks
        self.read = 0
        self.released = False

    def _iterate(self) -> Iterator[bytes]:
        for chunk in self.chunks:
            self.read += len(chunk)
            yield chunk

    @contextlib.contextmanager
    def send(self, request: http.Request) -> Iterator[http.StreamedResponse]:
        try:
            yield http.StreamedResponse(
                status_code=self.status_code,
                headers=self.headers,
                chunks=self._iterate(),
            )
        finally:
            self.released = True


def _download(transport: _Transport) -> ContextManager[http.Download]:
    return _files.download(
        http.Server(transport=transport, base_url="https://example.com"),
        _files.build_download_request("https://example.com/file"),
        {200},
    )


class TestDownload(unittest.TestCase):
    def test_headers_and_content(self) -> None:
        transport = _Transport(
            200,
            {
                "content-type": "application/pdf",
                "Content-Length": "6",
                "Content-Disposition": 'attachment; filename="manual.pdf"',
            },
            [b"ab", b"", b"cdef"],
        )
        with _download(transport) as download:
            self.assertEqual("application/pdf", download.content_type)
            self.assertEqual(6, download.content_length)
            self.assertEqual("manual.pdf", download.file_name)

            destination = io.BytesIO()
            self.assertEqual(6, download.write_to(destination))
            self.assertEqual(b"abcdef", destination.getvalue())

            with self.assertRaises(RuntimeError):
                download.iter_chunks()

        self.assertTrue(transport.released)

    def test_without_headers(self) -> None:
        with _download(_Transport(200, {}, [b"x"])) as download:
            self.assertIsNone(download.content_type)
            self.assertIsNone(download.content_length)
            self.assertIsNone(download.file_name)
            self.assertEqual([b"x"], list(download.iter_chunks()))

    def test_file_name_from_x_file_name(self) -> None:
        # NOTE (mristin):
        # Part 2 gives the file name of an AASX package in X-FileName;
        # Content-Disposition takes precedence.
        for headers, expected in [
            ({"X-FileName": "package.aasx"}, "package.aasx"),
            (
                {"Content-Disposition": "attachment", "x-filename": "package.aasx"},
                "package.aasx",
            ),
            (
                {
                    "Content-Disposition": "attachment; filename=a.aasx",
                    "X-FileName": "b.aasx",
                },
                "a.aasx",
            ),
            ({"X-FileName": ""}, None),
        ]:
            with (
                self.subTest(headers=headers),
                _download(_Transport(200, headers, [b"x"])) as download,
            ):
                self.assertEqual(expected, download.file_name)

    def test_released_without_reading(self) -> None:
        transport = _Transport(200, {}, [b"x"] * 10)
        with _download(transport):
            pass
        self.assertTrue(transport.released)
        self.assertEqual(0, transport.read)

    def test_error_reads_at_most_the_limit(self) -> None:
        chunk = b"x" * 1024
        count = errors.MAX_STREAMED_ERROR_BODY_SIZE // len(chunk) + 100
        transport = _Transport(404, {}, [chunk] * count)

        with self.assertRaises(errors.NotFound), _download(transport):
            self.fail("No download is expected on an error")

        self.assertTrue(transport.released)
        self.assertLess(transport.read, len(chunk) * count)

    def test_destination_is_any_binary_file(self) -> None:
        with tempfile.TemporaryFile() as fid:
            destination: IO[bytes] = fid
            with _download(_Transport(200, {}, [b"abc"])) as download:
                download.write_to(destination)
            destination.seek(0)
            self.assertEqual(b"abc", destination.read())


if __name__ == "__main__":
    unittest.main()
