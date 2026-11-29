# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Build the query parameters shared among the operations.

This module is internal to the client. The API modules use it to build the queries
of their requests.
"""

import datetime
import json
from typing import List, Optional, Tuple

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

from aas_client3_2 import http

#: Pairs of names and values of the query parameters, not yet URL-encoded
Query = List[Tuple[str, str]]


def encode_instance(instance: aas_types.Class) -> str:
    """
    Serialize :paramref:`instance` to JSON, and encode it in base64url.

    The specification encodes the references (such as ``semanticId``) and
    the specific asset IDs (such as ``assetIds``) in the query this way.
    """
    return http.encode_base64url(json.dumps(aas_jsonization.to_jsonable(instance)))


def page(limit: Optional[int], cursor: Optional[str]) -> Query:
    """Build the query to page a listing."""
    query: Query = []

    if limit is not None:
        query.append(("limit", str(limit)))

    if cursor is not None:
        query.append(("cursor", cursor))

    return query


def time_range(
    created_from: Optional[datetime.datetime],
    updated_from: Optional[datetime.datetime],
) -> Query:
    """Build the query to filter by the time of creation and update."""
    query: Query = []

    if created_from is not None:
        query.append(("createdFrom", http.encode_date_time(created_from)))

    if updated_from is not None:
        query.append(("updatedFrom", http.encode_date_time(updated_from)))

    return query


def date(value: Optional[datetime.datetime]) -> Query:
    """Build the query of the point in time of the requested version."""
    return [("date", http.encode_date_time(value))] if value is not None else []


def modifiers(
    level: Optional[aas_types.Level], extent: Optional[aas_types.Extent]
) -> Query:
    """
    Build the query of the serialization modifiers ``level`` and ``extent``.

    The values of the enumerations in aas-core3.2 are spelled as in the OpenAPI of
    Part 2 (such as ``core`` and ``withBlobValue``), which the servers require, so
    we put them into the query as they are.
    """
    query: Query = []

    if level is not None:
        query.append(("level", level.value))

    if extent is not None:
        query.append(("extent", extent.value))

    return query
