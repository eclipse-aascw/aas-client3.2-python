# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Send a request whose connection drops in the middle of the body.

The transports of the client send a request completely or not at all, so we open
a connection of our own. We announce the whole body in ``Content-Length``, send only
a part of it, and close the connection, as a client does which crashes or loses its
network during an upload.
"""

import http.client
import time
import urllib.parse
from typing import Mapping, Optional

from aas_client3_2 import http as aas_http


def _body_of(request: aas_http.Request) -> bytes:
    if request.body is None:
        return b""

    if isinstance(request.body, bytes):
        return request.body

    return b"".join(request.body)


def send_cut(
    request: aas_http.Request,
    fraction: float,
    headers: Optional[Mapping[str, str]] = None,
    settle: float = 0.5,
    timeout: float = 30.0,
) -> None:
    """
    Send :paramref:`request`, but drop the connection after a part of the body.

    :param request: request as built by the client
    :param fraction:
        part of the body which is sent before the connection is dropped, between
        0 (only the headers) and 1 (the whole body, but the response is never read)
    :param headers:
        additional headers, such as ``Authorization``, since the request bypasses
        the transport which would add them otherwise
    :param settle:
        seconds to wait after the connection is dropped, so that the server
        notices it before the state is read again
    :param timeout: seconds to wait for the connection
    """
    if not 0.0 <= fraction <= 1.0:
        raise ValueError(f"Expected the fraction in [0, 1], but got {fraction}")

    url = urllib.parse.urlsplit(request.url)
    connection: http.client.HTTPConnection
    if url.scheme == "https":
        connection = http.client.HTTPSConnection(url.netloc, timeout=timeout)
    elif url.scheme == "http":
        connection = http.client.HTTPConnection(url.netloc, timeout=timeout)
    else:
        raise ValueError(f"Expected an HTTP or HTTPS URL, but got {request.url!r}")

    body = _body_of(request)
    target = url.path + (f"?{url.query}" if len(url.query) > 0 else "")

    try:
        connection.putrequest(request.method, target, skip_accept_encoding=True)
        all_headers = dict(request.headers)
        all_headers.update(headers or {})
        for name, value in all_headers.items():
            if name.lower() != "content-length":
                connection.putheader(name, value)
        connection.putheader("Content-Length", str(len(body)))
        connection.endheaders()

        connection.send(body[: int(len(body) * fraction)])
    finally:
        connection.close()

    time.sleep(settle)
