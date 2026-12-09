# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the transport based on requests against a local server."""

import dataclasses
import http.server as http_server
import itertools
import threading
import unittest
from typing import Dict, Final, Iterator, List, Tuple, Union

import requests

from aas_client3_2 import http
from aas_client3_2 import requests_transport


@dataclasses.dataclass
class _ReceivedRequest:
    method: str
    path: str
    headers: Dict[str, str]
    body: bytes
    chunked: bool
    client_port: int


#: Size of the body of ``GET /large``; large enough to fill the socket buffers
_LARGE_SIZE: Final[int] = 64 * 1024 * 1024


class _Handler(http_server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    server: "_Server"

    def log_message(self, format: str, *args: object) -> None:
        # NOTE (mristin):
        # We do not want the server to spam the output of the tests.
        pass

    def _read_body(self) -> Tuple[bytes, bool]:
        if self.headers.get("Transfer-Encoding", "").lower() == "chunked":
            parts: List[bytes] = []
            while True:
                size = int(self.rfile.readline().split(b";")[0].strip(), 16)
                if size == 0:
                    # NOTE (mristin):
                    # We do not expect trailers, only the final empty line.
                    self.rfile.readline()
                    break

                parts.append(self.rfile.read(size))
                self.rfile.readline()

            return b"".join(parts), True

        length = int(self.headers.get("Content-Length", "0"))
        return self.rfile.read(length), False

    def _handle(self) -> None:
        body, chunked = self._read_body()
        self.server.received.append(
            _ReceivedRequest(
                method=self.command,
                path=self.path,
                headers=dict(self.headers.items()),
                body=body,
                chunked=chunked,
                client_port=self.client_address[1],
            )
        )

        if self.path == "/large":
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(_LARGE_SIZE))
            self.end_headers()

            chunk = b"x" * (1024 * 1024)
            try:
                for _ in range(_LARGE_SIZE // len(chunk)):
                    self.wfile.write(chunk)
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                self.server.large_aborted.set()
                self.close_connection = True
            return

        if self.path in ("/redirect", "/redirect-to-another-host"):
            self.send_response(302)
            self.send_header(
                "Location",
                (
                    "/something"
                    if self.path == "/redirect"
                    # NOTE (mristin):
                    # The same server, but another host for requests.
                    else f"http://localhost:{self.server.server_address[1]}/something"
                ),
            )
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        response_body = b"echo:" + body
        self.send_response(201 if self.command == "POST" else 200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("X-Custom", "some-value")
        self.send_header("Content-Length", str(len(response_body)))
        self.end_headers()
        self.wfile.write(response_body)

    do_GET = _handle  # noqa: N815
    do_POST = _handle  # noqa: N815
    do_PUT = _handle  # noqa: N815


class _Server(http_server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.received: List[_ReceivedRequest] = []
        self.large_aborted = threading.Event()


class TestRequestsTransport(unittest.TestCase):
    server: _Server
    thread: threading.Thread
    base_url: str

    @classmethod
    def setUpClass(cls) -> None:
        cls.server = _Server()
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def setUp(self) -> None:
        self.server.received.clear()
        self.server.large_aborted.clear()
        self.session = requests.Session()
        self.transport = requests_transport.RequestsTransport(
            self.session, timeout=10.0, chunk_size=1024
        )

    def tearDown(self) -> None:
        self.session.close()

    def _request(
        self,
        path: str,
        method: str = "PUT",
        body: Union[bytes, http.StreamedBody, None] = None,
    ) -> http.Request:
        return http.Request(
            method=method,
            url=self.base_url + path,
            headers={"Content-Type": "application/octet-stream"},
            body=body,
        )

    def test_send_without_body(self) -> None:
        response = http.send(self.transport, self._request("/something", method="GET"))

        self.assertEqual(200, response.status_code)
        self.assertEqual(b"echo:", response.body)
        self.assertEqual("some-value", http.find_header(response.headers, "x-custom"))

        (received,) = self.server.received
        self.assertEqual("GET", received.method)
        self.assertEqual("/something", received.path)

    def test_follows_the_redirects_by_default(self) -> None:
        response = http.send(self.transport, self._request("/redirect", method="GET"))

        self.assertEqual(200, response.status_code)
        self.assertEqual(
            ["/redirect", "/something"],
            [received.path for received in self.server.received],
        )

    def test_redirect_to_another_host_drops_the_authorization(self) -> None:
        request = dataclasses.replace(
            self._request("/redirect-to-another-host", method="GET"),
            headers={"Authorization": "Bearer secret"},
        )
        response = http.send(self.transport, request)

        self.assertEqual(200, response.status_code)
        first, redirected = self.server.received
        self.assertEqual("Bearer secret", first.headers.get("Authorization"))
        self.assertEqual("/something", redirected.path)
        self.assertNotIn("Authorization", redirected.headers)

    def test_does_not_follow_the_redirects_if_asked(self) -> None:
        request = dataclasses.replace(
            self._request("/redirect", method="GET"), follow_redirects=False
        )
        response = http.send(self.transport, request)

        self.assertEqual(302, response.status_code)
        self.assertEqual("/something", http.find_header(response.headers, "Location"))
        self.assertEqual(
            ["/redirect"], [received.path for received in self.server.received]
        )

    def test_send_bytes(self) -> None:
        response = http.send(
            self.transport, self._request("/something", method="POST", body=b"hello")
        )

        self.assertEqual(201, response.status_code)
        self.assertEqual(b"echo:hello", response.body)

        (received,) = self.server.received
        self.assertFalse(received.chunked)
        self.assertEqual("5", received.headers["Content-Length"])
        self.assertEqual("application/octet-stream", received.headers["Content-Type"])

    def test_streamed_body_is_sent_with_content_length(self) -> None:
        chunks = [b"a" * 1000, b"b" * 2000, b"c" * 3]
        body = http.StreamedBody(
            chunks=lambda: iter(chunks), length=sum(len(chunk) for chunk in chunks)
        )

        response = http.send(self.transport, self._request("/upload", body=body))
        self.assertEqual(200, response.status_code)

        (received,) = self.server.received
        self.assertFalse(received.chunked)
        self.assertNotIn("Transfer-Encoding", received.headers)
        self.assertEqual(str(body.length), received.headers["Content-Length"])
        self.assertEqual(b"".join(chunks), received.body)

    def test_empty_body_is_not_chunked(self) -> None:
        response = http.send(self.transport, self._request("/upload", body=b""))
        self.assertEqual(200, response.status_code)

        (received,) = self.server.received
        self.assertFalse(received.chunked)
        self.assertNotIn("Transfer-Encoding", received.headers)
        self.assertEqual(b"", received.body)

    def test_replayed_upload_sends_the_same_bytes(self) -> None:
        iterations = itertools.count()

        def chunks() -> Iterator[bytes]:
            next(iterations)
            yield b"first-"
            yield b"second"

        body = http.StreamedBody(chunks=chunks, length=len(b"first-second"))
        request = self._request("/upload", body=body)

        http.send(self.transport, request)
        with self.transport.send(request) as streamed:
            self.assertEqual(200, streamed.status_code)

        self.assertEqual(2, next(iterations))
        self.assertEqual(2, len(self.server.received))
        for received in self.server.received:
            self.assertFalse(received.chunked)
            self.assertEqual(b"first-second", received.body)

    def test_download_arrives_in_chunks(self) -> None:
        payload = bytes(range(256)) * 40
        with self.transport.send(
            self._request("/something", method="POST", body=payload)
        ) as streamed:
            self.assertEqual(201, streamed.status_code)
            self.assertEqual(
                "some-value", http.find_header(streamed.headers, "X-CUSTOM")
            )
            chunks = list(streamed.chunks)

        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(chunk) <= 1024 for chunk in chunks))
        self.assertEqual(b"echo:" + payload, b"".join(chunks))

    def test_connection_is_reused_after_reading_the_whole_body(self) -> None:
        # NOTE (mristin):
        # The transport always streams, so we check that a completely read
        # response returns the connection to the pool instead of closing it.
        for _ in range(3):
            response = http.send(
                self.transport, self._request("/something", method="GET")
            )
            self.assertEqual(200, response.status_code)

        ports = {received.client_port for received in self.server.received}
        self.assertEqual(1, len(ports))

    def test_abandoned_download_releases_the_connection(self) -> None:
        with self.transport.send(self._request("/large", method="GET")) as streamed:
            first = next(streamed.chunks)
            self.assertEqual(b"x" * 1024, first)

        # NOTE (mristin):
        # The server can only notice the release if the client closed
        # the connection instead of reading the rest of the body.
        self.assertTrue(self.server.large_aborted.wait(timeout=10.0))

        # NOTE (mristin):
        # The session must still work after the abandoned download.
        response = http.send(self.transport, self._request("/something", method="GET"))
        self.assertEqual(200, response.status_code)


if __name__ == "__main__":
    unittest.main()
