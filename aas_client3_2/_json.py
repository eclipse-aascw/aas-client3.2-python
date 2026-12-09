# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Serialize the bodies of the requests and parse the bodies of the responses in JSON.

This module is internal to the client. The API modules use it to build and parse
their requests and responses.
"""

import collections.abc
import json
from typing import Callable, Final, List, Optional, TypeVar

import aas_core3_2.common as aas_common
import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

from aas_client3_2 import errors
from aas_client3_2 import http
from aas_client3_2 import query_results

#: Content type of the JSON payloads
CONTENT_TYPE: Final[str] = "application/json"

T = TypeVar("T")


def dump(jsonable: aas_jsonization.Jsonable) -> bytes:
    """Dump :paramref:`jsonable` to JSON encoded in UTF-8."""
    return json.dumps(jsonable, ensure_ascii=False).encode("utf-8")


def serialize(instance: aas_types.Class) -> bytes:
    """
    Serialize :paramref:`instance` to JSON encoded in UTF-8.

    :param instance: instance to be serialized
    :returns: the serialized instance
    """
    return dump(aas_jsonization.to_jsonable(instance))


def build_raw_request(method: str, url: str, body: Optional[bytes]) -> http.Request:
    """
    Build a request which accepts JSON, and sends the JSON :paramref:`body`, if given.

    :param method: HTTP method in upper case
    :param url: complete URL including the encoded query
    :param body: JSON encoded in UTF-8 to be sent as the body, if any
    :returns: the request
    """
    if body is None:
        return http.Request(
            method=method, url=url, headers={"Accept": CONTENT_TYPE}, body=None
        )

    return http.Request(
        method=method,
        url=url,
        headers={"Accept": CONTENT_TYPE, "Content-Type": CONTENT_TYPE},
        body=body,
    )


def build_request(
    method: str, url: str, body: Optional[aas_types.Class] = None
) -> http.Request:
    """
    Build a request which accepts JSON, and sends :paramref:`body` as JSON, if given.

    :param method: HTTP method in upper case
    :param url: complete URL including the encoded query
    :param body: instance to be sent as the body, if any
    :returns: the request
    """
    return build_raw_request(method, url, serialize(body) if body is not None else None)


def parse(
    response: http.Response,
    from_jsonable: Callable[[aas_jsonization.Jsonable], T],
    adapt: Optional[Callable[[aas_jsonization.MutableJsonable], None]] = None,
) -> T:
    """
    Parse the body of :paramref:`response` as JSON with :paramref:`from_jsonable`.

    The ``Content-Type`` of the response must be JSON, as the specification
    requires; we do not guess the format of a body from its content.

    :param response: response with a JSON body
    :param from_jsonable: de-serialize the instance from the parsed JSON
    :param adapt:
        if set, adapt the parsed JSON in place before it is de-serialized
    :returns: the de-serialized instance
    :raises: :py:class:`~aas_client3_2.errors.UnexpectedResponse` if the content
        type is not JSON, or the body is not valid JSON, or not a valid instance
    """
    if not http.has_media_type(response.headers, CONTENT_TYPE):
        exception = ValueError(
            f"Expected the Content-Type {CONTENT_TYPE}, but got: "
            f"{http.find_header(response.headers, 'Content-Type')!r}"
        )
        raise errors.UnexpectedResponse(response, exception)

    try:
        # NOTE (mristin):
        # The parsed JSON is freshly made of dicts and lists, so it is mutable.
        jsonable: aas_jsonization.MutableJsonable = json.loads(response.body)
        if adapt is not None:
            adapt(jsonable)
        return from_jsonable(jsonable)
    except (ValueError, aas_jsonization.DeserializationException) as exception:
        raise errors.UnexpectedResponse(response, exception) from exception


def adapt_page(jsonable: aas_jsonization.MutableJsonable) -> None:
    """
    Remove from a parsed paged result, in place, all the properties but
    ``paging_metadata`` and ``result``, and all the properties of its paging
    metadata but ``cursor``.

    Part 2 allows the servers to add properties of their own, such as
    ``totalCount`` in the paging metadata, but aas-core3.2 refuses every property
    which it does not know. Everything which is not a page is left as it is, so that
    the de-serialization reports it; this includes a body without ``result``, such
    as one with a misspelled ``results``, which would otherwise give an empty page.
    """
    if not isinstance(jsonable, collections.abc.MutableMapping):
        return

    if "result" in jsonable:
        for key in list(jsonable):
            if key not in ("paging_metadata", "result"):
                del jsonable[key]

    paging_metadata = jsonable.get("paging_metadata", None)
    if isinstance(paging_metadata, collections.abc.MutableMapping):
        for key in list(paging_metadata):
            if key != "cursor":
                del paging_metadata[key]


def adapt_element_value_page(jsonable: aas_jsonization.MutableJsonable) -> None:
    """
    Adapt in place a parsed page of the ValueOnly serializations of submodel
    elements, after :py:func:`adapt_page`.

    The prose of Part 2 and the Eclipse BaSyx components give the result as an array
    of JSON objects with a single key, the ID-short of the element, which
    aas-core3.2 expects. The OpenAPI gives it as a single JSON object keyed by the
    ID-shorts instead; we turn such an object into the array, in the order of its
    keys in the body, which :py:func:`json.loads` keeps.
    """
    if not isinstance(jsonable, collections.abc.MutableMapping):
        return

    adapt_page(jsonable)

    result = jsonable.get("result", None)
    if isinstance(result, collections.abc.Mapping):
        jsonable["result"] = [{key: value} for key, value in result.items()]


def parse_page(
    response: http.Response,
    from_jsonable: Callable[[aas_jsonization.Jsonable], T],
) -> T:
    """
    Parse a paged result (see :py:func:`parse`), ignoring the properties which the
    server adds (see :py:func:`adapt_page`).
    """
    return parse(response, from_jsonable, adapt_page)


def path_items_from_jsonable(jsonable: aas_jsonization.Jsonable) -> List[str]:
    """
    De-serialize a bare JSON array of ID-short paths.

    aas-core3.2 de-serializes only the pages of the paths
    (:py:class:`aas_core3_2.types.GetPathItemsResult`), so we parse the bare arrays
    of the operations ``$path`` here. As everywhere else in the client, we only
    check the structure, and do not verify the paths.

    :param jsonable: parsed JSON
    :returns: the paths
    :raises:
        :py:class:`aas_core3_2.jsonization.DeserializationException` if
        :paramref:`jsonable` is not an array of strings
    """
    array_like = aas_common.try_to_cast_to_array_like(jsonable)
    if array_like is None:
        raise aas_jsonization.DeserializationException(
            f"Expected a JSON array of paths, but got {type(jsonable)}"
        )

    paths: List[str] = []
    for i, item in enumerate(array_like):
        if not isinstance(item, str):
            raise aas_jsonization.DeserializationException(
                f"Expected the path at index {i} to be a string, but got {type(item)}"
            )
        paths.append(item)

    return paths


def ids_result_from_jsonable(
    jsonable: aas_jsonization.Jsonable,
) -> query_results.IdsResult:
    """
    De-serialize a page of the identifiers; parse it with :py:func:`parse_page`,
    which drops the properties of the servers.

    aas-core3.2 does not formalize the pages of bare identifiers, which the queries
    with ``"$select": "id"`` and the Discovery API give, so we parse them here.

    As everywhere else in the client, we only check the structure, and do not
    verify the identifiers.

    :param jsonable: parsed JSON
    :returns: the page
    :raises:
        :py:class:`aas_core3_2.jsonization.DeserializationException` if
        :paramref:`jsonable` is not a page of strings
    """
    if not isinstance(jsonable, collections.abc.Mapping):
        raise aas_jsonization.DeserializationException(
            f"Expected a JSON object as the page, but got {type(jsonable)}"
        )

    # NOTE (mristin):
    # As aas-core3.2 does, we refuse the properties which we do not know.
    # :py:func:`adapt_page` leaves them only in a body without ``result``, such as
    # one with a misspelled ``results``, which would otherwise give an empty page.
    for key in jsonable:
        if key not in ("paging_metadata", "result"):
            raise aas_jsonization.DeserializationException(
                f"Unexpected property {key!r} in the page"
            )

    if "paging_metadata" not in jsonable:
        raise aas_jsonization.DeserializationException(
            "The required property 'paging_metadata' is missing"
        )

    paging_metadata = aas_jsonization.paging_metadata_from_jsonable(
        jsonable["paging_metadata"]
    )

    result: Optional[List[str]] = None
    if "result" in jsonable:
        items = aas_common.try_to_cast_to_array_like(jsonable["result"])
        if items is None:
            raise aas_jsonization.DeserializationException(
                f"Expected the result to be a JSON array, "
                f"but got {type(jsonable['result'])}"
            )

        result = []
        for i, item in enumerate(items):
            if not isinstance(item, str):
                raise aas_jsonization.DeserializationException(
                    f"Expected the identifier at index {i} to be a string, "
                    f"but got {type(item)}"
                )
            result.append(item)

    return query_results.IdsResult(paging_metadata=paging_metadata, result=result)
