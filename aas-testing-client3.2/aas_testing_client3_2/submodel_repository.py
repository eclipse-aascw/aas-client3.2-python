# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Submodel Repository API.

This module mirrors :py:mod:`aas_client3_2.submodel_repository` with the same
function names and signatures. The preconditions check the arguments, so that
a failure is due to the server, not the test. The postconditions check
the responses of the server against the specification.

An unexpected status code raises the errors of :py:mod:`aas_client3_2.errors`, as
in the client, since the client already accepts exactly the status codes of
the specification.
"""

import contextlib
import datetime
from typing import IO, Iterator, List, Optional, Union

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types
import icontract

from aas_client3_2 import _invocation
from aas_client3_2 import errors
from aas_client3_2 import http
from aas_client3_2 import query_results
from aas_client3_2 import submodel_repository

from aas_testing_client3_2 import _checks


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
@icontract.ensure(
    lambda id_short, result:
    id_short is None
    or all(
        submodel.id_short == id_short
        for submodel in result.value.over_result_or_empty()
    )
)
@icontract.ensure(
    lambda semantic_id, result:
    semantic_id is None
    or all(
        _checks.has_semantic_id(submodel, semantic_id)
        for submodel in result.value.over_result_or_empty()
    )
)
@icontract.ensure(
    lambda extent, result: _checks.blob_values_omitted(extent, result.value)
)
@icontract.ensure(
    lambda level, result:
    all(
        _checks.respects_level(level, submodel)
        for submodel in result.value.over_result_or_empty()
    )
)
# fmt: on
def _get_all_submodels(
    server: http.Server,
    *,
    semantic_id: Optional[aas_types.Reference],
    id_short: Optional[str],
    created_from: Optional[datetime.datetime],
    updated_from: Optional[datetime.datetime],
    limit: Optional[int],
    cursor: Optional[str],
    level: Optional[aas_types.Level],
    extent: Optional[aas_types.Extent],
) -> _checks.Exchange[aas_types.GetSubmodelsResult]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_all_submodels(
            server.base_url,
            semantic_id=semantic_id,
            id_short=id_short,
            created_from=created_from,
            updated_from=updated_from,
            limit=limit,
            cursor=cursor,
            level=level,
            extent=extent,
        ),
        submodel_repository._parse_get_all_submodels,
    )


@icontract.require(lambda semantic_id: _checks.verifies(semantic_id))
@icontract.require(lambda limit: limit is None or limit >= 1)
@icontract.snapshot(lambda semantic_id: _checks.frozen(semantic_id))
@icontract.ensure(
    lambda OLD, semantic_id: _checks.unchanged(OLD.semantic_id, semantic_id),
    "The client does not change the argument semantic_id",
)
@_checks.checked_errors
def get_all_submodels(
    server: http.Server,
    *,
    semantic_id: Optional[aas_types.Reference] = None,
    id_short: Optional[str] = None,
    created_from: Optional[datetime.datetime] = None,
    updated_from: Optional[datetime.datetime] = None,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> aas_types.GetSubmodelsResult:
    """
    List a page of the submodels in the repository.

    :param server: where to send the request
    :param semantic_id:
        if set, only the submodels with this semantic ID or supplemental semantic ID
    :param id_short: if set, only the submodels with this ID-short
    :param created_from: if set, only the submodels created at or after this time
    :param updated_from: if set, only the submodels updated at or after this time
    :param limit: maximum number of the submodels in the page
    :param cursor: where to continue the listing from
    :param level: depth of the returned submodels
    :param extent: whether to include the values of blobs
    :returns: a page of the submodels
    :implements GetAllSubmodels: ``GET /submodels``
    """
    return _get_all_submodels(
        server,
        semantic_id=semantic_id,
        id_short=id_short,
        created_from=created_from,
        updated_from=updated_from,
        limit=limit,
        cursor=cursor,
        level=level,
        extent=extent,
    ).value


@icontract.ensure(lambda result: _checks.has_location(result.response))
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(lambda submodel, result: _checks.same(submodel, result.value))
def _post_submodel(
    server: http.Server, submodel: aas_types.Submodel
) -> _checks.Exchange[aas_types.Submodel]:
    return _checks.exchange(
        server,
        submodel_repository._build_post_submodel(server.base_url, submodel),
        submodel_repository._parse_post_submodel,
    )


@icontract.require(lambda submodel: _checks.verifies(submodel))
@icontract.snapshot(lambda submodel: _checks.frozen(submodel))
@icontract.ensure(
    lambda OLD, submodel: _checks.unchanged(OLD.submodel, submodel),
    "The client does not change the argument submodel",
)
@_checks.checked_errors
def post_submodel(
    server: http.Server, submodel: aas_types.Submodel
) -> aas_types.Submodel:
    """
    Create a new submodel in the repository.

    :param server: where to send the request
    :param submodel: the submodel to be created
    :returns: the created submodel, as stored by the server
    :implements PostSubmodel: ``POST /submodels``
    """
    return _post_submodel(server, submodel).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
@icontract.ensure(
    lambda id_short, result:
    id_short is None
    or all(
        metadata.id_short == id_short
        for metadata in result.value.over_result_or_empty()
    )
)
@icontract.ensure(
    lambda semantic_id, result:
    semantic_id is None
    or all(
        _checks.has_semantic_id(metadata, semantic_id)
        for metadata in result.value.over_result_or_empty()
    )
)
# fmt: on
def _get_all_submodels_metadata(
    server: http.Server,
    *,
    semantic_id: Optional[aas_types.Reference],
    id_short: Optional[str],
    created_from: Optional[datetime.datetime],
    updated_from: Optional[datetime.datetime],
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[aas_types.GetSubmodelsMetadataResult]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_all_submodels_metadata(
            server.base_url,
            semantic_id=semantic_id,
            id_short=id_short,
            created_from=created_from,
            updated_from=updated_from,
            limit=limit,
            cursor=cursor,
        ),
        submodel_repository._parse_get_all_submodels_metadata,
    )


@icontract.require(lambda semantic_id: _checks.verifies(semantic_id))
@icontract.require(lambda limit: limit is None or limit >= 1)
@icontract.snapshot(lambda semantic_id: _checks.frozen(semantic_id))
@icontract.ensure(
    lambda OLD, semantic_id: _checks.unchanged(OLD.semantic_id, semantic_id),
    "The client does not change the argument semantic_id",
)
@_checks.checked_errors
def get_all_submodels_metadata(
    server: http.Server,
    *,
    semantic_id: Optional[aas_types.Reference] = None,
    id_short: Optional[str] = None,
    created_from: Optional[datetime.datetime] = None,
    updated_from: Optional[datetime.datetime] = None,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> aas_types.GetSubmodelsMetadataResult:
    """
    List a page of the metadata of the submodels in the repository.

    :param server: where to send the request
    :param semantic_id:
        if set, only the submodels with this semantic ID or supplemental semantic ID
    :param id_short: if set, only the submodels with this ID-short
    :param created_from: if set, only the submodels created at or after this time
    :param updated_from: if set, only the submodels updated at or after this time
    :param limit: maximum number of the submodels in the page
    :param cursor: where to continue the listing from
    :returns: a page of the metadata of the submodels
    :implements GetAllSubmodels-Metadata: ``GET /submodels/$metadata``
    """
    return _get_all_submodels_metadata(
        server,
        semantic_id=semantic_id,
        id_short=id_short,
        created_from=created_from,
        updated_from=updated_from,
        limit=limit,
        cursor=cursor,
    ).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
@icontract.ensure(
    lambda result:
    all(
        reference.type == aas_types.ReferenceTypes.MODEL_REFERENCE
        and len(reference.keys) == 1
        and reference.keys[0].type == aas_types.KeyTypes.SUBMODEL
        for reference in result.value.over_result_or_empty()
    )
)
# fmt: on
def _get_all_submodels_reference(
    server: http.Server,
    *,
    semantic_id: Optional[aas_types.Reference],
    id_short: Optional[str],
    created_from: Optional[datetime.datetime],
    updated_from: Optional[datetime.datetime],
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[aas_types.GetReferencesResult]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_all_submodels_reference(
            server.base_url,
            semantic_id=semantic_id,
            id_short=id_short,
            created_from=created_from,
            updated_from=updated_from,
            limit=limit,
            cursor=cursor,
        ),
        submodel_repository._parse_get_all_submodels_reference,
    )


@icontract.require(lambda semantic_id: _checks.verifies(semantic_id))
@icontract.require(lambda limit: limit is None or limit >= 1)
@icontract.snapshot(lambda semantic_id: _checks.frozen(semantic_id))
@icontract.ensure(
    lambda OLD, semantic_id: _checks.unchanged(OLD.semantic_id, semantic_id),
    "The client does not change the argument semantic_id",
)
@_checks.checked_errors
def get_all_submodels_reference(
    server: http.Server,
    *,
    semantic_id: Optional[aas_types.Reference] = None,
    id_short: Optional[str] = None,
    created_from: Optional[datetime.datetime] = None,
    updated_from: Optional[datetime.datetime] = None,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> aas_types.GetReferencesResult:
    """
    List a page of the references to the submodels in the repository.

    :param server: where to send the request
    :param semantic_id:
        if set, only the submodels with this semantic ID or supplemental semantic ID
    :param id_short: if set, only the submodels with this ID-short
    :param created_from: if set, only the submodels created at or after this time
    :param updated_from: if set, only the submodels updated at or after this time
    :param limit: maximum number of the references in the page
    :param cursor: where to continue the listing from
    :returns: a page of the references
    :implements GetAllSubmodels-Reference: ``GET /submodels/$reference``
    """
    return _get_all_submodels_reference(
        server,
        semantic_id=semantic_id,
        id_short=id_short,
        created_from=created_from,
        updated_from=updated_from,
        limit=limit,
        cursor=cursor,
    ).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
# fmt: on
# NOTE (mristin):
# We do not check the modifier Level here, see _get_submodel_by_id_value_only.
def _get_all_submodels_value_only(
    server: http.Server,
    *,
    semantic_id: Optional[aas_types.Reference],
    id_short: Optional[str],
    created_from: Optional[datetime.datetime],
    updated_from: Optional[datetime.datetime],
    limit: Optional[int],
    cursor: Optional[str],
    level: Optional[aas_types.Level],
    extent: Optional[aas_types.Extent],
) -> _checks.Exchange[aas_types.GetSubmodelsValueResult]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_all_submodels_value_only(
            server.base_url,
            semantic_id=semantic_id,
            id_short=id_short,
            created_from=created_from,
            updated_from=updated_from,
            limit=limit,
            cursor=cursor,
            level=level,
            extent=extent,
        ),
        submodel_repository._parse_get_all_submodels_value_only,
    )


@icontract.require(lambda semantic_id: _checks.verifies(semantic_id))
@icontract.require(lambda limit: limit is None or limit >= 1)
@icontract.snapshot(lambda semantic_id: _checks.frozen(semantic_id))
@icontract.ensure(
    lambda OLD, semantic_id: _checks.unchanged(OLD.semantic_id, semantic_id),
    "The client does not change the argument semantic_id",
)
@_checks.checked_errors
def get_all_submodels_value_only(
    server: http.Server,
    *,
    semantic_id: Optional[aas_types.Reference] = None,
    id_short: Optional[str] = None,
    created_from: Optional[datetime.datetime] = None,
    updated_from: Optional[datetime.datetime] = None,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> aas_types.GetSubmodelsValueResult:
    """
    List a page of the values of the submodels in the repository.

    :param server: where to send the request
    :param semantic_id:
        if set, only the submodels with this semantic ID or supplemental semantic ID
    :param id_short: if set, only the submodels with this ID-short
    :param created_from: if set, only the submodels created at or after this time
    :param updated_from: if set, only the submodels updated at or after this time
    :param limit: maximum number of the submodels in the page
    :param cursor: where to continue the listing from
    :param level: depth of the returned values
    :param extent: whether to include the values of blobs
    :returns: a page of the values of the submodels
    :implements GetAllSubmodels-ValueOnly: ``GET /submodels/$value``
    """
    return _get_all_submodels_value_only(
        server,
        semantic_id=semantic_id,
        id_short=id_short,
        created_from=created_from,
        updated_from=updated_from,
        limit=limit,
        cursor=cursor,
        level=level,
        extent=extent,
    ).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
@icontract.ensure(
    lambda level, result:
    _checks.respects_level_of_paths(level, result.value.over_result_or_empty())
)
# fmt: on
def _get_all_submodels_path(
    server: http.Server,
    *,
    semantic_id: Optional[aas_types.Reference],
    id_short: Optional[str],
    created_from: Optional[datetime.datetime],
    updated_from: Optional[datetime.datetime],
    limit: Optional[int],
    cursor: Optional[str],
    level: Optional[aas_types.Level],
) -> _checks.Exchange[aas_types.GetPathItemsResult]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_all_submodels_path(
            server.base_url,
            semantic_id=semantic_id,
            id_short=id_short,
            created_from=created_from,
            updated_from=updated_from,
            limit=limit,
            cursor=cursor,
            level=level,
        ),
        submodel_repository._parse_get_all_submodels_path,
    )


@icontract.require(lambda semantic_id: _checks.verifies(semantic_id))
@icontract.require(lambda limit: limit is None or limit >= 1)
@icontract.snapshot(lambda semantic_id: _checks.frozen(semantic_id))
@icontract.ensure(
    lambda OLD, semantic_id: _checks.unchanged(OLD.semantic_id, semantic_id),
    "The client does not change the argument semantic_id",
)
@_checks.checked_errors
def get_all_submodels_path(
    server: http.Server,
    *,
    semantic_id: Optional[aas_types.Reference] = None,
    id_short: Optional[str] = None,
    created_from: Optional[datetime.datetime] = None,
    updated_from: Optional[datetime.datetime] = None,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
    level: Optional[aas_types.Level] = None,
) -> aas_types.GetPathItemsResult:
    """
    List a page of the ID-short paths of the elements of the submodels in the
    repository.

    :param server: where to send the request
    :param semantic_id:
        if set, only the submodels with this semantic ID or supplemental semantic ID
    :param id_short: if set, only the submodels with this ID-short
    :param created_from: if set, only the submodels created at or after this time
    :param updated_from: if set, only the submodels updated at or after this time
    :param limit: maximum number of the paths in the page
    :param cursor: where to continue the listing from
    :param level: depth of the returned paths
    :returns: a page of the paths
    :implements GetAllSubmodels-Path: ``GET /submodels/$path``
    """
    return _get_all_submodels_path(
        server,
        semantic_id=semantic_id,
        id_short=id_short,
        created_from=created_from,
        updated_from=updated_from,
        limit=limit,
        cursor=cursor,
        level=level,
    ).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda submodel_identifier, result: result.value.id == submodel_identifier
)
@icontract.ensure(
    lambda extent, result: _checks.blob_values_omitted(extent, result.value)
)
@icontract.ensure(
    lambda level, result: _checks.respects_level(level, result.value)
)
# fmt: on
def _get_submodel_by_id(
    server: http.Server,
    submodel_identifier: str,
    *,
    level: Optional[aas_types.Level],
    extent: Optional[aas_types.Extent],
) -> _checks.Exchange[aas_types.Submodel]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_submodel_by_id(
            server.base_url, submodel_identifier, level=level, extent=extent
        ),
        submodel_repository._parse_get_submodel_by_id,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@_checks.checked_errors
def get_submodel_by_id(
    server: http.Server,
    submodel_identifier: str,
    *,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> aas_types.Submodel:
    """
    Get the submodel with the given identifier.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param level: depth of the returned submodel
    :param extent: whether to include the values of blobs
    :returns: the submodel
    :implements GetSubmodelById: ``GET /submodels/{submodelIdentifier}``
    """
    return _get_submodel_by_id(
        server, submodel_identifier, level=level, extent=extent
    ).value


# fmt: off
@icontract.ensure(
    lambda result:
    result.response.status_code != 201 or _checks.has_location(result.response)
)
@icontract.ensure(
    lambda submodel, result:
    result.response.status_code != 201
    or _checks.body_is_same(
        result.response, aas_jsonization.submodel_from_jsonable, submodel
    )
)
# fmt: on
def _put_submodel_by_id(
    server: http.Server, submodel_identifier: str, submodel: aas_types.Submodel
) -> _checks.Exchange[None]:
    return _checks.exchange(
        server,
        submodel_repository._build_put_submodel_by_id(
            server.base_url, submodel_identifier, submodel
        ),
        submodel_repository._parse_put_submodel_by_id,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda submodel: _checks.verifies(submodel))
@icontract.require(
    lambda submodel_identifier, submodel: submodel.id == submodel_identifier
)
@icontract.snapshot(lambda submodel: _checks.frozen(submodel))
@icontract.ensure(
    lambda OLD, submodel: _checks.unchanged(OLD.submodel, submodel),
    "The client does not change the argument submodel",
)
@_checks.checked_errors
def put_submodel_by_id(
    server: http.Server, submodel_identifier: str, submodel: aas_types.Submodel
) -> None:
    """
    Create or replace the submodel with the given identifier.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param submodel: the submodel to be stored
    :implements PutSubmodelById: ``PUT /submodels/{submodelIdentifier}``
    """
    _put_submodel_by_id(server, submodel_identifier, submodel)


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda submodel: _checks.verifies(submodel))
@icontract.require(
    lambda submodel_identifier, submodel: submodel.id == submodel_identifier
)
@icontract.snapshot(lambda submodel: _checks.frozen(submodel))
@icontract.ensure(
    lambda OLD, submodel: _checks.unchanged(OLD.submodel, submodel),
    "The client does not change the argument submodel",
)
@_checks.checked_errors
def patch_submodel_by_id(
    server: http.Server, submodel_identifier: str, submodel: aas_types.Submodel
) -> None:
    """
    Update the existing submodel with the given identifier.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param submodel: the submodel with the updates
    :implements PatchSubmodelById: ``PATCH /submodels/{submodelIdentifier}``
    """
    _checks.exchange(
        server,
        submodel_repository._build_patch_submodel_by_id(
            server.base_url, submodel_identifier, submodel
        ),
        submodel_repository._parse_patch_submodel_by_id,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@_checks.checked_errors
def delete_submodel_by_id(server: http.Server, submodel_identifier: str) -> None:
    """
    Delete the submodel with the given identifier.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :implements DeleteSubmodelById: ``DELETE /submodels/{submodelIdentifier}``
    """
    _checks.exchange(
        server,
        submodel_repository._build_delete_submodel_by_id(
            server.base_url, submodel_identifier
        ),
        submodel_repository._parse_delete_submodel_by_id,
    )


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda submodel_identifier, result: result.value.id == submodel_identifier
)
# fmt: on
def _get_submodel_by_id_metadata(
    server: http.Server, submodel_identifier: str
) -> _checks.Exchange[aas_types.SubmodelMetadata]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_submodel_by_id_metadata(
            server.base_url, submodel_identifier
        ),
        submodel_repository._parse_get_submodel_by_id_metadata,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@_checks.checked_errors
def get_submodel_by_id_metadata(
    server: http.Server, submodel_identifier: str
) -> aas_types.SubmodelMetadata:
    """
    Get the metadata of the submodel with the given identifier.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :returns: the metadata of the submodel
    :implements GetSubmodelById-Metadata: ``GET /submodels/{submodelIdentifier}/$metadata``
    """
    return _get_submodel_by_id_metadata(server, submodel_identifier).value


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda submodel_metadata: _checks.verifies(submodel_metadata))
@icontract.require(
    lambda submodel_identifier, submodel_metadata: submodel_metadata.id
    == submodel_identifier
)
@icontract.snapshot(lambda submodel_metadata: _checks.frozen(submodel_metadata))
@icontract.ensure(
    lambda OLD, submodel_metadata: _checks.unchanged(
        OLD.submodel_metadata, submodel_metadata
    ),
    "The client does not change the argument submodel_metadata",
)
@_checks.checked_errors
def patch_submodel_by_id_metadata(
    server: http.Server,
    submodel_identifier: str,
    submodel_metadata: aas_types.SubmodelMetadata,
) -> None:
    """
    Update the metadata of the submodel with the given identifier.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param submodel_metadata: the new metadata of the submodel
    :implements PatchSubmodelById-Metadata: ``PATCH /submodels/{submodelIdentifier}/$metadata``
    """
    _checks.exchange(
        server,
        submodel_repository._build_patch_submodel_by_id_metadata(
            server.base_url, submodel_identifier, submodel_metadata
        ),
        submodel_repository._parse_patch_submodel_by_id_metadata,
    )


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda submodel_identifier, result:
    _checks.is_model_reference_to(
        result.value, aas_types.KeyTypes.SUBMODEL, submodel_identifier
    )
)
# fmt: on
def _get_submodel_by_id_reference(
    server: http.Server, submodel_identifier: str
) -> _checks.Exchange[aas_types.Reference]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_submodel_by_id_reference(
            server.base_url, submodel_identifier
        ),
        submodel_repository._parse_get_submodel_by_id_reference,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@_checks.checked_errors
def get_submodel_by_id_reference(
    server: http.Server, submodel_identifier: str
) -> aas_types.Reference:
    """
    Get a reference to the submodel with the given identifier.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :returns: the reference to the submodel
    :implements GetSubmodelById-Reference: ``GET /submodels/{submodelIdentifier}/$reference``
    """
    return _get_submodel_by_id_reference(server, submodel_identifier).value


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
# NOTE (mristin):
# We do not check the modifier Level on the ValueOnly serialization. The JSON
# does not tell which nested object is a collection, and which is, say, a range
# or a blob, so we can not tell the children from the other fields without
# the stored content. The live tests check the Level instead.
def _get_submodel_by_id_value_only(
    server: http.Server,
    submodel_identifier: str,
    *,
    level: Optional[aas_types.Level],
    extent: Optional[aas_types.Extent],
) -> _checks.Exchange[aas_types.JsonObject]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_submodel_by_id_value_only(
            server.base_url, submodel_identifier, level=level, extent=extent
        ),
        submodel_repository._parse_get_submodel_by_id_value_only,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@_checks.checked_errors
def get_submodel_by_id_value_only(
    server: http.Server,
    submodel_identifier: str,
    *,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> aas_types.JsonObject:
    """
    Get the values of the submodel with the given identifier.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param level: depth of the returned values
    :param extent: whether to include the values of blobs
    :returns: the values of the submodel
    :implements GetSubmodelById-ValueOnly: ``GET /submodels/{submodelIdentifier}/$value``
    """
    return _get_submodel_by_id_value_only(
        server, submodel_identifier, level=level, extent=extent
    ).value


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda submodel: _checks.verifies(submodel))
@icontract.require(
    lambda submodel_identifier, submodel: submodel.id == submodel_identifier
)
@icontract.require(lambda submodel: _checks.value_only_serializable(submodel))
@icontract.snapshot(lambda submodel: _checks.frozen(submodel))
@icontract.ensure(
    lambda OLD, submodel: _checks.unchanged(OLD.submodel, submodel),
    "The client does not change the argument submodel",
)
@_checks.checked_errors
def patch_submodel_by_id_value_only(
    server: http.Server, submodel_identifier: str, submodel: aas_types.Submodel
) -> None:
    """
    Update the values of the submodel with the given identifier.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param submodel: the submodel with the new values
    :implements PatchSubmodelById-ValueOnly: ``PATCH /submodels/{submodelIdentifier}/$value``
    """
    _checks.exchange(
        server,
        submodel_repository._build_patch_submodel_by_id_value_only(
            server.base_url, submodel_identifier, submodel
        ),
        submodel_repository._parse_patch_submodel_by_id_value_only,
    )


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.are_path_items(result.value))
@icontract.ensure(
    lambda level, result: _checks.respects_level_of_paths(level, result.value)
)
# fmt: on
def _get_submodel_by_id_path(
    server: http.Server,
    submodel_identifier: str,
    *,
    level: Optional[aas_types.Level],
) -> _checks.Exchange[List[str]]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_submodel_by_id_path(
            server.base_url, submodel_identifier, level=level
        ),
        submodel_repository._parse_get_submodel_by_id_path,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@_checks.checked_errors
def get_submodel_by_id_path(
    server: http.Server,
    submodel_identifier: str,
    *,
    level: Optional[aas_types.Level] = None,
) -> List[str]:
    """
    List the ID-short paths of the elements of the submodel.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param level: depth of the returned paths
    :returns: the paths
    :implements GetSubmodelById-Path: ``GET /submodels/{submodelIdentifier}/$path``
    """
    return _get_submodel_by_id_path(server, submodel_identifier, level=level).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
@icontract.ensure(
    lambda extent, result: _checks.blob_values_omitted(extent, result.value)
)
# fmt: on
# NOTE (mristin):
# We do not check the modifier Level here. Part 2 does not say whether the requested
# hierarchy level is the submodel, so that the listed elements must come without
# their children, or the listed elements, so that their direct children are
# included as well.
def _get_all_submodel_elements(
    server: http.Server,
    submodel_identifier: str,
    *,
    limit: Optional[int],
    cursor: Optional[str],
    level: Optional[aas_types.Level],
    extent: Optional[aas_types.Extent],
) -> _checks.Exchange[aas_types.GetSubmodelElementsResult]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_all_submodel_elements(
            server.base_url,
            submodel_identifier,
            limit=limit,
            cursor=cursor,
            level=level,
            extent=extent,
        ),
        submodel_repository._parse_get_all_submodel_elements,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda limit: limit is None or limit >= 1)
@_checks.checked_errors
def get_all_submodel_elements(
    server: http.Server,
    submodel_identifier: str,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> aas_types.GetSubmodelElementsResult:
    """
    List a page of the top-level submodel elements of the submodel.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param limit: maximum number of the submodel elements in the page
    :param cursor: where to continue the listing from
    :param level: depth of the returned submodel elements
    :param extent: whether to include the values of blobs
    :returns: a page of the submodel elements
    :implements GetAllSubmodelElements_SubmodelRepository: ``GET /submodels/{submodelIdentifier}/submodel-elements``
    """
    return _get_all_submodel_elements(
        server,
        submodel_identifier,
        limit=limit,
        cursor=cursor,
        level=level,
        extent=extent,
    ).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_location(result.response))
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda submodel_element, result: _checks.same(submodel_element, result.value)
)
# fmt: on
def _post_submodel_element(
    server: http.Server,
    submodel_identifier: str,
    submodel_element: aas_types.SubmodelElement,
) -> _checks.Exchange[aas_types.SubmodelElement]:
    return _checks.exchange(
        server,
        submodel_repository._build_post_submodel_element(
            server.base_url, submodel_identifier, submodel_element
        ),
        submodel_repository._parse_post_submodel_element,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda submodel_element: _checks.verifies(submodel_element))
@icontract.require(
    lambda submodel_element: submodel_element.id_short is not None,
    "Constraint AASd-117: the elements of a submodel must have an ID-short",
)
@icontract.snapshot(lambda submodel_element: _checks.frozen(submodel_element))
@icontract.ensure(
    lambda OLD, submodel_element: _checks.unchanged(
        OLD.submodel_element, submodel_element
    ),
    "The client does not change the argument submodel_element",
)
@_checks.checked_errors
def post_submodel_element(
    server: http.Server,
    submodel_identifier: str,
    submodel_element: aas_types.SubmodelElement,
) -> aas_types.SubmodelElement:
    """
    Add a new top-level submodel element to the submodel.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param submodel_element: the submodel element to be created
    :returns: the created submodel element, as stored by the server
    :implements PostSubmodelElement_SubmodelRepo: ``POST /submodels/{submodelIdentifier}/submodel-elements``
    """
    return _post_submodel_element(server, submodel_identifier, submodel_element).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
# fmt: on
def _get_all_submodel_elements_metadata(
    server: http.Server,
    submodel_identifier: str,
    *,
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[aas_types.GetSubmodelElementsMetadataResult]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_all_submodel_elements_metadata(
            server.base_url, submodel_identifier, limit=limit, cursor=cursor
        ),
        submodel_repository._parse_get_all_submodel_elements_metadata,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda limit: limit is None or limit >= 1)
@_checks.checked_errors
def get_all_submodel_elements_metadata(
    server: http.Server,
    submodel_identifier: str,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> aas_types.GetSubmodelElementsMetadataResult:
    """
    List a page of the metadata of the top-level submodel elements of the submodel.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param limit: maximum number of the submodel elements in the page
    :param cursor: where to continue the listing from
    :returns: a page of the metadata of the submodel elements
    :implements GetAllSubmodelElements-Metadata_SubmodelRepo: ``GET /submodels/{submodelIdentifier}/submodel-elements/$metadata``
    """
    return _get_all_submodel_elements_metadata(
        server, submodel_identifier, limit=limit, cursor=cursor
    ).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
@icontract.ensure(
    lambda result:
    _checks.are_single_entry_objects(result.value.over_result_or_empty()),
    "Each item maps the ID-short of a submodel element to its value",
)
# fmt: on
def _get_all_submodel_elements_value_only(
    server: http.Server,
    submodel_identifier: str,
    *,
    limit: Optional[int],
    cursor: Optional[str],
    level: Optional[aas_types.Level],
    extent: Optional[aas_types.Extent],
) -> _checks.Exchange[aas_types.GetSubmodelElementsValueResult]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_all_submodel_elements_value_only(
            server.base_url,
            submodel_identifier,
            limit=limit,
            cursor=cursor,
            level=level,
            extent=extent,
        ),
        submodel_repository._parse_get_all_submodel_elements_value_only,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda limit: limit is None or limit >= 1)
@_checks.checked_errors
def get_all_submodel_elements_value_only(
    server: http.Server,
    submodel_identifier: str,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> aas_types.GetSubmodelElementsValueResult:
    """
    List a page of the values of the top-level submodel elements of the submodel.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param limit: maximum number of the submodel elements in the page
    :param cursor: where to continue the listing from
    :param level: depth of the returned values
    :param extent: whether to include the values of blobs
    :returns: a page of the values of the submodel elements
    :implements GetAllSubmodelElements-ValueOnly_SubmodelRepo: ``GET /submodels/{submodelIdentifier}/submodel-elements/$value``
    """
    return _get_all_submodel_elements_value_only(
        server,
        submodel_identifier,
        limit=limit,
        cursor=cursor,
        level=level,
        extent=extent,
    ).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
@icontract.ensure(
    lambda submodel_identifier, result:
    all(
        reference.type == aas_types.ReferenceTypes.MODEL_REFERENCE
        and len(reference.keys) == 2
        and reference.keys[0].type == aas_types.KeyTypes.SUBMODEL
        and reference.keys[0].value == submodel_identifier
        for reference in result.value.over_result_or_empty()
    ),
    "Each reference refers to a top-level element of the submodel",
)
# fmt: on
def _get_all_submodel_elements_reference(
    server: http.Server,
    submodel_identifier: str,
    *,
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[aas_types.GetReferencesResult]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_all_submodel_elements_reference(
            server.base_url, submodel_identifier, limit=limit, cursor=cursor
        ),
        submodel_repository._parse_get_all_submodel_elements_reference,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda limit: limit is None or limit >= 1)
@_checks.checked_errors
def get_all_submodel_elements_reference(
    server: http.Server,
    submodel_identifier: str,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> aas_types.GetReferencesResult:
    """
    List a page of the references to the top-level submodel elements of the submodel.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param limit: maximum number of the references in the page
    :param cursor: where to continue the listing from
    :returns: a page of the references
    :implements GetAllSubmodelElements-Reference_SubmodelRepo: ``GET /submodels/{submodelIdentifier}/submodel-elements/$reference``
    """
    return _get_all_submodel_elements_reference(
        server, submodel_identifier, limit=limit, cursor=cursor
    ).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
# fmt: on
# NOTE (mristin):
# We do not check the modifier Level here, see _get_all_submodel_elements.
def _get_all_submodel_elements_path(
    server: http.Server,
    submodel_identifier: str,
    *,
    limit: Optional[int],
    cursor: Optional[str],
    level: Optional[aas_types.Level],
) -> _checks.Exchange[aas_types.GetPathItemsResult]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_all_submodel_elements_path(
            server.base_url,
            submodel_identifier,
            limit=limit,
            cursor=cursor,
            level=level,
        ),
        submodel_repository._parse_get_all_submodel_elements_path,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda limit: limit is None or limit >= 1)
@_checks.checked_errors
def get_all_submodel_elements_path(
    server: http.Server,
    submodel_identifier: str,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
    level: Optional[aas_types.Level] = None,
) -> aas_types.GetPathItemsResult:
    """
    List a page of the ID-short paths of the elements of the submodel.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param limit: maximum number of the paths in the page
    :param cursor: where to continue the listing from
    :param level: depth of the returned paths
    :returns: a page of the paths
    :implements GetAllSubmodelElements-Path_SubmodelRepo: ``GET /submodels/{submodelIdentifier}/submodel-elements/$path``
    """
    return _get_all_submodel_elements_path(
        server, submodel_identifier, limit=limit, cursor=cursor, level=level
    ).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda id_short_path, result:
    _checks.last_id_short(id_short_path) is None
    or result.value.id_short == _checks.last_id_short(id_short_path)
)
@icontract.ensure(
    lambda extent, result: _checks.blob_values_omitted(extent, result.value)
)
@icontract.ensure(
    lambda level, result: _checks.respects_level(level, result.value)
)
# fmt: on
def _get_submodel_element_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    *,
    level: Optional[aas_types.Level],
    extent: Optional[aas_types.Extent],
) -> _checks.Exchange[aas_types.SubmodelElement]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_submodel_element_by_path(
            server.base_url,
            submodel_identifier,
            id_short_path,
            level=level,
            extent=extent,
        ),
        submodel_repository._parse_get_submodel_element_by_path,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def get_submodel_element_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    *,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> aas_types.SubmodelElement:
    """
    Get the submodel element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the element, such as ``Motor.Speed``
    :param level: depth of the returned element
    :param extent: whether to include the values of blobs
    :returns: the submodel element
    :implements GetSubmodelElementByPath_SubmodelRepo: ``GET /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}``
    """
    return _get_submodel_element_by_path(
        server, submodel_identifier, id_short_path, level=level, extent=extent
    ).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_location(result.response))
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda submodel_element, result: _checks.same(submodel_element, result.value)
)
# fmt: on
def _post_submodel_element_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> _checks.Exchange[aas_types.SubmodelElement]:
    return _checks.exchange(
        server,
        submodel_repository._build_post_submodel_element_by_path(
            server.base_url, submodel_identifier, id_short_path, submodel_element
        ),
        submodel_repository._parse_post_submodel_element_by_path,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@icontract.require(lambda submodel_element: _checks.verifies(submodel_element))
@icontract.snapshot(lambda submodel_element: _checks.frozen(submodel_element))
@icontract.ensure(
    lambda OLD, submodel_element: _checks.unchanged(
        OLD.submodel_element, submodel_element
    ),
    "The client does not change the argument submodel_element",
)
@_checks.checked_errors
def post_submodel_element_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> aas_types.SubmodelElement:
    """
    Add a new submodel element as a child of the element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the parent element
    :param submodel_element: the submodel element to be created
    :returns: the created submodel element, as stored by the server
    :implements PostSubmodelElementByPath_SubmodelRepo: ``POST /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}``
    """
    return _post_submodel_element_by_path(
        server, submodel_identifier, id_short_path, submodel_element
    ).value


# fmt: off
@icontract.ensure(
    lambda result:
    result.response.status_code != 201 or _checks.has_location(result.response)
)
@icontract.ensure(
    lambda submodel_element, result:
    result.response.status_code != 201
    or _checks.body_is_same(
        result.response,
        aas_jsonization.submodel_element_from_jsonable,
        submodel_element,
    )
)
# fmt: on
def _put_submodel_element_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> _checks.Exchange[None]:
    return _checks.exchange(
        server,
        submodel_repository._build_put_submodel_element_by_path(
            server.base_url, submodel_identifier, id_short_path, submodel_element
        ),
        submodel_repository._parse_put_submodel_element_by_path,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@icontract.require(lambda submodel_element: _checks.verifies(submodel_element))
@icontract.require(
    lambda id_short_path, submodel_element: (
        _checks.last_id_short(id_short_path) is None
        or submodel_element.id_short == _checks.last_id_short(id_short_path)
    ),
    "The ID-short of the element must match the end of the ID-short path",
)
@icontract.snapshot(lambda submodel_element: _checks.frozen(submodel_element))
@icontract.ensure(
    lambda OLD, submodel_element: _checks.unchanged(
        OLD.submodel_element, submodel_element
    ),
    "The client does not change the argument submodel_element",
)
@_checks.checked_errors
def put_submodel_element_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> None:
    """
    Create or replace the submodel element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the element
    :param submodel_element: the submodel element to be stored
    :implements PutSubmodelElementByPath_SubmodelRepo: ``PUT /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}``
    """
    _put_submodel_element_by_path(
        server, submodel_identifier, id_short_path, submodel_element
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@icontract.require(lambda submodel_element: _checks.verifies(submodel_element))
@icontract.require(
    lambda id_short_path, submodel_element: (
        _checks.last_id_short(id_short_path) is None
        or submodel_element.id_short == _checks.last_id_short(id_short_path)
    ),
    "The ID-short of the element must match the end of the ID-short path",
)
@icontract.snapshot(lambda submodel_element: _checks.frozen(submodel_element))
@icontract.ensure(
    lambda OLD, submodel_element: _checks.unchanged(
        OLD.submodel_element, submodel_element
    ),
    "The client does not change the argument submodel_element",
)
@_checks.checked_errors
def patch_submodel_element_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> None:
    """
    Update the existing submodel element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the element
    :param submodel_element: the submodel element with the updates
    :implements PatchSubmodelElementByPath_SubmodelRepo: ``PATCH /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}``
    """
    _checks.exchange(
        server,
        submodel_repository._build_patch_submodel_element_by_path(
            server.base_url, submodel_identifier, id_short_path, submodel_element
        ),
        submodel_repository._parse_patch_submodel_element_by_path,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def delete_submodel_element_by_path(
    server: http.Server, submodel_identifier: str, id_short_path: str
) -> None:
    """
    Delete the submodel element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the element
    :implements DeleteSubmodelElementByPath_SubmodelRepo: ``DELETE /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}``
    """
    _checks.exchange(
        server,
        submodel_repository._build_delete_submodel_element_by_path(
            server.base_url, submodel_identifier, id_short_path
        ),
        submodel_repository._parse_delete_submodel_element_by_path,
    )


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda id_short_path, result:
    _checks.last_id_short(id_short_path) is None
    or result.value.id_short == _checks.last_id_short(id_short_path)
)
# fmt: on
def _get_submodel_element_by_path_metadata(
    server: http.Server, submodel_identifier: str, id_short_path: str
) -> _checks.Exchange[aas_types.SubmodelElementMetadata]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_submodel_element_by_path_metadata(
            server.base_url, submodel_identifier, id_short_path
        ),
        submodel_repository._parse_get_submodel_element_by_path_metadata,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def get_submodel_element_by_path_metadata(
    server: http.Server, submodel_identifier: str, id_short_path: str
) -> aas_types.SubmodelElementMetadata:
    """
    Get the metadata of the submodel element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the element, such as ``Motor.Speed``
    :returns: the metadata of the submodel element
    :implements GetSubmodelElementByPath-Metadata_SubmodelRepo: ``GET /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/$metadata``
    """
    return _get_submodel_element_by_path_metadata(
        server, submodel_identifier, id_short_path
    ).value


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@icontract.require(
    lambda submodel_element_metadata: _checks.verifies(submodel_element_metadata)
)
@icontract.require(
    lambda id_short_path, submodel_element_metadata: (
        _checks.last_id_short(id_short_path) is None
        or submodel_element_metadata.id_short == _checks.last_id_short(id_short_path)
    ),
    "The ID-short of the element must match the end of the ID-short path",
)
@icontract.snapshot(
    lambda submodel_element_metadata: _checks.frozen(submodel_element_metadata)
)
@icontract.ensure(
    lambda OLD, submodel_element_metadata: _checks.unchanged(
        OLD.submodel_element_metadata, submodel_element_metadata
    ),
    "The client does not change the argument submodel_element_metadata",
)
@_checks.checked_errors
def patch_submodel_element_by_path_metadata(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element_metadata: aas_types.SubmodelElementMetadata,
) -> None:
    """
    Update the metadata of the submodel element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the element
    :param submodel_element_metadata: the new metadata of the submodel element
    :implements PatchSubmodelElementByPath-Metadata_SubmodelRepo: ``PATCH /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/$metadata``
    """
    _checks.exchange(
        server,
        submodel_repository._build_patch_submodel_element_by_path_metadata(
            server.base_url,
            submodel_identifier,
            id_short_path,
            submodel_element_metadata,
        ),
        submodel_repository._parse_patch_submodel_element_by_path_metadata,
    )


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
# NOTE (mristin):
# We do not check the modifier Level on the ValueOnly serialization. The JSON
# does not tell which nested object is a collection, and which is, say, a range
# or a blob, so we can not tell the children from the other fields without
# the stored content. The live tests check the Level instead.
def _get_submodel_element_by_path_value_only(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    *,
    level: Optional[aas_types.Level],
    extent: Optional[aas_types.Extent],
) -> _checks.Exchange[aas_types.JsonValue]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_submodel_element_by_path_value_only(
            server.base_url,
            submodel_identifier,
            id_short_path,
            level=level,
            extent=extent,
        ),
        submodel_repository._parse_get_submodel_element_by_path_value_only,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def get_submodel_element_by_path_value_only(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    *,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> aas_types.JsonValue:
    """
    Get the value of the submodel element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the element, such as ``Motor.Speed``
    :param level: depth of the returned value
    :param extent: whether to include the values of blobs
    :returns: the value of the submodel element
    :implements GetSubmodelElementByPath-ValueOnly_SubmodelRepo: ``GET /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/$value``
    """
    return _get_submodel_element_by_path_value_only(
        server, submodel_identifier, id_short_path, level=level, extent=extent
    ).value


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@icontract.require(lambda submodel_element: _checks.verifies(submodel_element))
@icontract.require(
    lambda id_short_path, submodel_element: (
        _checks.last_id_short(id_short_path) is None
        or submodel_element.id_short == _checks.last_id_short(id_short_path)
    ),
    "The ID-short of the element must match the end of the ID-short path",
)
@icontract.require(
    lambda submodel_element: _checks.value_only_serializable(submodel_element)
)
@icontract.snapshot(lambda submodel_element: _checks.frozen(submodel_element))
@icontract.ensure(
    lambda OLD, submodel_element: _checks.unchanged(
        OLD.submodel_element, submodel_element
    ),
    "The client does not change the argument submodel_element",
)
@_checks.checked_errors
def patch_submodel_element_by_path_value_only(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> None:
    """
    Update the value of the submodel element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the element
    :param submodel_element: the submodel element with the new value
    :implements PatchSubmodelElementByPath-ValueOnly_SubmodelRepo: ``PATCH /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/$value``
    """
    _checks.exchange(
        server,
        submodel_repository._build_patch_submodel_element_by_path_value_only(
            server.base_url, submodel_identifier, id_short_path, submodel_element
        ),
        submodel_repository._parse_patch_submodel_element_by_path_value_only,
    )


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda submodel_identifier, id_short_path, result:
    _checks.is_model_reference_to_element(
        result.value, submodel_identifier, id_short_path
    ),
    "The keys follow the submodel and the ID-short path",
)
# fmt: on
def _get_submodel_element_by_path_reference(
    server: http.Server, submodel_identifier: str, id_short_path: str
) -> _checks.Exchange[aas_types.Reference]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_submodel_element_by_path_reference(
            server.base_url, submodel_identifier, id_short_path
        ),
        submodel_repository._parse_get_submodel_element_by_path_reference,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def get_submodel_element_by_path_reference(
    server: http.Server, submodel_identifier: str, id_short_path: str
) -> aas_types.Reference:
    """
    Get a reference to the submodel element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the element, such as ``Motor.Speed``
    :returns: the reference to the submodel element
    :implements GetSubmodelElementByPath-Reference_SubmodelRepo: ``GET /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/$reference``
    """
    return _get_submodel_element_by_path_reference(
        server, submodel_identifier, id_short_path
    ).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.are_path_items(result.value))
@icontract.ensure(
    lambda id_short_path, result: id_short_path in result.value,
    "The paths include the path of the element itself",
)
@icontract.ensure(
    lambda id_short_path, result:
    all(_checks.is_within(path, id_short_path) for path in result.value),
    "The paths are those of the element and of its descendants",
)
@icontract.ensure(
    lambda level, id_short_path, result:
    _checks.respects_level_of_paths(level, result.value, id_short_path)
)
# fmt: on
def _get_submodel_element_by_path_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    *,
    level: Optional[aas_types.Level],
) -> _checks.Exchange[List[str]]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_submodel_element_by_path_path(
            server.base_url, submodel_identifier, id_short_path, level=level
        ),
        submodel_repository._parse_get_submodel_element_by_path_path,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def get_submodel_element_by_path_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    *,
    level: Optional[aas_types.Level] = None,
) -> List[str]:
    """
    List the ID-short paths of the submodel element and of its descendants.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the element, such as ``Motor.Speed``
    :param level: depth of the returned paths
    :returns: the paths
    :implements GetSubmodelElementByPath-Path_SubmodelRepo: ``GET /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/$path``
    """
    return _get_submodel_element_by_path_path(
        server, submodel_identifier, id_short_path, level=level
    ).value


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@contextlib.contextmanager
@_checks.checked_errors
def get_file_by_path(
    server: http.Server, submodel_identifier: str, id_short_path: str
) -> Iterator[http.Download]:
    """
    Download the content of the file element at the given ID-short path.

    The download is checked before it is given, since its content is streamed.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the file element, such as ``Manual``
    :yields: the download, valid only within the context
    :implements GetFileByPath_SubmodelRepo: ``GET /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/attachment``
    """
    with submodel_repository.get_file_by_path(
        server, submodel_identifier, id_short_path
    ) as download:
        yield _checks.checked_download(download)


def _put_file_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    content: Union[bytes, IO[bytes]],
    *,
    file_name: Optional[str],
    content_type: Optional[str],
) -> _checks.Exchange[None]:
    return _checks.exchange(
        server,
        submodel_repository._build_put_file_by_path(
            server.base_url,
            submodel_identifier,
            id_short_path,
            content,
            file_name=file_name,
            content_type=content_type,
        ),
        submodel_repository._parse_put_file_by_path,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def put_file_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    content: Union[bytes, IO[bytes]],
    *,
    file_name: Optional[str] = None,
    content_type: Optional[str] = None,
) -> None:
    """
    Upload the content of the file element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the file element, such as ``Manual``
    :param content: content of the file
    :param file_name: if set, the name of the file
    :param content_type: if set, the content type of the file
    :implements PutFileByPath_SubmodelRepo: ``PUT /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/attachment``
    """
    _put_file_by_path(
        server,
        submodel_identifier,
        id_short_path,
        content,
        file_name=file_name,
        content_type=content_type,
    )


def _delete_file_by_path(
    server: http.Server, submodel_identifier: str, id_short_path: str
) -> _checks.Exchange[None]:
    return _checks.exchange(
        server,
        submodel_repository._build_delete_file_by_path(
            server.base_url, submodel_identifier, id_short_path
        ),
        submodel_repository._parse_delete_file_by_path,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def delete_file_by_path(
    server: http.Server, submodel_identifier: str, id_short_path: str
) -> None:
    """
    Delete the content of the file element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the file element, such as ``Manual``
    :implements DeleteFileByPath_SubmodelRepo: ``DELETE /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/attachment``
    """
    _delete_file_by_path(server, submodel_identifier, id_short_path)


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
def _invoke_operation(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    operation_request: aas_types.OperationRequest,
) -> _checks.Exchange[aas_types.OperationResult]:
    return _checks.exchange(
        server,
        submodel_repository._build_invoke_operation(
            server.base_url, submodel_identifier, id_short_path, operation_request
        ),
        submodel_repository._parse_invoke_operation,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@icontract.require(lambda operation_request: _checks.verifies(operation_request))
@icontract.snapshot(lambda operation_request: _checks.frozen(operation_request))
@icontract.ensure(
    lambda OLD, operation_request: _checks.unchanged(
        OLD.operation_request, operation_request
    ),
    "The client does not change the argument operation_request",
)
@_checks.checked_errors
def invoke_operation(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    operation_request: aas_types.OperationRequest,
) -> aas_types.OperationResult:
    """
    Invoke the operation at the given ID-short path, and wait for its result.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the operation, such as ``Control.Start``
    :param operation_request: the input and in-output arguments
    :returns: the result of the operation
    :implements InvokeOperation_SubmodelRepo: ``POST /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/invoke``
    """
    return _invoke_operation(
        server, submodel_identifier, id_short_path, operation_request
    ).value


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
def _invoke_operation_value_only(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    operation_request: aas_types.OperationRequestValueOnly,
) -> _checks.Exchange[aas_types.OperationResultValueOnly]:
    return _checks.exchange(
        server,
        submodel_repository._build_invoke_operation_value_only(
            server.base_url, submodel_identifier, id_short_path, operation_request
        ),
        submodel_repository._parse_invoke_operation_value_only,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@icontract.require(lambda operation_request: _checks.verifies(operation_request))
@icontract.snapshot(lambda operation_request: _checks.frozen(operation_request))
@icontract.ensure(
    lambda OLD, operation_request: _checks.unchanged(
        OLD.operation_request, operation_request
    ),
    "The client does not change the argument operation_request",
)
@_checks.checked_errors
def invoke_operation_value_only(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    operation_request: aas_types.OperationRequestValueOnly,
) -> aas_types.OperationResultValueOnly:
    """
    Invoke the operation with the arguments in Value-Only, and wait for its result.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the operation, such as ``Control.Start``
    :param operation_request: the input and in-output arguments
    :returns: the result of the operation
    :implements InvokeOperation-ValueOnly_SubmodelRepository: ``POST /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/invoke/$value``
    """
    return _invoke_operation_value_only(
        server, submodel_identifier, id_short_path, operation_request
    ).value


@icontract.ensure(
    lambda result: _checks.has_status_location(
        result.response, _invocation.STATUS_SEGMENT
    ),
    "The location of the status ends with /operation-status/{handleId}",
)
@icontract.ensure(lambda result: _checks.verifies(result.value))
def _invoke_operation_async(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    operation_request: aas_types.OperationRequestAsync,
) -> _checks.Exchange[aas_types.OperationHandle]:
    return _checks.exchange(
        server,
        submodel_repository._build_invoke_operation_async(
            server.base_url, submodel_identifier, id_short_path, operation_request
        ),
        submodel_repository._parse_invoke_operation_async,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@icontract.require(lambda operation_request: _checks.verifies(operation_request))
@icontract.snapshot(lambda operation_request: _checks.frozen(operation_request))
@icontract.ensure(
    lambda OLD, operation_request: _checks.unchanged(
        OLD.operation_request, operation_request
    ),
    "The client does not change the argument operation_request",
)
@_checks.checked_errors
def invoke_operation_async(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    operation_request: aas_types.OperationRequestAsync,
) -> aas_types.OperationHandle:
    """
    Start the operation at the given ID-short path on the server, and return at once.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the operation, such as ``Control.Start``
    :param operation_request: the arguments, and how long the client waits at most
    :returns: the handle of the invocation
    :implements InvokeOperationAsync_SubmodelRepository: ``POST /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/invoke-async``
    """
    return _invoke_operation_async(
        server, submodel_identifier, id_short_path, operation_request
    ).value


@icontract.ensure(
    lambda result: _checks.has_status_location(
        result.response, _invocation.STATUS_SEGMENT
    ),
    "The location of the status ends with /operation-status/{handleId}",
)
@icontract.ensure(lambda result: _checks.verifies(result.value))
def _invoke_operation_async_value_only(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    operation_request: aas_types.OperationRequestAsyncValueOnly,
) -> _checks.Exchange[aas_types.OperationHandle]:
    return _checks.exchange(
        server,
        submodel_repository._build_invoke_operation_async_value_only(
            server.base_url, submodel_identifier, id_short_path, operation_request
        ),
        submodel_repository._parse_invoke_operation_async_value_only,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@icontract.require(lambda operation_request: _checks.verifies(operation_request))
@icontract.snapshot(lambda operation_request: _checks.frozen(operation_request))
@icontract.ensure(
    lambda OLD, operation_request: _checks.unchanged(
        OLD.operation_request, operation_request
    ),
    "The client does not change the argument operation_request",
)
@_checks.checked_errors
def invoke_operation_async_value_only(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    operation_request: aas_types.OperationRequestAsyncValueOnly,
) -> aas_types.OperationHandle:
    """
    Start the operation with the arguments in Value-Only, and return at once.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the operation, such as ``Control.Start``
    :param operation_request: the arguments, and how long the client waits at most
    :returns: the handle of the invocation
    :implements InvokeOperationAsync-ValueOnly_SubmodelRepository: ``POST /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/invoke-async/$value``
    """
    return _invoke_operation_async_value_only(
        server, submodel_identifier, id_short_path, operation_request
    ).value


# fmt: off
@icontract.ensure(
    lambda result:
    result.response.status_code != 200
    or _checks.has_json_content_type(result.response)
)
@icontract.ensure(
    lambda result:
    isinstance(result.value, str) or _checks.verifies(result.value)
)
# fmt: on
def _get_operation_async_status(
    server: http.Server, submodel_identifier: str, id_short_path: str, handle_id: str
) -> _checks.Exchange[Union[aas_types.BaseOperationResult, str]]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_operation_async_status(
            server.base_url, submodel_identifier, id_short_path, handle_id
        ),
        submodel_repository._parse_get_operation_async_status,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@icontract.require(lambda handle_id: http.is_single_segment(handle_id))
@_checks.checked_errors
def get_operation_async_status(
    server: http.Server, submodel_identifier: str, id_short_path: str, handle_id: str
) -> aas_types.BaseOperationResult:
    """
    Get the status of the asynchronous invocation with the given handle.

    If the transport does not follow the redirect to the result, the testing client
    follows it, as the client does, and checks the result.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the operation, such as ``Control.Start``
    :param handle_id: handle as given by :py:func:`invoke_operation_async`
    :returns: the status of the invocation
    :implements GetOperationAsyncStatus_SubmodelRepository: ``GET /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/operation-status/{handleId}``
    """
    status = _get_operation_async_status(
        server, submodel_identifier, id_short_path, handle_id
    )
    if not isinstance(status.value, str):
        return status.value

    try:
        url = _invocation.resolve_result_url(
            server.base_url, status.request.url, status.value
        )
    except ValueError as exception:
        raise errors.UnexpectedResponse(status.response, exception) from exception

    return _checks.follow_to_result(server, url).value


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(lambda result: _checks.is_finished(result.value.execution_state))
def _get_operation_async_result(
    server: http.Server, submodel_identifier: str, id_short_path: str, handle_id: str
) -> _checks.Exchange[aas_types.OperationResult]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_operation_async_result(
            server.base_url, submodel_identifier, id_short_path, handle_id
        ),
        submodel_repository._parse_get_operation_async_result,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@icontract.require(lambda handle_id: http.is_single_segment(handle_id))
@_checks.checked_errors
def get_operation_async_result(
    server: http.Server, submodel_identifier: str, id_short_path: str, handle_id: str
) -> aas_types.OperationResult:
    """
    Get the result of the finished asynchronous invocation with the given handle.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the operation, such as ``Control.Start``
    :param handle_id: handle as given by :py:func:`invoke_operation_async`
    :returns: the result of the operation
    :implements GetOperationAsyncResult_SubmodelRepository: ``GET /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/operation-results/{handleId}``
    """
    return _get_operation_async_result(
        server, submodel_identifier, id_short_path, handle_id
    ).value


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(lambda result: _checks.is_finished(result.value.execution_state))
def _get_operation_async_result_value_only(
    server: http.Server, submodel_identifier: str, id_short_path: str, handle_id: str
) -> _checks.Exchange[aas_types.OperationResultValueOnly]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_operation_async_result_value_only(
            server.base_url, submodel_identifier, id_short_path, handle_id
        ),
        submodel_repository._parse_get_operation_async_result_value_only,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@icontract.require(lambda handle_id: http.is_single_segment(handle_id))
@_checks.checked_errors
def get_operation_async_result_value_only(
    server: http.Server, submodel_identifier: str, id_short_path: str, handle_id: str
) -> aas_types.OperationResultValueOnly:
    """
    Get the result of the finished asynchronous invocation in Value-Only.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the operation, such as ``Control.Start``
    :param handle_id: handle as given by :py:func:`invoke_operation_async`
    :returns: the result of the operation
    :implements GetOperationAsyncResult-ValueOnly_SubmodelRepository: ``GET /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/operation-results/{handleId}/$value``
    """
    return _get_operation_async_result_value_only(
        server, submodel_identifier, id_short_path, handle_id
    ).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda submodel_identifier, result: result.value.id == submodel_identifier
)
@icontract.ensure(
    lambda extent, result: _checks.blob_values_omitted(extent, result.value)
)
@icontract.ensure(
    lambda level, result: _checks.respects_level(level, result.value)
)
# fmt: on
def _get_submodel_version_by_id_and_date(
    server: http.Server,
    submodel_identifier: str,
    *,
    date: Optional[datetime.datetime],
    level: Optional[aas_types.Level],
    extent: Optional[aas_types.Extent],
) -> _checks.Exchange[aas_types.Submodel]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_submodel_version_by_id_and_date(
            server.base_url,
            submodel_identifier,
            date=date,
            level=level,
            extent=extent,
        ),
        submodel_repository._parse_get_submodel_version_by_id_and_date,
    )


# fmt: off
@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(
    lambda date: date is None or date.utcoffset() is not None,
    "The date has a time zone"
)
# fmt: on
@_checks.checked_errors
def get_submodel_version_by_id_and_date(
    server: http.Server,
    submodel_identifier: str,
    *,
    date: Optional[datetime.datetime] = None,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> aas_types.Submodel:
    """
    Get the version of the submodel which was valid at the given point in time.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param date: point in time; if not set, the latest version
    :param level: depth of the returned submodel
    :param extent: whether to include the values of blobs
    :returns: the version of the submodel
    :implements GetSubmodelVersionByIdAndDate: ``GET /submodels/{submodelIdentifier}/$history``
    """
    return _get_submodel_version_by_id_and_date(
        server, submodel_identifier, date=date, level=level, extent=extent
    ).value


# fmt: off
@icontract.ensure(
    lambda result: _checks.has_text_content_type(result.response),
    "The JWS is given as plain text with the content type text/plain"
)
@icontract.ensure(lambda result: _checks.jws_has_header_parameters(result.value))
@icontract.ensure(
    lambda submodel_identifier, result:
    _checks.jws_payload_is(
        result.value, aas_jsonization.submodel_from_jsonable, submodel_identifier
    )
)
# fmt: on
def _get_submodel_by_id_signed(
    server: http.Server, submodel_identifier: str
) -> _checks.Exchange[str]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_submodel_by_id_signed(
            server.base_url, submodel_identifier
        ),
        submodel_repository._parse_get_submodel_by_id_signed,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@_checks.checked_errors
def get_submodel_by_id_signed(server: http.Server, submodel_identifier: str) -> str:
    """
    Get the submodel with the given identifier, signed by the server.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :returns: the JWS in the compact serialization
    :implements GetSubmodelByIdSigned: ``GET /submodels/{submodelIdentifier}/$signed``
    """
    return _get_submodel_by_id_signed(server, submodel_identifier).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
@icontract.ensure(
    lambda semantic_id, result:
    semantic_id is None
    or all(
        _checks.change_has_semantic_id(change, semantic_id)
        for change in result.value.over_result_or_empty()
    )
)
@icontract.ensure(
    lambda created_from, updated_from, result:
    all(
        _checks.changed_from(
            change.created_at, change.updated_at, created_from, updated_from
        )
        for change in result.value.over_result_or_empty()
    ),
    "The changes match createdFrom or updatedFrom"
)
# fmt: on
def _get_all_submodels_recent_changes(
    server: http.Server,
    *,
    semantic_id: Optional[aas_types.Reference],
    id_short: Optional[str],
    created_from: Optional[datetime.datetime],
    updated_from: Optional[datetime.datetime],
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[aas_types.GetAllSubmodelsRecentChangesResult]:
    return _checks.exchange(
        server,
        submodel_repository._build_get_all_submodels_recent_changes(
            server.base_url,
            semantic_id=semantic_id,
            id_short=id_short,
            created_from=created_from,
            updated_from=updated_from,
            limit=limit,
            cursor=cursor,
        ),
        submodel_repository._parse_get_all_submodels_recent_changes,
    )


# fmt: off
@icontract.require(
    lambda semantic_id: semantic_id is None or _checks.verifies(semantic_id)
)
@icontract.require(lambda limit: limit is None or limit >= 1)
# fmt: on
@icontract.snapshot(lambda semantic_id: _checks.frozen(semantic_id))
@icontract.ensure(
    lambda OLD, semantic_id: _checks.unchanged(OLD.semantic_id, semantic_id),
    "The client does not change the argument semantic_id",
)
@_checks.checked_errors
def get_all_submodels_recent_changes(
    server: http.Server,
    *,
    semantic_id: Optional[aas_types.Reference] = None,
    id_short: Optional[str] = None,
    created_from: Optional[datetime.datetime] = None,
    updated_from: Optional[datetime.datetime] = None,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> aas_types.GetAllSubmodelsRecentChangesResult:
    """
    List a page of the changes of the submodels in the repository.

    The ID-short is not checked, since the changes do not carry it.

    :param server: where to send the request
    :param semantic_id: if set, only the submodels with this semantic ID
    :param id_short: if set, only the submodels with this ID-short
    :param created_from: if set, the submodels created at or after this time
    :param updated_from: if set, the submodels updated at or after this time
    :param limit: maximum number of the changes in the page
    :param cursor: where to continue the listing from
    :returns: a page of the changes
    :implements GetAllSubmodelsRecentChanges: ``GET /submodels/$recent-changes``
    """
    return _get_all_submodels_recent_changes(
        server,
        semantic_id=semantic_id,
        id_short=id_short,
        created_from=created_from,
        updated_from=updated_from,
        limit=limit,
        cursor=cursor,
    ).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
# fmt: on
def _query_submodels(
    server: http.Server,
    query: aas_types.Query,
    *,
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[aas_types.GetSubmodelsResult]:
    return _checks.exchange(
        server,
        submodel_repository._build_query_submodels(
            server.base_url, query, limit=limit, cursor=cursor
        ),
        submodel_repository._parse_query_submodels,
    )


# fmt: off
@icontract.require(lambda query: _checks.verifies(query))
@icontract.require(
    lambda query: query.select is None,
    "The query gives the full objects; query_submodel_ids gives the identifiers"
)
@icontract.require(lambda limit: limit is None or limit >= 1)
# fmt: on
@icontract.snapshot(lambda query: _checks.frozen(query))
@icontract.ensure(
    lambda OLD, query: _checks.unchanged(OLD.query, query),
    "The client does not change the argument query",
)
@_checks.checked_errors
def query_submodels(
    server: http.Server,
    query: aas_types.Query,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> aas_types.GetSubmodelsResult:
    """
    List a page of the submodels which match :paramref:`query`.

    The submodels are not checked against the condition of the query, since that
    would take an evaluator of the AAS Query Language.

    :param server: where to send the request
    :param query: query in the AAS Query Language
    :param limit: maximum number of the submodels in the page
    :param cursor: where to continue the listing from
    :returns: a page of the matching submodels
    :implements QuerySubmodels: ``POST /query/submodels``
    """
    return _query_submodels(server, query, limit=limit, cursor=cursor).value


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
def _query_submodel_ids(
    server: http.Server,
    query: aas_types.Query,
    *,
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[query_results.IdsResult]:
    return _checks.exchange(
        server,
        submodel_repository._build_query_submodel_ids(
            server.base_url, query, limit=limit, cursor=cursor
        ),
        submodel_repository._parse_query_submodel_ids,
    )


# fmt: off
@icontract.require(lambda query: _checks.verifies(query))
@icontract.require(
    lambda query: query.select is aas_types.QuerySelect.ID,
    "The query gives the identifiers; query_submodels gives the full objects"
)
@icontract.require(lambda limit: limit is None or limit >= 1)
# fmt: on
@icontract.snapshot(lambda query: _checks.frozen(query))
@icontract.ensure(
    lambda OLD, query: _checks.unchanged(OLD.query, query),
    "The client does not change the argument query",
)
@_checks.checked_errors
def query_submodel_ids(
    server: http.Server,
    query: aas_types.Query,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> query_results.IdsResult:
    """
    List a page of the identifiers of the submodels which match :paramref:`query`.

    :param server: where to send the request
    :param query: query in the AAS Query Language
    :param limit: maximum number of the identifiers in the page
    :param cursor: where to continue the listing from
    :returns: a page of the identifiers of the matching submodels
    :implements QuerySubmodels: ``POST /query/submodels``
    """
    return _query_submodel_ids(server, query, limit=limit, cursor=cursor).value
