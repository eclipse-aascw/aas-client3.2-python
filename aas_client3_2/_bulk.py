# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Build the requests of the bulk operations of the registries, and parse their acceptance.

This module is internal to the client, and shared by the registries:

* A bulk request sends a JSON array of at least one item: the descriptors to be
  created or replaced, or the identifiers of the descriptors to be deleted.
* The server accepts it with 202, and the header ``Location`` points to the status
  endpoint ``/bulk/status/{handleId}``. As for the invocations of operations,
  the handle is the last segment of that path, taken as the server gives it.

The status and the result of a bulk operation are in :py:mod:`aas_client3_2.async_bulk`.
"""

from typing import Final, Sequence, Union

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

from aas_client3_2 import _invocation
from aas_client3_2 import _json
from aas_client3_2 import http

#: Path segment of the status endpoint, followed by the handle
STATUS_SEGMENT: Final[str] = "/bulk/status/"

#: Path segment of the result endpoint, followed by the handle
RESULT_SEGMENT: Final[str] = "/bulk/result/"

Descriptor = Union[
    aas_types.AssetAdministrationShellDescriptor, aas_types.SubmodelDescriptor
]


def build_descriptors_request(
    method: str, url: str, descriptors: Sequence[Descriptor]
) -> http.Request:
    """
    Build the bulk request which sends :paramref:`descriptors` as a JSON array.

    :raises: :py:class:`ValueError` if :paramref:`descriptors` is empty, since
        the OpenAPI requires at least one item
    """
    if len(descriptors) == 0:
        raise ValueError(
            "Expected at least one descriptor in a bulk request, but got none"
        )

    return _json.build_raw_request(
        method,
        url,
        _json.dump(
            [aas_jsonization.to_jsonable(descriptor) for descriptor in descriptors]
        ),
    )


def build_identifiers_request(url: str, identifiers: Sequence[str]) -> http.Request:
    """
    Build the bulk request which deletes the descriptors with :paramref:`identifiers`.

    The identifiers are sent as they are, as a JSON array of strings, not encoded in
    base64url, since they are in the body, not in the path.

    :raises: :py:class:`ValueError` if :paramref:`identifiers` is empty, since
        the OpenAPI requires at least one item
    """
    if len(identifiers) == 0:
        raise ValueError(
            "Expected at least one identifier in a bulk request, but got none"
        )

    return _json.build_raw_request("DELETE", url, _json.dump(list(identifiers)))


def parse_accepted(response: http.Response) -> aas_types.OperationHandle:
    """
    Parse the acceptance of a bulk request.

    :param response: response of the server
    :returns: the handle to query the status and the result with
    :raises: :py:class:`~aas_client3_2.errors.HttpError` if the status is not 202;
        :py:class:`~aas_client3_2.errors.UnexpectedResponse` if the header
        ``Location`` is missing or does not lead to the status endpoint
    """
    return _invocation.parse_accepted(response, STATUS_SEGMENT)
