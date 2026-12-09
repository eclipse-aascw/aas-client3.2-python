# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Asset Administration Shell Registry API.

This module mirrors :py:mod:`aas_client3_2.aas_registry` with the same function
names and signatures. The preconditions check the arguments, so that a failure is
due to the server, not the test. The postconditions check the responses of
the server against the specification.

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
from aas_client3_2 import aas_registry
from aas_client3_2 import http
from aas_client3_2 import query_results

from aas_testing_client3_2 import _checks


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
@icontract.ensure(
    lambda asset_kind, result:
    asset_kind is None
    or all(
        descriptor.asset_kind == asset_kind
        for descriptor in result.value.over_result_or_empty()
    )
)
@icontract.ensure(
    lambda asset_type, result:
    asset_type is None
    or all(
        descriptor.asset_type == asset_type
        for descriptor in result.value.over_result_or_empty()
    )
)
# fmt: on
def _get_all_asset_administration_shell_descriptors(
    server: http.Server,
    *,
    asset_kind: Optional[aas_types.AssetKind],
    asset_type: Optional[str],
    asset_ids: Optional[Sequence[aas_types.SpecificAssetID]],
    created_from: Optional[datetime.datetime],
    updated_from: Optional[datetime.datetime],
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[aas_types.GetAssetAdministrationShellDescriptorsResult]:
    return _checks.exchange(
        server,
        aas_registry._build_get_all_asset_administration_shell_descriptors(
            server.base_url,
            asset_kind=asset_kind,
            asset_type=asset_type,
            asset_ids=asset_ids,
            created_from=created_from,
            updated_from=updated_from,
            limit=limit,
            cursor=cursor,
        ),
        aas_registry._parse_get_all_asset_administration_shell_descriptors,
    )


# fmt: off
@icontract.require(
    lambda asset_type: asset_type is None or _checks.are_identifiers([asset_type])
)
@icontract.require(
    lambda asset_ids:
    asset_ids is None
    or all(_checks.verifies(asset_id) for asset_id in asset_ids)
)
@icontract.require(lambda limit: limit is None or limit >= 1)
# fmt: on
@icontract.snapshot(lambda asset_ids: _checks.frozen(asset_ids))
@icontract.ensure(
    lambda OLD, asset_ids: _checks.unchanged(OLD.asset_ids, asset_ids),
    "The client does not change the argument asset_ids",
)
@_checks.checked_errors
def get_all_asset_administration_shell_descriptors(
    server: http.Server,
    *,
    asset_kind: Optional[aas_types.AssetKind] = None,
    asset_type: Optional[str] = None,
    asset_ids: Optional[Sequence[aas_types.SpecificAssetID]] = None,
    created_from: Optional[datetime.datetime] = None,
    updated_from: Optional[datetime.datetime] = None,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> aas_types.GetAssetAdministrationShellDescriptorsResult:
    """
    List a page of the descriptors of the Asset Administration Shells in the registry.

    The specific asset IDs are not checked, since a server may also match them
    against the global asset ID.

    :param server: where to send the request
    :param asset_kind: if set, only the descriptors of the assets of this kind
    :param asset_type: if set, only the descriptors of the assets of this type
    :param asset_ids:
        if set, only the descriptors with all these specific asset IDs
    :param created_from: if set, only the descriptors created at or after this time
    :param updated_from: if set, only the descriptors updated at or after this time
    :param limit: maximum number of the descriptors in the page
    :param cursor: where to continue the listing from
    :returns: a page of the descriptors
    :implements GetAllAssetAdministrationShellDescriptors: ``GET /shell-descriptors``
    """
    return _get_all_asset_administration_shell_descriptors(
        server,
        asset_kind=asset_kind,
        asset_type=asset_type,
        asset_ids=asset_ids,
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
    lambda asset_administration_shell_descriptor, result:
    _checks.same(asset_administration_shell_descriptor, result.value)
)
# fmt: on
def _post_asset_administration_shell_descriptor(
    server: http.Server,
    asset_administration_shell_descriptor: aas_types.AssetAdministrationShellDescriptor,
) -> _checks.Exchange[aas_types.AssetAdministrationShellDescriptor]:
    return _checks.exchange(
        server,
        aas_registry._build_post_asset_administration_shell_descriptor(
            server.base_url, asset_administration_shell_descriptor
        ),
        aas_registry._parse_post_asset_administration_shell_descriptor,
    )


@icontract.require(
    lambda asset_administration_shell_descriptor: _checks.verifies(
        asset_administration_shell_descriptor
    )
)
@icontract.snapshot(
    lambda asset_administration_shell_descriptor: _checks.frozen(
        asset_administration_shell_descriptor
    )
)
@icontract.ensure(
    lambda OLD, asset_administration_shell_descriptor: _checks.unchanged(
        OLD.asset_administration_shell_descriptor, asset_administration_shell_descriptor
    ),
    "The client does not change the argument asset_administration_shell_descriptor",
)
@_checks.checked_errors
def post_asset_administration_shell_descriptor(
    server: http.Server,
    asset_administration_shell_descriptor: aas_types.AssetAdministrationShellDescriptor,
) -> aas_types.AssetAdministrationShellDescriptor:
    """
    Register an Asset Administration Shell with a new descriptor.

    :param server: where to send the request
    :param asset_administration_shell_descriptor: the descriptor to be created
    :returns: the created descriptor, as stored by the server
    :implements PostAssetAdministrationShellDescriptor: ``POST /shell-descriptors``
    """
    return _post_asset_administration_shell_descriptor(
        server, asset_administration_shell_descriptor
    ).value


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(lambda aas_identifier, result: result.value.id == aas_identifier)
def _get_asset_administration_shell_descriptor_by_id(
    server: http.Server, aas_identifier: str
) -> _checks.Exchange[aas_types.AssetAdministrationShellDescriptor]:
    return _checks.exchange(
        server,
        aas_registry._build_get_asset_administration_shell_descriptor_by_id(
            server.base_url, aas_identifier
        ),
        aas_registry._parse_get_asset_administration_shell_descriptor_by_id,
    )


@icontract.require(lambda aas_identifier: len(aas_identifier) > 0)
@_checks.checked_errors
def get_asset_administration_shell_descriptor_by_id(
    server: http.Server, aas_identifier: str
) -> aas_types.AssetAdministrationShellDescriptor:
    """
    Get the descriptor of the Asset Administration Shell with the given identifier.

    :param server: where to send the request
    :param aas_identifier: identifier of the Asset Administration Shell
    :returns: the descriptor
    :implements GetAssetAdministrationShellDescriptorById: ``GET /shell-descriptors/{aasIdentifier}``
    """
    return _get_asset_administration_shell_descriptor_by_id(
        server, aas_identifier
    ).value


# fmt: off
@icontract.ensure(
    lambda result:
    result.response.status_code != 201 or _checks.has_location(result.response)
)
@icontract.ensure(
    lambda asset_administration_shell_descriptor, result:
    result.response.status_code != 201
    or _checks.body_is_same(
        result.response,
        aas_jsonization.asset_administration_shell_descriptor_from_jsonable,
        asset_administration_shell_descriptor,
    )
)
# fmt: on
def _put_asset_administration_shell_descriptor_by_id(
    server: http.Server,
    aas_identifier: str,
    asset_administration_shell_descriptor: aas_types.AssetAdministrationShellDescriptor,
) -> _checks.Exchange[None]:
    return _checks.exchange(
        server,
        aas_registry._build_put_asset_administration_shell_descriptor_by_id(
            server.base_url, aas_identifier, asset_administration_shell_descriptor
        ),
        aas_registry._parse_put_asset_administration_shell_descriptor_by_id,
    )


@icontract.require(lambda aas_identifier: len(aas_identifier) > 0)
@icontract.require(
    lambda asset_administration_shell_descriptor: _checks.verifies(
        asset_administration_shell_descriptor
    )
)
@icontract.require(
    lambda aas_identifier, asset_administration_shell_descriptor: (
        asset_administration_shell_descriptor.id == aas_identifier
    )
)
@icontract.snapshot(
    lambda asset_administration_shell_descriptor: _checks.frozen(
        asset_administration_shell_descriptor
    )
)
@icontract.ensure(
    lambda OLD, asset_administration_shell_descriptor: _checks.unchanged(
        OLD.asset_administration_shell_descriptor, asset_administration_shell_descriptor
    ),
    "The client does not change the argument asset_administration_shell_descriptor",
)
@_checks.checked_errors
def put_asset_administration_shell_descriptor_by_id(
    server: http.Server,
    aas_identifier: str,
    asset_administration_shell_descriptor: aas_types.AssetAdministrationShellDescriptor,
) -> None:
    """
    Create or replace the descriptor of the Asset Administration Shell.

    :param server: where to send the request
    :param aas_identifier: identifier of the Asset Administration Shell
    :param asset_administration_shell_descriptor: the descriptor to be stored
    :implements PutAssetAdministrationShellDescriptorById: ``PUT /shell-descriptors/{aasIdentifier}``
    """
    _put_asset_administration_shell_descriptor_by_id(
        server, aas_identifier, asset_administration_shell_descriptor
    )


@icontract.require(lambda aas_identifier: len(aas_identifier) > 0)
@_checks.checked_errors
def delete_asset_administration_shell_descriptor_by_id(
    server: http.Server, aas_identifier: str
) -> None:
    """
    De-register the Asset Administration Shell by deleting its descriptor.

    :param server: where to send the request
    :param aas_identifier: identifier of the Asset Administration Shell
    :implements DeleteAssetAdministrationShellDescriptorById: ``DELETE /shell-descriptors/{aasIdentifier}``
    """
    _checks.exchange(
        server,
        aas_registry._build_delete_asset_administration_shell_descriptor_by_id(
            server.base_url, aas_identifier
        ),
        aas_registry._parse_delete_asset_administration_shell_descriptor_by_id,
    )


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
# fmt: on
def _get_all_submodel_descriptors_through_superpath(
    server: http.Server,
    aas_identifier: str,
    *,
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[aas_types.GetSubmodelDescriptorsResult]:
    return _checks.exchange(
        server,
        aas_registry._build_get_all_submodel_descriptors_through_superpath(
            server.base_url, aas_identifier, limit=limit, cursor=cursor
        ),
        aas_registry._parse_get_all_submodel_descriptors_through_superpath,
    )


@icontract.require(lambda aas_identifier: len(aas_identifier) > 0)
@icontract.require(lambda limit: limit is None or limit >= 1)
@_checks.checked_errors
def get_all_submodel_descriptors_through_superpath(
    server: http.Server,
    aas_identifier: str,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> aas_types.GetSubmodelDescriptorsResult:
    """
    List a page of the submodel descriptors in the descriptor of the shell.

    :param server: where to send the request
    :param aas_identifier: identifier of the Asset Administration Shell
    :param limit: maximum number of the submodel descriptors in the page
    :param cursor: where to continue the listing from
    :returns: a page of the submodel descriptors
    :implements GetAllSubmodelDescriptorsThroughSuperpath: ``GET /shell-descriptors/{aasIdentifier}/submodel-descriptors``
    """
    return _get_all_submodel_descriptors_through_superpath(
        server, aas_identifier, limit=limit, cursor=cursor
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
def _post_submodel_descriptor_through_superpath(
    server: http.Server,
    aas_identifier: str,
    submodel_descriptor: aas_types.SubmodelDescriptor,
) -> _checks.Exchange[aas_types.SubmodelDescriptor]:
    return _checks.exchange(
        server,
        aas_registry._build_post_submodel_descriptor_through_superpath(
            server.base_url, aas_identifier, submodel_descriptor
        ),
        aas_registry._parse_post_submodel_descriptor_through_superpath,
    )


@icontract.require(lambda aas_identifier: len(aas_identifier) > 0)
@icontract.require(lambda submodel_descriptor: _checks.verifies(submodel_descriptor))
@icontract.snapshot(lambda submodel_descriptor: _checks.frozen(submodel_descriptor))
@icontract.ensure(
    lambda OLD, submodel_descriptor: _checks.unchanged(
        OLD.submodel_descriptor, submodel_descriptor
    ),
    "The client does not change the argument submodel_descriptor",
)
@_checks.checked_errors
def post_submodel_descriptor_through_superpath(
    server: http.Server,
    aas_identifier: str,
    submodel_descriptor: aas_types.SubmodelDescriptor,
) -> aas_types.SubmodelDescriptor:
    """
    Add a new submodel descriptor to the descriptor of the shell.

    :param server: where to send the request
    :param aas_identifier: identifier of the Asset Administration Shell
    :param submodel_descriptor: the submodel descriptor to be created
    :returns: the created submodel descriptor, as stored by the server
    :implements PostSubmodelDescriptor-ThroughSuperpath: ``POST /shell-descriptors/{aasIdentifier}/submodel-descriptors``
    """
    return _post_submodel_descriptor_through_superpath(
        server, aas_identifier, submodel_descriptor
    ).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda submodel_identifier, result: result.value.id == submodel_identifier
)
# fmt: on
def _get_submodel_descriptor_by_id_through_superpath(
    server: http.Server, aas_identifier: str, submodel_identifier: str
) -> _checks.Exchange[aas_types.SubmodelDescriptor]:
    return _checks.exchange(
        server,
        aas_registry._build_get_submodel_descriptor_by_id_through_superpath(
            server.base_url, aas_identifier, submodel_identifier
        ),
        aas_registry._parse_get_submodel_descriptor_by_id_through_superpath,
    )


@icontract.require(lambda aas_identifier: len(aas_identifier) > 0)
@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@_checks.checked_errors
def get_submodel_descriptor_by_id_through_superpath(
    server: http.Server, aas_identifier: str, submodel_identifier: str
) -> aas_types.SubmodelDescriptor:
    """
    Get the submodel descriptor with the given identifier from the descriptor of the
    shell.

    :param server: where to send the request
    :param aas_identifier: identifier of the Asset Administration Shell
    :param submodel_identifier: identifier of the submodel
    :returns: the submodel descriptor
    :implements GetSubmodelDescriptorByIdThroughSuperpath: ``GET /shell-descriptors/{aasIdentifier}/submodel-descriptors/{submodelIdentifier}``
    """
    return _get_submodel_descriptor_by_id_through_superpath(
        server, aas_identifier, submodel_identifier
    ).value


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
def _put_submodel_descriptor_by_id_through_superpath(
    server: http.Server,
    aas_identifier: str,
    submodel_identifier: str,
    submodel_descriptor: aas_types.SubmodelDescriptor,
) -> _checks.Exchange[None]:
    return _checks.exchange(
        server,
        aas_registry._build_put_submodel_descriptor_by_id_through_superpath(
            server.base_url, aas_identifier, submodel_identifier, submodel_descriptor
        ),
        aas_registry._parse_put_submodel_descriptor_by_id_through_superpath,
    )


@icontract.require(lambda aas_identifier: len(aas_identifier) > 0)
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
def put_submodel_descriptor_by_id_through_superpath(
    server: http.Server,
    aas_identifier: str,
    submodel_identifier: str,
    submodel_descriptor: aas_types.SubmodelDescriptor,
) -> None:
    """
    Create or replace the submodel descriptor in the descriptor of the shell.

    :param server: where to send the request
    :param aas_identifier: identifier of the Asset Administration Shell
    :param submodel_identifier: identifier of the submodel
    :param submodel_descriptor: the submodel descriptor to be stored
    :implements PutSubmodelDescriptorByIdThroughSuperpath: ``PUT /shell-descriptors/{aasIdentifier}/submodel-descriptors/{submodelIdentifier}``
    """
    _put_submodel_descriptor_by_id_through_superpath(
        server, aas_identifier, submodel_identifier, submodel_descriptor
    )


@icontract.require(lambda aas_identifier: len(aas_identifier) > 0)
@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@_checks.checked_errors
def delete_submodel_descriptor_by_id_through_superpath(
    server: http.Server, aas_identifier: str, submodel_identifier: str
) -> None:
    """
    Delete the submodel descriptor from the descriptor of the shell.

    :param server: where to send the request
    :param aas_identifier: identifier of the Asset Administration Shell
    :param submodel_identifier: identifier of the submodel
    :implements DeleteSubmodelDescriptorByIdThroughSuperpath: ``DELETE /shell-descriptors/{aasIdentifier}/submodel-descriptors/{submodelIdentifier}``
    """
    _checks.exchange(
        server,
        aas_registry._build_delete_submodel_descriptor_by_id_through_superpath(
            server.base_url, aas_identifier, submodel_identifier
        ),
        aas_registry._parse_delete_submodel_descriptor_by_id_through_superpath,
    )


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
# fmt: on
def _query_asset_administration_shell_descriptors(
    server: http.Server,
    query: aas_types.Query,
    *,
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[aas_types.GetAssetAdministrationShellDescriptorsResult]:
    return _checks.exchange(
        server,
        aas_registry._build_query_asset_administration_shell_descriptors(
            server.base_url, query, limit=limit, cursor=cursor
        ),
        aas_registry._parse_query_asset_administration_shell_descriptors,
    )


# fmt: off
@icontract.require(lambda query: _checks.verifies(query))
@icontract.require(
    lambda query: query.select is None,
    "The query gives the descriptors; "
    "query_asset_administration_shell_descriptor_ids gives the identifiers"
)
@icontract.require(lambda limit: limit is None or limit >= 1)
# fmt: on
@icontract.snapshot(lambda query: _checks.frozen(query))
@icontract.ensure(
    lambda OLD, query: _checks.unchanged(OLD.query, query),
    "The client does not change the argument query",
)
@_checks.checked_errors
def query_asset_administration_shell_descriptors(
    server: http.Server,
    query: aas_types.Query,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> aas_types.GetAssetAdministrationShellDescriptorsResult:
    """
    List a page of the descriptors of the shells which match :paramref:`query`.

    The descriptors are not checked against the condition of the query, since that
    would take an evaluator of the AAS Query Language.

    :param server: where to send the request
    :param query: query in the AAS Query Language
    :param limit: maximum number of the descriptors in the page
    :param cursor: where to continue the listing from
    :returns: a page of the matching descriptors
    :implements QueryAssetAdministrationShellDescriptors: ``POST /query/shell-descriptors``
    """
    return _query_asset_administration_shell_descriptors(
        server, query, limit=limit, cursor=cursor
    ).value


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
def _query_asset_administration_shell_descriptor_ids(
    server: http.Server,
    query: aas_types.Query,
    *,
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[query_results.IdsResult]:
    return _checks.exchange(
        server,
        aas_registry._build_query_asset_administration_shell_descriptor_ids(
            server.base_url, query, limit=limit, cursor=cursor
        ),
        aas_registry._parse_query_asset_administration_shell_descriptor_ids,
    )


# fmt: off
@icontract.require(lambda query: _checks.verifies(query))
@icontract.require(
    lambda query: query.select is aas_types.QuerySelect.ID,
    "The query gives the identifiers; "
    "query_asset_administration_shell_descriptors gives the descriptors"
)
@icontract.require(lambda limit: limit is None or limit >= 1)
# fmt: on
@icontract.snapshot(lambda query: _checks.frozen(query))
@icontract.ensure(
    lambda OLD, query: _checks.unchanged(OLD.query, query),
    "The client does not change the argument query",
)
@_checks.checked_errors
def query_asset_administration_shell_descriptor_ids(
    server: http.Server,
    query: aas_types.Query,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> query_results.IdsResult:
    """
    List a page of the identifiers of the shells whose descriptors match
    :paramref:`query`.

    :param server: where to send the request
    :param query: query in the AAS Query Language
    :param limit: maximum number of the identifiers in the page
    :param cursor: where to continue the listing from
    :returns: a page of the identifiers of the matching shells
    :implements QueryAssetAdministrationShellDescriptors: ``POST /query/shell-descriptors``
    """
    return _query_asset_administration_shell_descriptor_ids(
        server, query, limit=limit, cursor=cursor
    ).value


@icontract.ensure(
    lambda result: _checks.has_status_location(result.response, _bulk.STATUS_SEGMENT),
    "The location of the status ends with /bulk/status/{handleId}",
)
@icontract.ensure(lambda result: _checks.verifies(result.value))
def _bulk_post_asset_administration_shell_descriptor(
    server: http.Server,
    asset_administration_shell_descriptors: Sequence[
        aas_types.AssetAdministrationShellDescriptor
    ],
) -> _checks.Exchange[aas_types.OperationHandle]:
    return _checks.exchange(
        server,
        aas_registry._build_bulk_post_asset_administration_shell_descriptor(
            server.base_url, asset_administration_shell_descriptors
        ),
        aas_registry._parse_bulk_post_asset_administration_shell_descriptor,
    )


# fmt: off
@icontract.require(
    lambda asset_administration_shell_descriptors:
    len(asset_administration_shell_descriptors) > 0
    and all(
        _checks.verifies(descriptor)
        for descriptor in asset_administration_shell_descriptors
    )
)
# fmt: on
@icontract.snapshot(lambda asset_administration_shell_descriptors: _checks.frozen(asset_administration_shell_descriptors))
@icontract.ensure(
    lambda OLD, asset_administration_shell_descriptors: _checks.unchanged(OLD.asset_administration_shell_descriptors, asset_administration_shell_descriptors),
    "The client does not change the argument asset_administration_shell_descriptors",
)
@_checks.checked_errors
def bulk_post_asset_administration_shell_descriptor(
    server: http.Server,
    asset_administration_shell_descriptors: Sequence[
        aas_types.AssetAdministrationShellDescriptor
    ],
) -> aas_types.OperationHandle:
    """
    Start registering the Asset Administration Shells with new descriptors at once.

    :param server: where to send the request
    :param asset_administration_shell_descriptors: the descriptors to be created
    :returns: the handle of the bulk operation
    :implements BulkPostAssetAdministrationShellDescriptor: ``POST /bulk/shell-descriptors``
    """
    return _bulk_post_asset_administration_shell_descriptor(
        server, asset_administration_shell_descriptors
    ).value


@icontract.ensure(
    lambda result: _checks.has_status_location(result.response, _bulk.STATUS_SEGMENT),
    "The location of the status ends with /bulk/status/{handleId}",
)
@icontract.ensure(lambda result: _checks.verifies(result.value))
def _bulk_put_asset_administration_shell_descriptor_by_id(
    server: http.Server,
    asset_administration_shell_descriptors: Sequence[
        aas_types.AssetAdministrationShellDescriptor
    ],
) -> _checks.Exchange[aas_types.OperationHandle]:
    return _checks.exchange(
        server,
        aas_registry._build_bulk_put_asset_administration_shell_descriptor_by_id(
            server.base_url, asset_administration_shell_descriptors
        ),
        aas_registry._parse_bulk_put_asset_administration_shell_descriptor_by_id,
    )


# fmt: off
@icontract.require(
    lambda asset_administration_shell_descriptors:
    len(asset_administration_shell_descriptors) > 0
    and all(
        _checks.verifies(descriptor)
        for descriptor in asset_administration_shell_descriptors
    )
)
# fmt: on
@icontract.snapshot(lambda asset_administration_shell_descriptors: _checks.frozen(asset_administration_shell_descriptors))
@icontract.ensure(
    lambda OLD, asset_administration_shell_descriptors: _checks.unchanged(OLD.asset_administration_shell_descriptors, asset_administration_shell_descriptors),
    "The client does not change the argument asset_administration_shell_descriptors",
)
@_checks.checked_errors
def bulk_put_asset_administration_shell_descriptor_by_id(
    server: http.Server,
    asset_administration_shell_descriptors: Sequence[
        aas_types.AssetAdministrationShellDescriptor
    ],
) -> aas_types.OperationHandle:
    """
    Start creating or replacing the descriptors of the shells at once.

    :param server: where to send the request
    :param asset_administration_shell_descriptors: the descriptors to be stored
    :returns: the handle of the bulk operation
    :implements BulkPutAssetAdministrationShellDescriptorById: ``PUT /bulk/shell-descriptors``
    """
    return _bulk_put_asset_administration_shell_descriptor_by_id(
        server, asset_administration_shell_descriptors
    ).value


@icontract.ensure(
    lambda result: _checks.has_status_location(result.response, _bulk.STATUS_SEGMENT),
    "The location of the status ends with /bulk/status/{handleId}",
)
@icontract.ensure(lambda result: _checks.verifies(result.value))
def _bulk_delete_asset_administration_shell_descriptor_by_id(
    server: http.Server, aas_identifiers: Sequence[str]
) -> _checks.Exchange[aas_types.OperationHandle]:
    return _checks.exchange(
        server,
        aas_registry._build_bulk_delete_asset_administration_shell_descriptor_by_id(
            server.base_url, aas_identifiers
        ),
        aas_registry._parse_bulk_delete_asset_administration_shell_descriptor_by_id,
    )


# fmt: off
@icontract.require(
    lambda aas_identifiers:
    len(aas_identifiers) > 0 and _checks.are_identifiers(aas_identifiers)
)
# fmt: on
@_checks.checked_errors
def bulk_delete_asset_administration_shell_descriptor_by_id(
    server: http.Server, aas_identifiers: Sequence[str]
) -> aas_types.OperationHandle:
    """
    Start de-registering the Asset Administration Shells at once.

    :param server: where to send the request
    :param aas_identifiers: identifiers of the shells whose descriptors are deleted
    :returns: the handle of the bulk operation
    :implements BulkDeleteAssetAdministrationShellDescriptorById: ``DELETE /bulk/shell-descriptors``
    """
    return _bulk_delete_asset_administration_shell_descriptor_by_id(
        server, aas_identifiers
    ).value
