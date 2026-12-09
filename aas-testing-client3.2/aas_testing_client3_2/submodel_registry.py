# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Submodel Registry API.

This module mirrors :py:mod:`aas_client3_2.submodel_registry` with the same
function names and signatures. The preconditions check the arguments, so that
a failure is due to the server, not the test. The postconditions check
the responses of the server against the specification.

An unexpected status code raises the errors of :py:mod:`aas_client3_2.errors`, as
in the client, since the client already accepts exactly the status codes of
the specification.
"""

import datetime
from typing import Optional, Sequence

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types
import icontract

from aas_client3_2 import _bulk
from aas_client3_2 import http
from aas_client3_2 import query_results
from aas_client3_2 import submodel_registry

from aas_testing_client3_2 import _checks


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
# fmt: on
def _get_all_submodel_descriptors(
    server: http.Server,
    *,
    created_from: Optional[datetime.datetime],
    updated_from: Optional[datetime.datetime],
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[aas_types.GetSubmodelDescriptorsResult]:
    return _checks.exchange(
        server,
        submodel_registry._build_get_all_submodel_descriptors(
            server.base_url,
            created_from=created_from,
            updated_from=updated_from,
            limit=limit,
            cursor=cursor,
        ),
        submodel_registry._parse_get_all_submodel_descriptors,
    )


@icontract.require(lambda limit: limit is None or limit >= 1)
@_checks.checked_errors
def get_all_submodel_descriptors(
    server: http.Server,
    *,
    created_from: Optional[datetime.datetime] = None,
    updated_from: Optional[datetime.datetime] = None,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> aas_types.GetSubmodelDescriptorsResult:
    """
    List a page of the submodel descriptors in the registry.

    :param server: where to send the request
    :param created_from: if set, only the descriptors created at or after this time
    :param updated_from: if set, only the descriptors updated at or after this time
    :param limit: maximum number of the descriptors in the page
    :param cursor: where to continue the listing from
    :returns: a page of the descriptors
    :implements GetAllSubmodelDescriptors: ``GET /submodel-descriptors``
    """
    return _get_all_submodel_descriptors(
        server,
        created_from=created_from,
        updated_from=updated_from,
        limit=limit,
        cursor=cursor,
    ).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_location(result.response))
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda submodel_descriptor, result:
    _checks.same(submodel_descriptor, result.value)
)
# fmt: on
def _post_submodel_descriptor(
    server: http.Server, submodel_descriptor: aas_types.SubmodelDescriptor
) -> _checks.Exchange[aas_types.SubmodelDescriptor]:
    return _checks.exchange(
        server,
        submodel_registry._build_post_submodel_descriptor(
            server.base_url, submodel_descriptor
        ),
        submodel_registry._parse_post_submodel_descriptor,
    )


@icontract.require(lambda submodel_descriptor: _checks.verifies(submodel_descriptor))
@icontract.snapshot(lambda submodel_descriptor: _checks.frozen(submodel_descriptor))
@icontract.ensure(
    lambda OLD, submodel_descriptor: _checks.unchanged(
        OLD.submodel_descriptor, submodel_descriptor
    ),
    "The client does not change the argument submodel_descriptor",
)
@_checks.checked_errors
def post_submodel_descriptor(
    server: http.Server, submodel_descriptor: aas_types.SubmodelDescriptor
) -> aas_types.SubmodelDescriptor:
    """
    Register a submodel with a new descriptor.

    :param server: where to send the request
    :param submodel_descriptor: the descriptor to be created
    :returns: the created descriptor, as stored by the server
    :implements PostSubmodelDescriptor: ``POST /submodel-descriptors``
    """
    return _post_submodel_descriptor(server, submodel_descriptor).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda submodel_identifier, result: result.value.id == submodel_identifier
)
# fmt: on
def _get_submodel_descriptor_by_id(
    server: http.Server, submodel_identifier: str
) -> _checks.Exchange[aas_types.SubmodelDescriptor]:
    return _checks.exchange(
        server,
        submodel_registry._build_get_submodel_descriptor_by_id(
            server.base_url, submodel_identifier
        ),
        submodel_registry._parse_get_submodel_descriptor_by_id,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@_checks.checked_errors
def get_submodel_descriptor_by_id(
    server: http.Server, submodel_identifier: str
) -> aas_types.SubmodelDescriptor:
    """
    Get the descriptor of the submodel with the given identifier.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :returns: the descriptor
    :implements GetSubmodelDescriptorById: ``GET /submodel-descriptors/{submodelIdentifier}``
    """
    return _get_submodel_descriptor_by_id(server, submodel_identifier).value


# fmt: off
@icontract.ensure(
    lambda result:
    result.response.status_code != 201 or _checks.has_location(result.response)
)
@icontract.ensure(
    lambda submodel_descriptor, result:
    result.response.status_code != 201
    or _checks.body_is_same(
        result.response,
        aas_jsonization.submodel_descriptor_from_jsonable,
        submodel_descriptor,
    )
)
# fmt: on
def _put_submodel_descriptor_by_id(
    server: http.Server,
    submodel_identifier: str,
    submodel_descriptor: aas_types.SubmodelDescriptor,
) -> _checks.Exchange[None]:
    return _checks.exchange(
        server,
        submodel_registry._build_put_submodel_descriptor_by_id(
            server.base_url, submodel_identifier, submodel_descriptor
        ),
        submodel_registry._parse_put_submodel_descriptor_by_id,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda submodel_descriptor: _checks.verifies(submodel_descriptor))
@icontract.require(
    lambda submodel_identifier, submodel_descriptor: (
        submodel_descriptor.id == submodel_identifier
    )
)
@icontract.snapshot(lambda submodel_descriptor: _checks.frozen(submodel_descriptor))
@icontract.ensure(
    lambda OLD, submodel_descriptor: _checks.unchanged(
        OLD.submodel_descriptor, submodel_descriptor
    ),
    "The client does not change the argument submodel_descriptor",
)
@_checks.checked_errors
def put_submodel_descriptor_by_id(
    server: http.Server,
    submodel_identifier: str,
    submodel_descriptor: aas_types.SubmodelDescriptor,
) -> None:
    """
    Create or replace the descriptor of the submodel with the given identifier.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param submodel_descriptor: the descriptor to be stored
    :implements PutSubmodelDescriptorById: ``PUT /submodel-descriptors/{submodelIdentifier}``
    """
    _put_submodel_descriptor_by_id(server, submodel_identifier, submodel_descriptor)


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@_checks.checked_errors
def delete_submodel_descriptor_by_id(
    server: http.Server, submodel_identifier: str
) -> None:
    """
    De-register the submodel by deleting its descriptor.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :implements DeleteSubmodelDescriptorById: ``DELETE /submodel-descriptors/{submodelIdentifier}``
    """
    _checks.exchange(
        server,
        submodel_registry._build_delete_submodel_descriptor_by_id(
            server.base_url, submodel_identifier
        ),
        submodel_registry._parse_delete_submodel_descriptor_by_id,
    )


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
# fmt: on
def _query_submodel_descriptors(
    server: http.Server,
    query: aas_types.Query,
    *,
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[aas_types.GetSubmodelDescriptorsResult]:
    return _checks.exchange(
        server,
        submodel_registry._build_query_submodel_descriptors(
            server.base_url, query, limit=limit, cursor=cursor
        ),
        submodel_registry._parse_query_submodel_descriptors,
    )


# fmt: off
@icontract.require(lambda query: _checks.verifies(query))
@icontract.require(
    lambda query: query.select is None,
    "The query gives the descriptors; query_submodel_descriptor_ids gives the identifiers"
)
@icontract.require(lambda limit: limit is None or limit >= 1)
# fmt: on
@icontract.snapshot(lambda query: _checks.frozen(query))
@icontract.ensure(
    lambda OLD, query: _checks.unchanged(OLD.query, query),
    "The client does not change the argument query",
)
@_checks.checked_errors
def query_submodel_descriptors(
    server: http.Server,
    query: aas_types.Query,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> aas_types.GetSubmodelDescriptorsResult:
    """
    List a page of the submodel descriptors which match :paramref:`query`.

    The descriptors are not checked against the condition of the query, since that
    would take an evaluator of the AAS Query Language.

    :param server: where to send the request
    :param query: query in the AAS Query Language
    :param limit: maximum number of the descriptors in the page
    :param cursor: where to continue the listing from
    :returns: a page of the matching descriptors
    :implements QuerySubmodelDescriptors: ``POST /query/submodel-descriptors``
    """
    return _query_submodel_descriptors(server, query, limit=limit, cursor=cursor).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(
    lambda result: _checks.are_identifiers(result.value.over_result_or_empty())
)
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
# fmt: on
def _query_submodel_descriptor_ids(
    server: http.Server,
    query: aas_types.Query,
    *,
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[query_results.IdsResult]:
    return _checks.exchange(
        server,
        submodel_registry._build_query_submodel_descriptor_ids(
            server.base_url, query, limit=limit, cursor=cursor
        ),
        submodel_registry._parse_query_submodel_descriptor_ids,
    )


# fmt: off
@icontract.require(lambda query: _checks.verifies(query))
@icontract.require(
    lambda query: query.select is aas_types.QuerySelect.ID,
    "The query gives the identifiers; query_submodel_descriptors gives the descriptors"
)
@icontract.require(lambda limit: limit is None or limit >= 1)
# fmt: on
@icontract.snapshot(lambda query: _checks.frozen(query))
@icontract.ensure(
    lambda OLD, query: _checks.unchanged(OLD.query, query),
    "The client does not change the argument query",
)
@_checks.checked_errors
def query_submodel_descriptor_ids(
    server: http.Server,
    query: aas_types.Query,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> query_results.IdsResult:
    """
    List a page of the identifiers of the submodels whose descriptors match
    :paramref:`query`.

    :param server: where to send the request
    :param query: query in the AAS Query Language
    :param limit: maximum number of the identifiers in the page
    :param cursor: where to continue the listing from
    :returns: a page of the identifiers of the matching submodels
    :implements QuerySubmodelDescriptors: ``POST /query/submodel-descriptors``
    """
    return _query_submodel_descriptor_ids(
        server, query, limit=limit, cursor=cursor
    ).value


@icontract.ensure(
    lambda result: _checks.has_status_location(result.response, _bulk.STATUS_SEGMENT),
    "The location of the status ends with /bulk/status/{handleId}",
)
@icontract.ensure(lambda result: _checks.verifies(result.value))
def _bulk_post_submodel(
    server: http.Server, submodel_descriptors: Sequence[aas_types.SubmodelDescriptor]
) -> _checks.Exchange[aas_types.OperationHandle]:
    return _checks.exchange(
        server,
        submodel_registry._build_bulk_post_submodel(
            server.base_url, submodel_descriptors
        ),
        submodel_registry._parse_bulk_post_submodel,
    )


# fmt: off
@icontract.require(
    lambda submodel_descriptors:
    len(submodel_descriptors) > 0
    and all(_checks.verifies(descriptor) for descriptor in submodel_descriptors)
)
# fmt: on
@icontract.snapshot(lambda submodel_descriptors: _checks.frozen(submodel_descriptors))
@icontract.ensure(
    lambda OLD, submodel_descriptors: _checks.unchanged(OLD.submodel_descriptors, submodel_descriptors),
    "The client does not change the argument submodel_descriptors",
)
@_checks.checked_errors
def bulk_post_submodel(
    server: http.Server, submodel_descriptors: Sequence[aas_types.SubmodelDescriptor]
) -> aas_types.OperationHandle:
    """
    Start registering the submodels with new descriptors at once.

    :param server: where to send the request
    :param submodel_descriptors: the descriptors to be created
    :returns: the handle of the bulk operation
    :implements BulkPostSubmodel: ``POST /bulk/submodel-descriptors``
    """
    return _bulk_post_submodel(server, submodel_descriptors).value


@icontract.ensure(
    lambda result: _checks.has_status_location(result.response, _bulk.STATUS_SEGMENT),
    "The location of the status ends with /bulk/status/{handleId}",
)
@icontract.ensure(lambda result: _checks.verifies(result.value))
def _bulk_put_submodel_descriptors_by_id(
    server: http.Server, submodel_descriptors: Sequence[aas_types.SubmodelDescriptor]
) -> _checks.Exchange[aas_types.OperationHandle]:
    return _checks.exchange(
        server,
        submodel_registry._build_bulk_put_submodel_descriptors_by_id(
            server.base_url, submodel_descriptors
        ),
        submodel_registry._parse_bulk_put_submodel_descriptors_by_id,
    )


# fmt: off
@icontract.require(
    lambda submodel_descriptors:
    len(submodel_descriptors) > 0
    and all(_checks.verifies(descriptor) for descriptor in submodel_descriptors)
)
# fmt: on
@icontract.snapshot(lambda submodel_descriptors: _checks.frozen(submodel_descriptors))
@icontract.ensure(
    lambda OLD, submodel_descriptors: _checks.unchanged(OLD.submodel_descriptors, submodel_descriptors),
    "The client does not change the argument submodel_descriptors",
)
@_checks.checked_errors
def bulk_put_submodel_descriptors_by_id(
    server: http.Server, submodel_descriptors: Sequence[aas_types.SubmodelDescriptor]
) -> aas_types.OperationHandle:
    """
    Start creating or replacing the submodel descriptors at once.

    :param server: where to send the request
    :param submodel_descriptors: the descriptors to be stored
    :returns: the handle of the bulk operation
    :implements BulkPutSubmodelDescriptorsById: ``PUT /bulk/submodel-descriptors``
    """
    return _bulk_put_submodel_descriptors_by_id(server, submodel_descriptors).value


@icontract.ensure(
    lambda result: _checks.has_status_location(result.response, _bulk.STATUS_SEGMENT),
    "The location of the status ends with /bulk/status/{handleId}",
)
@icontract.ensure(lambda result: _checks.verifies(result.value))
def _bulk_delete_submodel_descriptors_by_id(
    server: http.Server, submodel_identifiers: Sequence[str]
) -> _checks.Exchange[aas_types.OperationHandle]:
    return _checks.exchange(
        server,
        submodel_registry._build_bulk_delete_submodel_descriptors_by_id(
            server.base_url, submodel_identifiers
        ),
        submodel_registry._parse_bulk_delete_submodel_descriptors_by_id,
    )


# fmt: off
@icontract.require(
    lambda submodel_identifiers:
    len(submodel_identifiers) > 0 and _checks.are_identifiers(submodel_identifiers)
)
# fmt: on
@_checks.checked_errors
def bulk_delete_submodel_descriptors_by_id(
    server: http.Server, submodel_identifiers: Sequence[str]
) -> aas_types.OperationHandle:
    """
    Start de-registering the submodels at once.

    :param server: where to send the request
    :param submodel_identifiers: identifiers of the submodels whose descriptors are
        deleted
    :returns: the handle of the bulk operation
    :implements BulkDeleteSubmodelDescriptorsById: ``DELETE /bulk/submodel-descriptors``
    """
    return _bulk_delete_submodel_descriptors_by_id(server, submodel_identifiers).value
