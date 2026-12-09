# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Handle the asynchronous invocation of operations over HTTP.

This module is internal to the client, so that the APIs which invoke operations
share the handling of the asynchronous invocations:

* An asynchronous invocation is accepted with 202, and the header ``Location``
  points to the status endpoint ``.../operation-status/{handleId}``. The handle is
  the last segment of that path, taken as the server gives it.
* The status endpoint gives a ``BaseOperationResult`` while the operation runs,
  and redirects with 302 to the result once it is finished. Most transports follow
  the redirect themselves, so that the client sees the result instead. If not,
  the client follows it, but only to the origin of the server.
"""

import urllib.parse
from typing import Final, Mapping, Optional, Tuple, Union

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

from aas_client3_2 import _json
from aas_client3_2 import errors
from aas_client3_2 import http

#: Path segment of the status endpoint, followed by the handle
STATUS_SEGMENT: Final[str] = "/operation-status/"


def handle_from_location(location: str, status_segment: str = STATUS_SEGMENT) -> str:
    """
    Take the handle from :paramref:`location` of an accepted invocation.

    The handle stays as the server gives it, since the client sends it back as it
    is (see :py:func:`encode_handle_id`).

    :param location: value of the header ``Location``
    :param status_segment:
        path segment of the status endpoint which precedes the handle, such as
        ``/operation-status/`` or ``/bulk/status/``
    :returns: the handle, URL-decoded
    :raises: :py:class:`ValueError` if :paramref:`location` does not end with
        :paramref:`status_segment` followed by the handle, or if the handle is
        ``"."`` or ``".."``, which the client could not send back

    Part 2 defines the status of an invocation only at
    ``.../operation-status/{handleId}``, also for a ValueOnly invocation, but
    some servers give the location of the status of a ValueOnly invocation with
    ``/$value`` appended. We accept such a location of an invocation, and take the
    handle from the segment before ``/$value``; the testing client reports it.
    """
    path = urllib.parse.urlsplit(location).path
    if status_segment == STATUS_SEGMENT:
        path = path.removesuffix("/$value")
    index = path.rfind(status_segment)
    segment = path[index + len(status_segment) :] if index >= 0 else ""

    if len(segment) == 0 or "/" in segment:
        raise ValueError(
            f"Expected the location of the status to end with "
            f"{status_segment}{{handleId}}, but got: {location!r}"
        )

    handle_id = urllib.parse.unquote(segment)
    if not http.is_single_segment(handle_id):
        raise ValueError(
            f"Expected the handle in the location of the status to be a single "
            f"path segment, but got: {location!r}"
        )

    return handle_id


def encode_handle_id(handle_id: str) -> str:
    """
    Encode :paramref:`handle_id` as a path segment.

    The OpenAPI describes the handle in the path as "UTF8-BASE64-URL-encoded". We do
    not encode it again in base64url, since the client never makes up a handle.
    It only sends back the handle from the ``Location`` of the server, which is
    already in the form the server expects in the path.

    :raises: :py:class:`ValueError` if :paramref:`handle_id` is ``""``, ``"."`` or
        ``".."`` (see :py:func:`aas_client3_2.http.encode_path_segment`)
    """
    return http.encode_path_segment(handle_id, "handle")


def parse_accepted(
    response: http.Response, status_segment: str = STATUS_SEGMENT
) -> aas_types.OperationHandle:
    """
    Parse the response of an asynchronous invocation.

    :param response: response of the server
    :param status_segment:
        path segment of the status endpoint in the location, followed by the handle
    :returns: the handle to query the status and the result with
    :raises: :py:class:`~aas_client3_2.errors.HttpError` if the status is not 202;
        :py:class:`~aas_client3_2.errors.UnexpectedResponse` if the header
        ``Location`` is missing or does not lead to a status endpoint
    """
    errors.raise_for_unexpected_status(response, {202})

    location = http.find_header(response.headers, "Location")
    if location is None:
        exception = ValueError(
            "Expected the header Location with the status endpoint, but got none"
        )
        raise errors.UnexpectedResponse(response, exception)

    try:
        handle_id = handle_from_location(location, status_segment)
    except ValueError as exception:
        raise errors.UnexpectedResponse(response, exception) from exception

    return aas_types.OperationHandle(handle_id=handle_id)


def base_of(result: aas_types.OperationResult) -> aas_types.BaseOperationResult:
    """Strip the arguments from :paramref:`result`."""
    return aas_types.BaseOperationResult(
        execution_state=result.execution_state,
        messages=result.messages,
        success=result.success,
    )


def parse_status(response: http.Response) -> Union[aas_types.BaseOperationResult, str]:
    """
    Parse the response of the status endpoint.

    :param response: response of the server
    :returns:
        the status, or the location of the result, if the server redirects to it and
        the transport did not follow the redirect
    :raises: :py:class:`~aas_client3_2.errors.HttpError` if the status is neither
        200 nor 302; :py:class:`~aas_client3_2.errors.UnexpectedResponse` if
        the body is not a valid status, or a redirect has no location
    """
    errors.raise_for_unexpected_status(response, {200, 302})

    if response.status_code == 302:
        location = http.find_header(response.headers, "Location")
        if location is None:
            exception = ValueError(
                "Expected the header Location with the result in the redirect, "
                "but got none"
            )
            raise errors.UnexpectedResponse(response, exception)
        return location

    # NOTE (mristin):
    # If the transport followed the redirect, the body is the whole result with
    # the arguments, which a BaseOperationResult would refuse. A status without
    # the arguments is also a valid OperationResult, so we parse both as one.
    return base_of(
        _json.parse(response, aas_jsonization.operation_result_from_jsonable)
    )


_DEFAULT_PORTS: Final[Mapping[str, int]] = {"http": 80, "https": 443}


def _origin(url: str) -> Tuple[str, Optional[str], Optional[int]]:
    parts = urllib.parse.urlsplit(url)
    scheme = parts.scheme.lower()
    port = parts.port if parts.port is not None else _DEFAULT_PORTS.get(scheme)
    return scheme, parts.hostname, port


def resolve_result_url(base_url: str, status_url: str, location: str) -> str:
    """
    Resolve :paramref:`location` of the result, and check that it stays at the server.

    The client sends the same headers, including any credentials, to the result as
    to the status. Hence it does not follow a redirect to another origin.

    :param base_url: base URL of the server
    :param status_url: URL of the status endpoint, against which to resolve
    :param location: value of the header ``Location``
    :returns: the absolute URL of the result
    :raises: :py:class:`ValueError` if the result is at another origin than
        :paramref:`base_url`
    """
    url = urllib.parse.urljoin(status_url, location)

    # NOTE (mristin):
    # urlsplit and the HTTP libraries read the host of an authority with
    # a backslash differently: requests sends "http://other.example\\@localhost/"
    # to other.example, while urlsplit gives localhost.
    if "\\" in urllib.parse.urlsplit(url).netloc or _origin(url) != _origin(base_url):
        raise ValueError(
            f"Expected the result at the origin of the server {base_url!r}, "
            f"but the server redirects to: {url!r}"
        )

    return url


def build_follow_request(url: str) -> http.Request:
    """Build the request which fetches the result at :paramref:`url`."""
    return _json.build_request("GET", url)


def parse_followed(response: http.Response) -> aas_types.BaseOperationResult:
    """Parse the result fetched by the request of :py:func:`build_follow_request`."""
    errors.raise_for_unexpected_status(response, {200})
    return base_of(
        _json.parse(response, aas_jsonization.operation_result_from_jsonable)
    )
