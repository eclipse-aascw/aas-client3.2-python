# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Send the queries in the AAS Query Language, and parse their results.

This module is internal to the client. The query is
a :py:class:`aas_core3_2.types.Query` sent as the JSON body of a ``POST``, and
the result is a page of either the full objects or their identifiers, depending on
``"$select": "id"`` in the query. Each operation is therefore implemented by two
functions, one for each kind of the result, so that the result is typed.
The functions refuse a query which selects the other kind.
"""

import collections.abc
from typing import Callable, Final, Optional

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

from aas_client3_2 import _json
from aas_client3_2 import _query
from aas_client3_2 import http

#: Result type in the paging metadata of the pages of the identifiers
IDS_RESULT_TYPE: Final[str] = "Identifier"


def build_request(
    base_url: str,
    path: str,
    query: aas_types.Query,
    limit: Optional[int],
    cursor: Optional[str],
) -> http.Request:
    """
    Build the request which sends :paramref:`query` to :paramref:`path`.

    :raises: :py:class:`ValueError` if :paramref:`query` can not be serialized to
        JSON, *e.g.*, because a number literal is not finite
    """
    try:
        body = _json.serialize(query)
    except aas_jsonization.SerializationException as exception:
        raise ValueError(
            f"The query can not be serialized to JSON: {exception}"
        ) from exception

    return _json.build_raw_request(
        "POST", http.build_url(base_url, path, _query.page(limit, cursor)), body
    )


def check_selects_objects(query: aas_types.Query, ids_function: str) -> None:
    """
    Check that :paramref:`query` selects the full objects.

    :param query: query to be sent
    :param ids_function: name of the function which gives the identifiers instead
    :raises: :py:class:`ValueError` if :paramref:`query` selects the identifiers
    """
    if query.select is not None:
        raise ValueError(
            f"Expected a query without $select, since it gives the full objects, "
            f"but got $select {query.select.value!r}; use {ids_function} instead"
        )


def check_selects_ids(query: aas_types.Query, objects_function: str) -> None:
    """
    Check that :paramref:`query` selects the identifiers.

    :param query: query to be sent
    :param objects_function: name of the function which gives the full objects
    :raises: :py:class:`ValueError` if :paramref:`query` does not select
        the identifiers
    """
    if query.select is not aas_types.QuerySelect.ID:
        raise ValueError(
            f"Expected a query with $select 'id', since it gives the identifiers, "
            f"but got none; use {objects_function} instead"
        )


def make_page_adapter(
    result_type: str, paging_metadata_required: bool
) -> Callable[[aas_jsonization.MutableJsonable], None]:
    """
    Prepare a function which fixes a parsed query result for aas-core3.2.

    A server sends a query result as a page, such as:

    .. code-block:: json

        {
            "paging_metadata": {"cursor": "...", "resultType": "Submodel"},
            "result": [...]
        }

    aas-core3.2 reads it with its page classes, which differ from the OpenAPI in two
    points:

    * The OpenAPI adds ``resultType`` to the paging metadata of the query results,
      stating whether the items are instances (such as ``Submodel``) or identifiers
      (``Identifier``). aas-core3.2 knows only ``cursor``, and rejects any other
      property. We therefore check that ``resultType``, if given, equals
      :paramref:`result_type`, and then drop it with the other properties of the
      servers (see :py:func:`aas_client3_2._json.adapt_page`).
    * The OpenAPI requires ``paging_metadata`` in every query result except
      ``QueryResultAssetAdministrationShell``. aas-core3.2 always requires it.
      If not :paramref:`paging_metadata_required` and the server left it out, we
      insert an empty one, which means "no cursor, this is the last page".

    :param result_type: expected result type, such as ``Submodel`` or ``Identifier``
    :param paging_metadata_required: whether the OpenAPI requires the paging metadata
    :returns: the adaptation of the parsed JSON in place
    """

    def adapt(jsonable: aas_jsonization.MutableJsonable) -> None:
        # NOTE (mristin):
        # We leave everything which is not a page as it is, so that the
        # de-serialization reports it.
        if not isinstance(jsonable, collections.abc.MutableMapping):
            return

        if "paging_metadata" not in jsonable and not paging_metadata_required:
            jsonable["paging_metadata"] = {}

        paging_metadata = jsonable.get("paging_metadata", None)
        if (
            isinstance(paging_metadata, collections.abc.Mapping)
            and "resultType" in paging_metadata
            and paging_metadata["resultType"] != result_type
        ):
            raise aas_jsonization.DeserializationException(
                f"Expected the resultType {result_type!r} in the paging metadata, "
                f"but got: {paging_metadata['resultType']!r}"
            )

        _json.adapt_page(jsonable)

    return adapt
