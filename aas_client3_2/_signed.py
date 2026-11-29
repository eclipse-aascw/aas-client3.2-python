# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Request and parse the signed identifiables of the operations ``$signed``.

This module is internal to the client. The server gives an AAS, a submodel or
a concept description as a JSON Web Signature (JWS, RFC 7515) in the compact
serialization, with the JSON of the identifiable as the payload. The client gives
the JWS as it is, without verifying it, since a verification is only worth
something against the certificates which the users trust; the users verify it with
a JWS library and their certificates.
"""

from typing import Final
import re

from aas_client3_2 import errors
from aas_client3_2 import http

#: Media type of the JWS in the OpenAPI
CONTENT_TYPE: Final[str] = "text/plain"

#: Compact serialization: three base64url segments, the signature may not be empty
_COMPACT_RE: Final[re.Pattern[str]] = re.compile(
    r"^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]*\.[A-Za-z0-9_-]+$"
)


def build_request(url: str) -> http.Request:
    """Build the request which gets the JWS at :paramref:`url`."""
    return http.Request(
        method="GET", url=url, headers={"Accept": CONTENT_TYPE}, body=None
    )


def jws_from_text(text: str) -> str:
    """
    Take the JWS from :paramref:`text` of the body.

    :param text: body of the response, decoded
    :returns: the JWS in the compact serialization
    :raises: :py:class:`ValueError` if :paramref:`text` is not a JWS
    """
    # NOTE (mristin):
    # The OpenAPI gives the JWS as text/plain. We deliberately do not accept it as
    # a JSON string in double quotes (as Eclipse BaSyx Go up to v1.1.2 sent it),
    # since the JWS libraries of the users would not accept it either.
    jws = text.strip()

    if _COMPACT_RE.match(jws) is None:
        raise ValueError(
            f"Expected a JWS in the compact serialization, three base64url "
            f"segments separated by dots, but got: {jws[:64]!r}"
        )

    return jws


def parse(response: http.Response) -> str:
    """
    Parse the JWS in the body of :paramref:`response`.

    :param response: response of the server
    :returns: the JWS in the compact serialization
    :raises: :py:class:`~aas_client3_2.errors.HttpError` if the status is not 200;
        :py:class:`~aas_client3_2.errors.UnexpectedResponse` if the content type
        is not ``text/plain``, or the body is not a JWS in the compact serialization
    """
    errors.raise_for_unexpected_status(response, {200})

    if not http.has_media_type(response.headers, CONTENT_TYPE):
        exception = ValueError(
            f"Expected the Content-Type {CONTENT_TYPE}, but got: "
            f"{http.find_header(response.headers, 'Content-Type')!r}"
        )
        raise errors.UnexpectedResponse(response, exception)

    try:
        return jws_from_text(response.body.decode("utf-8"))
    except ValueError as exception:
        raise errors.UnexpectedResponse(response, exception) from exception
