# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Upload and download the binary content of the files over HTTP.

This module is internal to the client. The files, thumbnails, packages and
serializations can be large, so their content is streamed in both directions:

* The uploads accept only the sources which can be read again, ``bytes`` or
  a readable and seekable binary file object, so that a request can be replayed
  (for example, after a refreshed token). The content is wrapped in the multipart
  envelope as the specification requires, and streamed in chunks with
  ``Content-Length``.
* The downloads give a :py:class:`~aas_client3_2.http.Download` in a context, so
  that the connection is released when the context is exited. On an error status,
  at most :py:data:`~aas_client3_2.errors.MAX_STREAMED_ERROR_BODY_SIZE` bytes of
  the error body are read before the error is raised.
"""

import contextlib
import email.message
import io
import uuid
from typing import (
    AbstractSet,
    Final,
    IO,
    Iterator,
    List,
    Optional,
    Sequence,
    Tuple,
    Union,
)

from aas_client3_2 import errors
from aas_client3_2 import http

#: Content of an upload: the bytes themselves, or a readable and seekable file object
Content = Union[bytes, IO[bytes]]

#: Size of the chunks read from a file object
CHUNK_SIZE: Final[int] = 64 * 1024

#: Content type of the part, if the users do not give one, as in the OpenAPI
DEFAULT_CONTENT_TYPE: Final[str] = "application/octet-stream"


def new_boundary() -> str:
    """Generate a boundary of the multipart envelope which no content contains."""
    # NOTE (mristin):
    # The content is not scanned for the boundary. A random boundary of 128 bits
    # appears in a file only by an astronomically small chance.
    return "aas-client3.2-" + uuid.uuid4().hex


class _FileSource:
    """Read a seekable file object again and again from the same position."""

    def __init__(self, fid: IO[bytes]) -> None:
        """Record the start position and the size of the content of :paramref:`fid`."""
        for name in ("read", "tell", "seek"):
            if not callable(getattr(fid, name, None)):
                raise TypeError(
                    f"Expected bytes or a readable and seekable binary file object "
                    f"as the content, but the object has no method {name}(): {fid!r}"
                )

        seekable = getattr(fid, "seekable", None)
        if callable(seekable) and not seekable():
            raise ValueError(
                f"Expected a seekable binary file object as the content, so that "
                f"the upload can be sent again, but the object is not seekable: "
                f"{fid!r}; copy the content to a temporary file first, for example, "
                f"tempfile.SpooledTemporaryFile"
            )

        self.fid = fid
        self.start = fid.tell()
        self.end = fid.seek(0, io.SEEK_END)
        fid.seek(self.start)

        if self.end < self.start:
            raise ValueError(
                f"Expected the position {self.start} of the content to be at most "
                f"the size of the file {self.end}"
            )

        # NOTE (mristin):
        # We read a single byte to make sure that the object gives bytes, not
        # text, so that a file opened in text mode fails right away.
        probe = fid.read(1)
        fid.seek(self.start)
        if not isinstance(probe, bytes):
            raise TypeError(
                f"Expected a binary file object as the content, but it gives "
                f"{type(probe)}; open the file in the mode 'rb'"
            )

    @property
    def size(self) -> int:
        """Give the size of the content in bytes."""
        return self.end - self.start

    def chunks(self) -> Iterator[bytes]:
        """Read the content from the start position, and check that its size holds."""
        end = self.fid.seek(0, io.SEEK_END)
        if end != self.end:
            raise ValueError(
                f"The size of the file changed from {self.end} to {end} bytes since "
                f"the upload started; the file must not be modified during an upload"
            )

        self.fid.seek(self.start)

        remaining = self.size
        while remaining > 0:
            chunk = self.fid.read(min(CHUNK_SIZE, remaining))
            if len(chunk) == 0:
                raise ValueError(
                    f"The file ended {remaining} bytes before its recorded size; "
                    f"the file must not be modified during an upload"
                )
            remaining -= len(chunk)
            yield chunk


def _check_header_value(name: str, value: str) -> None:
    """Refuse the characters which would break the header :paramref:`name`."""
    if any(ord(character) < 0x20 or character in '"\\\x7f' for character in value):
        raise ValueError(
            f"Expected the {name} without double quotes, backslashes and control "
            f"characters, but got: {value!r}"
        )


def build_multipart(
    content: Content,
    file_name: Optional[str],
    content_type: Optional[str],
    fields: Sequence[Tuple[str, str]] = (),
) -> Tuple[str, http.StreamedBody]:
    """
    Wrap :paramref:`content` in the multipart envelope with the part ``file``.

    The file name is conveyed in the ``filename`` parameter of the
    ``Content-Disposition`` of the part, and the content type in its ``Content-Type``,
    as the OpenAPI of Part 2 specifies. The file name is sent in UTF-8 as it is
    (see RFC 7578, section 4.2).

    The :paramref:`fields` precede the file as parts of their own, in the given
    order, each as ``text/plain`` in UTF-8. An array of the OpenAPI, such as
    ``aasIds`` of the AASX packages, is a part for every item with the same name
    (RFC 7578, section 4.3).

    :param content: bytes, or a readable and seekable binary file object
    :param file_name: if set, the name of the file
    :param content_type:
        if set, the content type of the part, otherwise
        :py:data:`DEFAULT_CONTENT_TYPE`
    :param fields: names and values of the further parts
    :returns: the content type of the request with the boundary, and the body
    :raises:
        :py:class:`TypeError` if the content is neither bytes nor a binary file
        object; :py:class:`ValueError` if the content can not be read again, or if
        the file name or the content type contain characters which would break
        the envelope
    """
    if file_name is not None:
        _check_header_value("file name", file_name)

    part_content_type = (
        content_type if content_type is not None else DEFAULT_CONTENT_TYPE
    )
    _check_header_value("content type", part_content_type)

    boundary = new_boundary()

    field_parts: List[bytes] = []
    for name, value in fields:
        _check_header_value("name of the field", name)
        if f"--{boundary}" in value:
            raise ValueError(
                f"Expected the value of the field {name!r} without the boundary "
                f"of the envelope, but got: {value!r}"
            )
        field_parts.append(
            (
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="{name}"\r\n'
                f"Content-Type: text/plain; charset=utf-8\r\n"
                f"\r\n"
                f"{value}\r\n"
            ).encode()
        )

    disposition = 'form-data; name="file"'
    if file_name is not None:
        disposition += f'; filename="{file_name}"'

    preamble = (
        b"".join(field_parts)
        + (
            f"--{boundary}\r\n"
            f"Content-Disposition: {disposition}\r\n"
            f"Content-Type: {part_content_type}\r\n"
            f"\r\n"
        ).encode()
    )
    epilogue = f"\r\n--{boundary}--\r\n".encode("ascii")

    if isinstance(content, (bytes, bytearray)):
        data = bytes(content)

        def chunks_of_bytes() -> Iterator[bytes]:
            yield preamble
            if len(data) > 0:
                yield data
            yield epilogue

        body = http.StreamedBody(
            chunks=chunks_of_bytes, length=len(preamble) + len(data) + len(epilogue)
        )
    else:
        source = _FileSource(content)

        def chunks_of_file() -> Iterator[bytes]:
            yield preamble
            yield from source.chunks()
            yield epilogue

        body = http.StreamedBody(
            chunks=chunks_of_file, length=len(preamble) + source.size + len(epilogue)
        )

    return f"multipart/form-data; boundary={boundary}", body


def build_upload_request(
    method: str,
    url: str,
    content: Content,
    file_name: Optional[str],
    content_type: Optional[str],
    fields: Sequence[Tuple[str, str]] = (),
) -> http.Request:
    """
    Build a request which uploads :paramref:`content` (see :py:func:`build_multipart`).
    """
    request_content_type, body = build_multipart(
        content, file_name, content_type, fields
    )
    return http.Request(
        method=method,
        url=url,
        headers={"Accept": "application/json", "Content-Type": request_content_type},
        body=body,
    )


def build_download_request(url: str, accept: str = "*/*") -> http.Request:
    """
    Build a request which downloads the binary content at :paramref:`url`.

    By default, we accept anything, since the servers give the content type of
    the file, and the errors in JSON. Where the operation negotiates the format,
    such as the serialization, :paramref:`accept` asks for it.
    """
    return http.Request(method="GET", url=url, headers={"Accept": accept}, body=None)


def file_name_from(content_disposition: Optional[str]) -> Optional[str]:
    """
    Give the file name from the header ``Content-Disposition``, if any.

    Both ``filename`` and ``filename*`` (RFC 6266) are understood.

    >>> file_name_from('attachment; filename="manual.pdf"')
    'manual.pdf'
    >>> file_name_from("attachment; filename*=utf-8''r%C3%A9sum%C3%A9.txt")
    'résumé.txt'
    >>> print(file_name_from("attachment"))
    None
    >>> print(file_name_from(None))
    None
    """
    if content_disposition is None:
        return None

    message = email.message.Message()
    message["Content-Disposition"] = content_disposition
    file_name = message.get_filename()
    return file_name if file_name is not None and len(file_name) > 0 else None


def _content_length_from(value: Optional[str]) -> Optional[int]:
    """
    Parse the header ``Content-Length``, if any and valid.

    >>> _content_length_from("13")
    13
    >>> print(_content_length_from("thirteen"))
    None
    """
    if value is None:
        return None

    try:
        length = int(value)
    except ValueError:
        return None

    return length if length >= 0 else None


@contextlib.contextmanager
def download(
    server: http.Server, request: http.Request, expected: AbstractSet[int]
) -> Iterator[http.Download]:
    """
    Send :paramref:`request`, and give the download of the body.

    :param server: where to send the request
    :param request: request which downloads a file
    :param expected: status codes which signal success
    :yields: the download, valid only within the context
    :raises: :py:class:`~aas_client3_2.errors.HttpError` if the status code is not
        in :paramref:`expected`, after reading at most
        :py:data:`~aas_client3_2.errors.MAX_STREAMED_ERROR_BODY_SIZE` bytes of
        the error body
    """
    with server.transport.send(request) as streamed:
        if streamed.status_code not in expected:
            raise errors.error_from_streamed_response(streamed)

        yield http.Download(
            content_type=http.find_header(streamed.headers, "Content-Type"),
            content_length=_content_length_from(
                http.find_header(streamed.headers, "Content-Length")
            ),
            file_name=(
                file_name_from(
                    http.find_header(streamed.headers, "Content-Disposition")
                )
                or http.find_header(streamed.headers, "X-FileName")
                or None
            ),
            chunks=streamed.chunks,
        )
