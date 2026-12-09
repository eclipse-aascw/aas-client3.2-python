# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Submodel API.

This module mirrors :py:mod:`aas_client3_2.submodel` with the same function
names and signatures. The preconditions check the arguments, so that a failure is
due to the server, not the test. The postconditions check the responses of the
server against the specification.

An unexpected status code raises the errors of :py:mod:`aas_client3_2.errors`, as
in the client, since the client already accepts exactly the status codes of
the specification.
"""

import contextlib
from typing import IO, Iterator, List, Optional, Union

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types
import icontract

# NOTE (mristin):
# We import the module of the client fully qualified, since the parameters named
# ``submodel`` after the specification would shadow it.
import aas_client3_2.submodel
from aas_client3_2 import _invocation
from aas_client3_2 import errors
from aas_client3_2 import http

from aas_testing_client3_2 import _checks


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda extent, result: _checks.blob_values_omitted(extent, result.value)
)
@icontract.ensure(
    lambda level, result: _checks.respects_level(level, result.value)
)
# fmt: on
def _get_submodel(
    server: http.Server,
    *,
    level: Optional[aas_types.Level],
    extent: Optional[aas_types.Extent],
) -> _checks.Exchange[aas_types.Submodel]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_get_submodel(
            server.base_url, level=level, extent=extent
        ),
        aas_client3_2.submodel._parse_get_submodel,
    )


@_checks.checked_errors
def get_submodel(
    server: http.Server,
    *,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> aas_types.Submodel:
    """
    Get the submodel.

    :param server: where to send the request
    :param level: depth of the returned submodel
    :param extent: whether to include the values of blobs
    :returns: the submodel
    :implements GetSubmodel: ``GET /submodel``
    """
    return _get_submodel(server, level=level, extent=extent).value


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
def _put_submodel(
    server: http.Server, submodel: aas_types.Submodel
) -> _checks.Exchange[None]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_put_submodel(server.base_url, submodel),
        aas_client3_2.submodel._parse_put_submodel,
    )


@icontract.require(lambda submodel: _checks.verifies(submodel))
@icontract.snapshot(lambda submodel: _checks.frozen(submodel))
@icontract.ensure(
    lambda OLD, submodel: _checks.unchanged(OLD.submodel, submodel),
    "The client does not change the argument submodel",
)
@_checks.checked_errors
def put_submodel(server: http.Server, submodel: aas_types.Submodel) -> None:
    """
    Create or replace the submodel.

    :param server: where to send the request
    :param submodel: the submodel to be stored
    :implements PutSubmodel: ``PUT /submodel``
    """
    _put_submodel(server, submodel)


@icontract.require(lambda submodel: _checks.verifies(submodel))
@icontract.snapshot(lambda submodel: _checks.frozen(submodel))
@icontract.ensure(
    lambda OLD, submodel: _checks.unchanged(OLD.submodel, submodel),
    "The client does not change the argument submodel",
)
@_checks.checked_errors
def patch_submodel(server: http.Server, submodel: aas_types.Submodel) -> None:
    """
    Update the existing submodel with the given identifier.

    :param server: where to send the request
    :param submodel: the submodel with the updates
    :implements PatchSubmodel: ``PATCH /submodel``
    """
    _checks.exchange(
        server,
        aas_client3_2.submodel._build_patch_submodel(server.base_url, submodel),
        aas_client3_2.submodel._parse_patch_submodel,
    )


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
# fmt: on
def _get_submodel_metadata(
    server: http.Server,
) -> _checks.Exchange[aas_types.SubmodelMetadata]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_get_submodel_metadata(server.base_url),
        aas_client3_2.submodel._parse_get_submodel_metadata,
    )


@_checks.checked_errors
def get_submodel_metadata(server: http.Server) -> aas_types.SubmodelMetadata:
    """
    Get the metadata of the submodel.

    :param server: where to send the request
    :returns: the metadata of the submodel
    :implements GetSubmodel-Metadata: ``GET /submodel/$metadata``
    """
    return _get_submodel_metadata(server).value


@icontract.require(lambda submodel_metadata: _checks.verifies(submodel_metadata))
@icontract.snapshot(lambda submodel_metadata: _checks.frozen(submodel_metadata))
@icontract.ensure(
    lambda OLD, submodel_metadata: _checks.unchanged(
        OLD.submodel_metadata, submodel_metadata
    ),
    "The client does not change the argument submodel_metadata",
)
@_checks.checked_errors
def patch_submodel_metadata(
    server: http.Server,
    submodel_metadata: aas_types.SubmodelMetadata,
) -> None:
    """
    Update the metadata of the submodel.

    :param server: where to send the request
    :param submodel_metadata: the new metadata of the submodel
    :implements PatchSubmodel-Metadata: ``PATCH /submodel/$metadata``
    """
    _checks.exchange(
        server,
        aas_client3_2.submodel._build_patch_submodel_metadata(
            server.base_url, submodel_metadata
        ),
        aas_client3_2.submodel._parse_patch_submodel_metadata,
    )


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda result:
    _checks.is_model_reference_to(
        result.value, aas_types.KeyTypes.SUBMODEL, None
    )
)
# fmt: on
def _get_submodel_reference(
    server: http.Server,
) -> _checks.Exchange[aas_types.Reference]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_get_submodel_reference(server.base_url),
        aas_client3_2.submodel._parse_get_submodel_reference,
    )


@_checks.checked_errors
def get_submodel_reference(server: http.Server) -> aas_types.Reference:
    """
    Get a reference to the submodel.

    :param server: where to send the request
    :returns: the reference to the submodel
    :implements GetSubmodel-Reference: ``GET /submodel/$reference``
    """
    return _get_submodel_reference(server).value


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
# NOTE (mristin):
# We do not check the modifier Level on the ValueOnly serialization. The JSON
# does not tell which nested object is a collection, and which is, say, a range
# or a blob, so we can not tell the children from the other fields without
# the stored content. The live tests check the Level instead.
def _get_submodel_value_only(
    server: http.Server,
    *,
    level: Optional[aas_types.Level],
    extent: Optional[aas_types.Extent],
) -> _checks.Exchange[aas_types.JsonObject]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_get_submodel_value_only(
            server.base_url, level=level, extent=extent
        ),
        aas_client3_2.submodel._parse_get_submodel_value_only,
    )


@_checks.checked_errors
def get_submodel_value_only(
    server: http.Server,
    *,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> aas_types.JsonObject:
    """
    Get the values of the submodel.

    :param server: where to send the request
    :param level: depth of the returned values
    :param extent: whether to include the values of blobs
    :returns: the values of the submodel
    :implements GetSubmodel-ValueOnly: ``GET /submodel/$value``
    """
    return _get_submodel_value_only(server, level=level, extent=extent).value


@icontract.require(lambda submodel: _checks.verifies(submodel))
@icontract.require(lambda submodel: _checks.value_only_serializable(submodel))
@icontract.snapshot(lambda submodel: _checks.frozen(submodel))
@icontract.ensure(
    lambda OLD, submodel: _checks.unchanged(OLD.submodel, submodel),
    "The client does not change the argument submodel",
)
@_checks.checked_errors
def patch_submodel_value_only(
    server: http.Server, submodel: aas_types.Submodel
) -> None:
    """
    Update the values of the submodel.

    :param server: where to send the request
    :param submodel: the submodel with the new values
    :implements PatchSubmodel-ValueOnly: ``PATCH /submodel/$value``
    """
    _checks.exchange(
        server,
        aas_client3_2.submodel._build_patch_submodel_value_only(
            server.base_url, submodel
        ),
        aas_client3_2.submodel._parse_patch_submodel_value_only,
    )


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.are_path_items(result.value))
@icontract.ensure(
    lambda level, result: _checks.respects_level_of_paths(level, result.value)
)
# fmt: on
def _get_submodel_path(
    server: http.Server,
    *,
    level: Optional[aas_types.Level],
) -> _checks.Exchange[List[str]]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_get_submodel_path(server.base_url, level=level),
        aas_client3_2.submodel._parse_get_submodel_path,
    )


@_checks.checked_errors
def get_submodel_path(
    server: http.Server,
    *,
    level: Optional[aas_types.Level] = None,
) -> List[str]:
    """
    List the ID-short paths of the elements of the submodel.

    :param server: where to send the request
    :param level: depth of the returned paths
    :returns: the paths
    :implements GetSubmodel-Path: ``GET /submodel/$path``
    """
    return _get_submodel_path(server, level=level).value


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
    *,
    limit: Optional[int],
    cursor: Optional[str],
    level: Optional[aas_types.Level],
    extent: Optional[aas_types.Extent],
) -> _checks.Exchange[aas_types.GetSubmodelElementsResult]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_get_all_submodel_elements(
            server.base_url,
            limit=limit,
            cursor=cursor,
            level=level,
            extent=extent,
        ),
        aas_client3_2.submodel._parse_get_all_submodel_elements,
    )


@icontract.require(lambda limit: limit is None or limit >= 1)
@_checks.checked_errors
def get_all_submodel_elements(
    server: http.Server,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> aas_types.GetSubmodelElementsResult:
    """
    List a page of the top-level submodel elements of the submodel.

    :param server: where to send the request
    :param limit: maximum number of the submodel elements in the page
    :param cursor: where to continue the listing from
    :param level: depth of the returned submodel elements
    :param extent: whether to include the values of blobs
    :returns: a page of the submodel elements
    :implements GetAllSubmodelElements: ``GET /submodel/submodel-elements``
    """
    return _get_all_submodel_elements(
        server,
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
    submodel_element: aas_types.SubmodelElement,
) -> _checks.Exchange[aas_types.SubmodelElement]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_post_submodel_element(
            server.base_url, submodel_element
        ),
        aas_client3_2.submodel._parse_post_submodel_element,
    )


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
    submodel_element: aas_types.SubmodelElement,
) -> aas_types.SubmodelElement:
    """
    Add a new top-level submodel element to the submodel.

    :param server: where to send the request
    :param submodel_element: the submodel element to be created
    :returns: the created submodel element, as stored by the server
    :implements PostSubmodelElement: ``POST /submodel/submodel-elements``
    """
    return _post_submodel_element(server, submodel_element).value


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
    *,
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[aas_types.GetSubmodelElementsMetadataResult]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_get_all_submodel_elements_metadata(
            server.base_url, limit=limit, cursor=cursor
        ),
        aas_client3_2.submodel._parse_get_all_submodel_elements_metadata,
    )


@icontract.require(lambda limit: limit is None or limit >= 1)
@_checks.checked_errors
def get_all_submodel_elements_metadata(
    server: http.Server,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> aas_types.GetSubmodelElementsMetadataResult:
    """
    List a page of the metadata of the top-level submodel elements of the submodel.

    :param server: where to send the request
    :param limit: maximum number of the submodel elements in the page
    :param cursor: where to continue the listing from
    :returns: a page of the metadata of the submodel elements
    :implements GetAllSubmodelElements-Metadata: ``GET /submodel/submodel-elements/$metadata``
    """
    return _get_all_submodel_elements_metadata(server, limit=limit, cursor=cursor).value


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
    *,
    limit: Optional[int],
    cursor: Optional[str],
    level: Optional[aas_types.Level],
    extent: Optional[aas_types.Extent],
) -> _checks.Exchange[aas_types.GetSubmodelElementsValueResult]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_get_all_submodel_elements_value_only(
            server.base_url,
            limit=limit,
            cursor=cursor,
            level=level,
            extent=extent,
        ),
        aas_client3_2.submodel._parse_get_all_submodel_elements_value_only,
    )


@icontract.require(lambda limit: limit is None or limit >= 1)
@_checks.checked_errors
def get_all_submodel_elements_value_only(
    server: http.Server,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> aas_types.GetSubmodelElementsValueResult:
    """
    List a page of the values of the top-level submodel elements of the submodel.

    :param server: where to send the request
    :param limit: maximum number of the submodel elements in the page
    :param cursor: where to continue the listing from
    :param level: depth of the returned values
    :param extent: whether to include the values of blobs
    :returns: a page of the values of the submodel elements
    :implements GetAllSubmodelElements-ValueOnly: ``GET /submodel/submodel-elements/$value``
    """
    return _get_all_submodel_elements_value_only(
        server,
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
    lambda result:
    all(
        reference.type == aas_types.ReferenceTypes.MODEL_REFERENCE
        and len(reference.keys) == 2
        and reference.keys[0].type == aas_types.KeyTypes.SUBMODEL
        for reference in result.value.over_result_or_empty()
    )
    and len(
        {
            reference.keys[0].value
            for reference in result.value.over_result_or_empty()
        }
    ) <= 1,
    "Each reference refers to a top-level element of the same submodel",
)
# fmt: on
def _get_all_submodel_elements_reference(
    server: http.Server,
    *,
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[aas_types.GetReferencesResult]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_get_all_submodel_elements_reference(
            server.base_url, limit=limit, cursor=cursor
        ),
        aas_client3_2.submodel._parse_get_all_submodel_elements_reference,
    )


@icontract.require(lambda limit: limit is None or limit >= 1)
@_checks.checked_errors
def get_all_submodel_elements_reference(
    server: http.Server,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> aas_types.GetReferencesResult:
    """
    List a page of the references to the top-level submodel elements of the submodel.

    :param server: where to send the request
    :param limit: maximum number of the references in the page
    :param cursor: where to continue the listing from
    :returns: a page of the references
    :implements GetAllSubmodelElements-Reference: ``GET /submodel/submodel-elements/$reference``
    """
    return _get_all_submodel_elements_reference(
        server, limit=limit, cursor=cursor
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
    *,
    limit: Optional[int],
    cursor: Optional[str],
    level: Optional[aas_types.Level],
) -> _checks.Exchange[aas_types.GetPathItemsResult]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_get_all_submodel_elements_path(
            server.base_url,
            limit=limit,
            cursor=cursor,
            level=level,
        ),
        aas_client3_2.submodel._parse_get_all_submodel_elements_path,
    )


@icontract.require(lambda limit: limit is None or limit >= 1)
@_checks.checked_errors
def get_all_submodel_elements_path(
    server: http.Server,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
    level: Optional[aas_types.Level] = None,
) -> aas_types.GetPathItemsResult:
    """
    List a page of the ID-short paths of the elements of the submodel.

    :param server: where to send the request
    :param limit: maximum number of the paths in the page
    :param cursor: where to continue the listing from
    :param level: depth of the returned paths
    :returns: a page of the paths
    :implements GetAllSubmodelElements-Path: ``GET /submodel/submodel-elements/$path``
    """
    return _get_all_submodel_elements_path(
        server, limit=limit, cursor=cursor, level=level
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
    id_short_path: str,
    *,
    level: Optional[aas_types.Level],
    extent: Optional[aas_types.Extent],
) -> _checks.Exchange[aas_types.SubmodelElement]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_get_submodel_element_by_path(
            server.base_url,
            id_short_path,
            level=level,
            extent=extent,
        ),
        aas_client3_2.submodel._parse_get_submodel_element_by_path,
    )


@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def get_submodel_element_by_path(
    server: http.Server,
    id_short_path: str,
    *,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> aas_types.SubmodelElement:
    """
    Get the submodel element at the given ID-short path.

    :param server: where to send the request
    :param id_short_path: ID-short path of the element, such as ``Motor.Speed``
    :param level: depth of the returned element
    :param extent: whether to include the values of blobs
    :returns: the submodel element
    :implements GetSubmodelElementByPath: ``GET /submodel/submodel-elements/{idShortPath}``
    """
    return _get_submodel_element_by_path(
        server, id_short_path, level=level, extent=extent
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
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> _checks.Exchange[aas_types.SubmodelElement]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_post_submodel_element_by_path(
            server.base_url, id_short_path, submodel_element
        ),
        aas_client3_2.submodel._parse_post_submodel_element_by_path,
    )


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
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> aas_types.SubmodelElement:
    """
    Add a new submodel element as a child of the element at the given ID-short path.

    :param server: where to send the request
    :param id_short_path: ID-short path of the parent element
    :param submodel_element: the submodel element to be created
    :returns: the created submodel element, as stored by the server
    :implements PostSubmodelElementByPath: ``POST /submodel/submodel-elements/{idShortPath}``
    """
    return _post_submodel_element_by_path(server, id_short_path, submodel_element).value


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
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> _checks.Exchange[None]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_put_submodel_element_by_path(
            server.base_url, id_short_path, submodel_element
        ),
        aas_client3_2.submodel._parse_put_submodel_element_by_path,
    )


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
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> None:
    """
    Create or replace the submodel element at the given ID-short path.

    :param server: where to send the request
    :param id_short_path: ID-short path of the element
    :param submodel_element: the submodel element to be stored
    :implements PutSubmodelElementByPath: ``PUT /submodel/submodel-elements/{idShortPath}``
    """
    _put_submodel_element_by_path(server, id_short_path, submodel_element)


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
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> None:
    """
    Update the existing submodel element at the given ID-short path.

    :param server: where to send the request
    :param id_short_path: ID-short path of the element
    :param submodel_element: the submodel element with the updates
    :implements PatchSubmodelElementByPath: ``PATCH /submodel/submodel-elements/{idShortPath}``
    """
    _checks.exchange(
        server,
        aas_client3_2.submodel._build_patch_submodel_element_by_path(
            server.base_url, id_short_path, submodel_element
        ),
        aas_client3_2.submodel._parse_patch_submodel_element_by_path,
    )


@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def delete_submodel_element_by_path(server: http.Server, id_short_path: str) -> None:
    """
    Delete the submodel element at the given ID-short path.

    :param server: where to send the request
    :param id_short_path: ID-short path of the element
    :implements DeleteSubmodelElementByPath: ``DELETE /submodel/submodel-elements/{idShortPath}``
    """
    _checks.exchange(
        server,
        aas_client3_2.submodel._build_delete_submodel_element_by_path(
            server.base_url, id_short_path
        ),
        aas_client3_2.submodel._parse_delete_submodel_element_by_path,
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
    server: http.Server, id_short_path: str
) -> _checks.Exchange[aas_types.SubmodelElementMetadata]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_get_submodel_element_by_path_metadata(
            server.base_url, id_short_path
        ),
        aas_client3_2.submodel._parse_get_submodel_element_by_path_metadata,
    )


@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def get_submodel_element_by_path_metadata(
    server: http.Server, id_short_path: str
) -> aas_types.SubmodelElementMetadata:
    """
    Get the metadata of the submodel element at the given ID-short path.

    :param server: where to send the request
    :param id_short_path: ID-short path of the element, such as ``Motor.Speed``
    :returns: the metadata of the submodel element
    :implements GetSubmodelElementByPath-Metadata: ``GET /submodel/submodel-elements/{idShortPath}/$metadata``
    """
    return _get_submodel_element_by_path_metadata(server, id_short_path).value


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
    id_short_path: str,
    submodel_element_metadata: aas_types.SubmodelElementMetadata,
) -> None:
    """
    Update the metadata of the submodel element at the given ID-short path.

    :param server: where to send the request
    :param id_short_path: ID-short path of the element
    :param submodel_element_metadata: the new metadata of the submodel element
    :implements PatchSubmodelElementByPath-Metadata: ``PATCH /submodel/submodel-elements/{idShortPath}/$metadata``
    """
    _checks.exchange(
        server,
        aas_client3_2.submodel._build_patch_submodel_element_by_path_metadata(
            server.base_url,
            id_short_path,
            submodel_element_metadata,
        ),
        aas_client3_2.submodel._parse_patch_submodel_element_by_path_metadata,
    )


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
# NOTE (mristin):
# We do not check the modifier Level on the ValueOnly serialization. The JSON
# does not tell which nested object is a collection, and which is, say, a range
# or a blob, so we can not tell the children from the other fields without
# the stored content. The live tests check the Level instead.
def _get_submodel_element_by_path_value_only(
    server: http.Server,
    id_short_path: str,
    *,
    level: Optional[aas_types.Level],
    extent: Optional[aas_types.Extent],
) -> _checks.Exchange[aas_types.JsonValue]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_get_submodel_element_by_path_value_only(
            server.base_url,
            id_short_path,
            level=level,
            extent=extent,
        ),
        aas_client3_2.submodel._parse_get_submodel_element_by_path_value_only,
    )


@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def get_submodel_element_by_path_value_only(
    server: http.Server,
    id_short_path: str,
    *,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> aas_types.JsonValue:
    """
    Get the value of the submodel element at the given ID-short path.

    :param server: where to send the request
    :param id_short_path: ID-short path of the element, such as ``Motor.Speed``
    :param level: depth of the returned value
    :param extent: whether to include the values of blobs
    :returns: the value of the submodel element
    :implements GetSubmodelElementByPath-ValueOnly: ``GET /submodel/submodel-elements/{idShortPath}/$value``
    """
    return _get_submodel_element_by_path_value_only(
        server, id_short_path, level=level, extent=extent
    ).value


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
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> None:
    """
    Update the value of the submodel element at the given ID-short path.

    :param server: where to send the request
    :param id_short_path: ID-short path of the element
    :param submodel_element: the submodel element with the new value
    :implements PatchSubmodelElementByPath-ValueOnly: ``PATCH /submodel/submodel-elements/{idShortPath}/$value``
    """
    _checks.exchange(
        server,
        aas_client3_2.submodel._build_patch_submodel_element_by_path_value_only(
            server.base_url, id_short_path, submodel_element
        ),
        aas_client3_2.submodel._parse_patch_submodel_element_by_path_value_only,
    )


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda id_short_path, result:
    _checks.is_model_reference_to_element(
        result.value, None, id_short_path
    ),
    "The keys follow the submodel and the ID-short path",
)
# fmt: on
def _get_submodel_element_by_path_reference(
    server: http.Server, id_short_path: str
) -> _checks.Exchange[aas_types.Reference]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_get_submodel_element_by_path_reference(
            server.base_url, id_short_path
        ),
        aas_client3_2.submodel._parse_get_submodel_element_by_path_reference,
    )


@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def get_submodel_element_by_path_reference(
    server: http.Server, id_short_path: str
) -> aas_types.Reference:
    """
    Get a reference to the submodel element at the given ID-short path.

    :param server: where to send the request
    :param id_short_path: ID-short path of the element, such as ``Motor.Speed``
    :returns: the reference to the submodel element
    :implements GetSubmodelElementByPath-Reference: ``GET /submodel/submodel-elements/{idShortPath}/$reference``
    """
    return _get_submodel_element_by_path_reference(server, id_short_path).value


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
    id_short_path: str,
    *,
    level: Optional[aas_types.Level],
) -> _checks.Exchange[List[str]]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_get_submodel_element_by_path_path(
            server.base_url, id_short_path, level=level
        ),
        aas_client3_2.submodel._parse_get_submodel_element_by_path_path,
    )


@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def get_submodel_element_by_path_path(
    server: http.Server,
    id_short_path: str,
    *,
    level: Optional[aas_types.Level] = None,
) -> List[str]:
    """
    List the ID-short paths of the submodel element and of its descendants.

    :param server: where to send the request
    :param id_short_path: ID-short path of the element, such as ``Motor.Speed``
    :param level: depth of the returned paths
    :returns: the paths
    :implements GetSubmodelElementByPath-Path: ``GET /submodel/submodel-elements/{idShortPath}/$path``
    """
    return _get_submodel_element_by_path_path(server, id_short_path, level=level).value


@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@contextlib.contextmanager
@_checks.checked_errors
def get_file_by_path(
    server: http.Server, id_short_path: str
) -> Iterator[http.Download]:
    """
    Download the content of the file element at the given ID-short path.

    The download is checked before it is given, since its content is streamed.

    :param server: where to send the request
    :param id_short_path: ID-short path of the file element, such as ``Manual``
    :yields: the download, valid only within the context
    :implements GetFileByPath: ``GET /submodel/submodel-elements/{idShortPath}/attachment``
    """
    with aas_client3_2.submodel.get_file_by_path(server, id_short_path) as download:
        yield _checks.checked_download(download)


def _put_file_by_path(
    server: http.Server,
    id_short_path: str,
    content: Union[bytes, IO[bytes]],
    *,
    file_name: Optional[str],
    content_type: Optional[str],
) -> _checks.Exchange[None]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_put_file_by_path(
            server.base_url,
            id_short_path,
            content,
            file_name=file_name,
            content_type=content_type,
        ),
        aas_client3_2.submodel._parse_put_file_by_path,
    )


@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def put_file_by_path(
    server: http.Server,
    id_short_path: str,
    content: Union[bytes, IO[bytes]],
    *,
    file_name: Optional[str] = None,
    content_type: Optional[str] = None,
) -> None:
    """
    Upload the content of the file element at the given ID-short path.

    :param server: where to send the request
    :param id_short_path: ID-short path of the file element, such as ``Manual``
    :param content: content of the file
    :param file_name: if set, the name of the file
    :param content_type: if set, the content type of the file
    :implements PutFileByPath: ``PUT /submodel/submodel-elements/{idShortPath}/attachment``
    """
    _put_file_by_path(
        server,
        id_short_path,
        content,
        file_name=file_name,
        content_type=content_type,
    )


def _delete_file_by_path(
    server: http.Server, id_short_path: str
) -> _checks.Exchange[None]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_delete_file_by_path(
            server.base_url, id_short_path
        ),
        aas_client3_2.submodel._parse_delete_file_by_path,
    )


@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def delete_file_by_path(server: http.Server, id_short_path: str) -> None:
    """
    Delete the content of the file element at the given ID-short path.

    :param server: where to send the request
    :param id_short_path: ID-short path of the file element, such as ``Manual``
    :implements DeleteFileByPath: ``DELETE /submodel/submodel-elements/{idShortPath}/attachment``
    """
    _delete_file_by_path(server, id_short_path)


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
def _invoke_operation(
    server: http.Server,
    id_short_path: str,
    operation_request: aas_types.OperationRequest,
) -> _checks.Exchange[aas_types.OperationResult]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_invoke_operation(
            server.base_url, id_short_path, operation_request
        ),
        aas_client3_2.submodel._parse_invoke_operation,
    )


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
    id_short_path: str,
    operation_request: aas_types.OperationRequest,
) -> aas_types.OperationResult:
    """
    Invoke the operation at the given ID-short path, and wait for its result.

    :param server: where to send the request
    :param id_short_path: ID-short path of the operation, such as ``Control.Start``
    :param operation_request: the input and in-output arguments
    :returns: the result of the operation
    :implements InvokeOperation: ``POST /submodel/submodel-elements/{idShortPath}/invoke``
    """
    return _invoke_operation(server, id_short_path, operation_request).value


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
def _invoke_operation_sync_value_only(
    server: http.Server,
    id_short_path: str,
    operation_request: aas_types.OperationRequestValueOnly,
) -> _checks.Exchange[aas_types.OperationResultValueOnly]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_invoke_operation_sync_value_only(
            server.base_url, id_short_path, operation_request
        ),
        aas_client3_2.submodel._parse_invoke_operation_sync_value_only,
    )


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
def invoke_operation_sync_value_only(
    server: http.Server,
    id_short_path: str,
    operation_request: aas_types.OperationRequestValueOnly,
) -> aas_types.OperationResultValueOnly:
    """
    Invoke the operation with the arguments in Value-Only, and wait for its result.

    :param server: where to send the request
    :param id_short_path: ID-short path of the operation, such as ``Control.Start``
    :param operation_request: the input and in-output arguments
    :returns: the result of the operation
    :implements InvokeOperationSync-ValueOnly: ``POST /submodel/submodel-elements/{idShortPath}/invoke/$value``
    """
    return _invoke_operation_sync_value_only(
        server, id_short_path, operation_request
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
    id_short_path: str,
    operation_request: aas_types.OperationRequestAsync,
) -> _checks.Exchange[aas_types.OperationHandle]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_invoke_operation_async(
            server.base_url, id_short_path, operation_request
        ),
        aas_client3_2.submodel._parse_invoke_operation_async,
    )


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
    id_short_path: str,
    operation_request: aas_types.OperationRequestAsync,
) -> aas_types.OperationHandle:
    """
    Start the operation at the given ID-short path on the server, and return at once.

    :param server: where to send the request
    :param id_short_path: ID-short path of the operation, such as ``Control.Start``
    :param operation_request: the arguments, and how long the client waits at most
    :returns: the handle of the invocation
    :implements InvokeOperationAsync: ``POST /submodel/submodel-elements/{idShortPath}/invoke-async``
    """
    return _invoke_operation_async(server, id_short_path, operation_request).value


@icontract.ensure(
    lambda result: _checks.has_status_location(
        result.response, _invocation.STATUS_SEGMENT
    ),
    "The location of the status ends with /operation-status/{handleId}",
)
@icontract.ensure(lambda result: _checks.verifies(result.value))
def _invoke_operation_async_value_only(
    server: http.Server,
    id_short_path: str,
    operation_request: aas_types.OperationRequestAsyncValueOnly,
) -> _checks.Exchange[aas_types.OperationHandle]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_invoke_operation_async_value_only(
            server.base_url, id_short_path, operation_request
        ),
        aas_client3_2.submodel._parse_invoke_operation_async_value_only,
    )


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
    id_short_path: str,
    operation_request: aas_types.OperationRequestAsyncValueOnly,
) -> aas_types.OperationHandle:
    """
    Start the operation with the arguments in Value-Only, and return at once.

    :param server: where to send the request
    :param id_short_path: ID-short path of the operation, such as ``Control.Start``
    :param operation_request: the arguments, and how long the client waits at most
    :returns: the handle of the invocation
    :implements InvokeOperationAsync-ValueOnly: ``POST /submodel/submodel-elements/{idShortPath}/invoke-async/$value``
    """
    return _invoke_operation_async_value_only(
        server, id_short_path, operation_request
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
    server: http.Server, id_short_path: str, handle_id: str
) -> _checks.Exchange[Union[aas_types.BaseOperationResult, str]]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_get_operation_async_status(
            server.base_url, id_short_path, handle_id
        ),
        aas_client3_2.submodel._parse_get_operation_async_status,
    )


@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@icontract.require(lambda handle_id: http.is_single_segment(handle_id))
@_checks.checked_errors
def get_operation_async_status(
    server: http.Server, id_short_path: str, handle_id: str
) -> aas_types.BaseOperationResult:
    """
    Get the status of the asynchronous invocation with the given handle.

    If the transport does not follow the redirect to the result, the testing client
    follows it, as the client does, and checks the result.

    :param server: where to send the request
    :param id_short_path: ID-short path of the operation, such as ``Control.Start``
    :param handle_id: handle as given by :py:func:`invoke_operation_async`
    :returns: the status of the invocation
    :implements GetOperationAsyncStatus: ``GET /submodel/submodel-elements/{idShortPath}/operation-status/{handleId}``
    """
    status = _get_operation_async_status(server, id_short_path, handle_id)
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
    server: http.Server, id_short_path: str, handle_id: str
) -> _checks.Exchange[aas_types.OperationResult]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_get_operation_async_result(
            server.base_url, id_short_path, handle_id
        ),
        aas_client3_2.submodel._parse_get_operation_async_result,
    )


@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@icontract.require(lambda handle_id: http.is_single_segment(handle_id))
@_checks.checked_errors
def get_operation_async_result(
    server: http.Server, id_short_path: str, handle_id: str
) -> aas_types.OperationResult:
    """
    Get the result of the finished asynchronous invocation with the given handle.

    :param server: where to send the request
    :param id_short_path: ID-short path of the operation, such as ``Control.Start``
    :param handle_id: handle as given by :py:func:`invoke_operation_async`
    :returns: the result of the operation
    :implements GetOperationAsyncResult: ``GET /submodel/submodel-elements/{idShortPath}/operation-results/{handleId}``
    """
    return _get_operation_async_result(server, id_short_path, handle_id).value


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(lambda result: _checks.is_finished(result.value.execution_state))
def _get_operation_async_result_value_only(
    server: http.Server, id_short_path: str, handle_id: str
) -> _checks.Exchange[aas_types.OperationResultValueOnly]:
    return _checks.exchange(
        server,
        aas_client3_2.submodel._build_get_operation_async_result_value_only(
            server.base_url, id_short_path, handle_id
        ),
        aas_client3_2.submodel._parse_get_operation_async_result_value_only,
    )


@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@icontract.require(lambda handle_id: http.is_single_segment(handle_id))
@_checks.checked_errors
def get_operation_async_result_value_only(
    server: http.Server, id_short_path: str, handle_id: str
) -> aas_types.OperationResultValueOnly:
    """
    Get the result of the finished asynchronous invocation in Value-Only.

    :param server: where to send the request
    :param id_short_path: ID-short path of the operation, such as ``Control.Start``
    :param handle_id: handle as given by :py:func:`invoke_operation_async`
    :returns: the result of the operation
    :implements GetOperationAsyncResult-ValueOnly: ``GET /submodel/submodel-elements/{idShortPath}/operation-results/{handleId}/$value``
    """
    return _get_operation_async_result_value_only(
        server, id_short_path, handle_id
    ).value
