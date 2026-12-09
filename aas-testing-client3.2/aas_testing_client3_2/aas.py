# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Asset Administration Shell API.

This module mirrors :py:mod:`aas_client3_2.aas` with the same function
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

from aas_client3_2 import _invocation
from aas_client3_2 import aas
from aas_client3_2 import errors
from aas_client3_2 import http

from aas_testing_client3_2 import _checks


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
def _get_asset_administration_shell(
    server: http.Server,
) -> _checks.Exchange[aas_types.AssetAdministrationShell]:
    return _checks.exchange(
        server,
        aas._build_get_asset_administration_shell(server.base_url),
        aas._parse_get_asset_administration_shell,
    )


@_checks.checked_errors
def get_asset_administration_shell(
    server: http.Server,
) -> aas_types.AssetAdministrationShell:
    """
    Get the Asset Administration Shell.

    :param server: where to send the request
    :returns: the shell
    :implements GetAssetAdministrationShell: ``GET /aas``
    """
    return _get_asset_administration_shell(server).value


# fmt: off
@icontract.ensure(
    lambda asset_administration_shell, result:
    result.response.status_code != 201
    or _checks.body_is_same(
        result.response,
        aas_jsonization.asset_administration_shell_from_jsonable,
        asset_administration_shell,
    )
)
# fmt: on
def _put_asset_administration_shell(
    server: http.Server,
    asset_administration_shell: aas_types.AssetAdministrationShell,
) -> _checks.Exchange[None]:
    return _checks.exchange(
        server,
        aas._build_put_asset_administration_shell(
            server.base_url, asset_administration_shell
        ),
        aas._parse_put_asset_administration_shell,
        location_on_201=False,
    )


@icontract.require(
    lambda asset_administration_shell: _checks.verifies(asset_administration_shell)
)
@icontract.snapshot(
    lambda asset_administration_shell: _checks.frozen(asset_administration_shell)
)
@icontract.ensure(
    lambda OLD, asset_administration_shell: _checks.unchanged(
        OLD.asset_administration_shell, asset_administration_shell
    ),
    "The client does not change the argument asset_administration_shell",
)
@_checks.checked_errors
def put_asset_administration_shell(
    server: http.Server,
    asset_administration_shell: aas_types.AssetAdministrationShell,
) -> None:
    """
    Create or replace the Asset Administration Shell.

    :param server: where to send the request
    :param asset_administration_shell: the shell to be stored
    :implements PutAssetAdministrationShell: ``PUT /aas``
    """
    _put_asset_administration_shell(server, asset_administration_shell)


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda result:
    _checks.is_model_reference_to(
        result.value,
        aas_types.KeyTypes.ASSET_ADMINISTRATION_SHELL,
        None,
    )
)
# fmt: on
def _get_asset_administration_shell_reference(
    server: http.Server,
) -> _checks.Exchange[aas_types.Reference]:
    return _checks.exchange(
        server,
        aas._build_get_asset_administration_shell_reference(server.base_url),
        aas._parse_get_asset_administration_shell_reference,
    )


@_checks.checked_errors
def get_asset_administration_shell_reference(
    server: http.Server,
) -> aas_types.Reference:
    """
    Get a reference to the Asset Administration Shell.

    :param server: where to send the request
    :returns: the reference to the shell
    :implements GetAssetAdministrationShell-Reference: ``GET /aas/$reference``
    """
    return _get_asset_administration_shell_reference(server).value


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
def _get_asset_information(
    server: http.Server,
) -> _checks.Exchange[aas_types.AssetInformation]:
    return _checks.exchange(
        server,
        aas._build_get_asset_information(server.base_url),
        aas._parse_get_asset_information,
    )


@_checks.checked_errors
def get_asset_information(server: http.Server) -> aas_types.AssetInformation:
    """
    Get the asset information of the Asset Administration Shell.

    :param server: where to send the request
    :returns: the asset information
    :implements GetAssetInformation: ``GET /aas/asset-information``
    """
    return _get_asset_information(server).value


@icontract.require(lambda asset_information: _checks.verifies(asset_information))
@icontract.snapshot(lambda asset_information: _checks.frozen(asset_information))
@icontract.ensure(
    lambda OLD, asset_information: _checks.unchanged(
        OLD.asset_information, asset_information
    ),
    "The client does not change the argument asset_information",
)
@_checks.checked_errors
def put_asset_information(
    server: http.Server,
    asset_information: aas_types.AssetInformation,
) -> None:
    """
    Replace the asset information of the Asset Administration Shell.

    :param server: where to send the request
    :param asset_information: the new asset information
    :implements PutAssetInformation: ``PUT /aas/asset-information``
    """
    _checks.exchange(
        server,
        aas._build_put_asset_information(server.base_url, asset_information),
        aas._parse_put_asset_information,
    )


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
# fmt: on
def _get_all_submodel_references(
    server: http.Server,
    *,
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[aas_types.GetReferencesResult]:
    return _checks.exchange(
        server,
        aas._build_get_all_submodel_references(
            server.base_url, limit=limit, cursor=cursor
        ),
        aas._parse_get_all_submodel_references,
    )


@icontract.require(lambda limit: limit is None or limit >= 1)
@_checks.checked_errors
def get_all_submodel_references(
    server: http.Server,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> aas_types.GetReferencesResult:
    """
    List a page of the submodel references of the Asset Administration Shell.

    :param server: where to send the request
    :param limit: maximum number of the references in the page
    :param cursor: where to continue the listing from
    :returns: a page of the submodel references
    :implements GetAllSubmodelReferences: ``GET /aas/submodel-refs``
    """
    return _get_all_submodel_references(server, limit=limit, cursor=cursor).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_location(result.response))
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(
    lambda submodel_reference, result:
    _checks.same(submodel_reference, result.value)
)
# fmt: on
def _post_submodel_reference(
    server: http.Server, submodel_reference: aas_types.Reference
) -> _checks.Exchange[aas_types.Reference]:
    return _checks.exchange(
        server,
        aas._build_post_submodel_reference(server.base_url, submodel_reference),
        aas._parse_post_submodel_reference,
    )


@icontract.require(lambda submodel_reference: _checks.verifies(submodel_reference))
@icontract.snapshot(lambda submodel_reference: _checks.frozen(submodel_reference))
@icontract.ensure(
    lambda OLD, submodel_reference: _checks.unchanged(
        OLD.submodel_reference, submodel_reference
    ),
    "The client does not change the argument submodel_reference",
)
@_checks.checked_errors
def post_submodel_reference(
    server: http.Server, submodel_reference: aas_types.Reference
) -> aas_types.Reference:
    """
    Add a submodel reference to the Asset Administration Shell.

    :param server: where to send the request
    :param submodel_reference: reference to the submodel
    :returns: the created submodel reference, as stored by the server
    :implements PostSubmodelReference: ``POST /aas/submodel-refs``
    """
    return _post_submodel_reference(server, submodel_reference).value


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@_checks.checked_errors
def delete_submodel_reference(server: http.Server, submodel_identifier: str) -> None:
    """
    Remove the reference to the submodel from the Asset Administration Shell.

    The submodel itself is not deleted.

    :param server: where to send the request
    :param submodel_identifier: identifier of the referenced submodel
    :implements DeleteSubmodelReference: ``DELETE /aas/submodel-refs/{submodelIdentifier}``
    """
    _checks.exchange(
        server,
        aas._build_delete_submodel_reference(server.base_url, submodel_identifier),
        aas._parse_delete_submodel_reference,
    )


@contextlib.contextmanager
@_checks.checked_errors
def get_thumbnail(server: http.Server) -> Iterator[http.Download]:
    """
    Download the thumbnail of the asset of the Asset Administration Shell.

    The download is checked before it is given, since its content is streamed.

    :param server: where to send the request
    :yields: the download, valid only within the context
    :implements GetThumbnail: ``GET /aas/asset-information/thumbnail``
    """
    with aas.get_thumbnail(server) as download:
        yield _checks.checked_download(download)


@_checks.checked_errors
def put_thumbnail(
    server: http.Server,
    content: Union[bytes, IO[bytes]],
    *,
    file_name: Optional[str] = None,
    content_type: Optional[str] = None,
) -> None:
    """
    Upload the thumbnail of the asset of the Asset Administration Shell.

    :param server: where to send the request
    :param content: content of the thumbnail
    :param file_name: if set, the name of the file
    :param content_type: if set, the content type of the thumbnail
    :implements PutThumbnail: ``PUT /aas/asset-information/thumbnail``
    """
    _checks.exchange(
        server,
        aas._build_put_thumbnail(
            server.base_url,
            content,
            file_name=file_name,
            content_type=content_type,
        ),
        aas._parse_put_thumbnail,
    )


@_checks.checked_errors
def delete_thumbnail(server: http.Server) -> None:
    """
    Delete the thumbnail of the asset of the Asset Administration Shell.

    :param server: where to send the request
    :implements DeleteThumbnail: ``DELETE /aas/asset-information/thumbnail``
    """
    _checks.exchange(
        server,
        aas._build_delete_thumbnail(server.base_url),
        aas._parse_delete_thumbnail,
    )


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
        aas._build_get_submodel_by_id(
            server.base_url,
            submodel_identifier,
            level=level,
            extent=extent,
        ),
        aas._parse_get_submodel_by_id,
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
    :implements GetSubmodelById_AAS: ``GET /aas/submodels/{submodelIdentifier}``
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
    server: http.Server,
    submodel_identifier: str,
    submodel: aas_types.Submodel,
) -> _checks.Exchange[None]:
    return _checks.exchange(
        server,
        aas._build_put_submodel_by_id(server.base_url, submodel_identifier, submodel),
        aas._parse_put_submodel_by_id,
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
    server: http.Server,
    submodel_identifier: str,
    submodel: aas_types.Submodel,
) -> None:
    """
    Create or replace the submodel with the given identifier.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param submodel: the submodel to be stored
    :implements PutSubmodelById_AAS: ``PUT /aas/submodels/{submodelIdentifier}``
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
    server: http.Server,
    submodel_identifier: str,
    submodel: aas_types.Submodel,
) -> None:
    """
    Update the existing submodel with the given identifier.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param submodel: the submodel with the updates
    :implements PatchSubmodelById_AAS: ``PATCH /aas/submodels/{submodelIdentifier}``
    """
    _checks.exchange(
        server,
        aas._build_patch_submodel_by_id(server.base_url, submodel_identifier, submodel),
        aas._parse_patch_submodel_by_id,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@_checks.checked_errors
def delete_submodel_by_id(server: http.Server, submodel_identifier: str) -> None:
    """
    Delete the submodel with the given identifier.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :implements DeleteSubmodelById_AAS: ``DELETE /aas/submodels/{submodelIdentifier}``
    """
    _checks.exchange(
        server,
        aas._build_delete_submodel_by_id(server.base_url, submodel_identifier),
        aas._parse_delete_submodel_by_id,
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
        aas._build_get_submodel_by_id_metadata(server.base_url, submodel_identifier),
        aas._parse_get_submodel_by_id_metadata,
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
    :implements GetSubmodelById-Metadata_AAS: ``GET /aas/submodels/{submodelIdentifier}/$metadata``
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
def patch_submode_by_id_metadata(
    server: http.Server,
    submodel_identifier: str,
    submodel_metadata: aas_types.SubmodelMetadata,
) -> None:
    """
    Update the metadata of the submodel with the given identifier.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param submodel_metadata: the new metadata of the submodel
    :implements PatchSubmodeByIdMetadata_AAS: ``PATCH /aas/submodels/{submodelIdentifier}/$metadata``
    """
    _checks.exchange(
        server,
        aas._build_patch_submode_by_id_metadata(
            server.base_url, submodel_identifier, submodel_metadata
        ),
        aas._parse_patch_submode_by_id_metadata,
    )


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
        aas._build_get_submodel_by_id_value_only(
            server.base_url,
            submodel_identifier,
            level=level,
            extent=extent,
        ),
        aas._parse_get_submodel_by_id_value_only,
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
    :implements GetSubmodelById-ValueOnly_AAS: ``GET /aas/submodels/{submodelIdentifier}/$value``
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
    server: http.Server,
    submodel_identifier: str,
    submodel: aas_types.Submodel,
) -> None:
    """
    Update the values of the submodel with the given identifier.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param submodel: the submodel with the new values
    :implements PatchSubmodelById-ValueOnly_AAS: ``PATCH /aas/submodels/{submodelIdentifier}/$value``
    """
    _checks.exchange(
        server,
        aas._build_patch_submodel_by_id_value_only(
            server.base_url, submodel_identifier, submodel
        ),
        aas._parse_patch_submodel_by_id_value_only,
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
        aas._build_get_submodel_by_id_reference(server.base_url, submodel_identifier),
        aas._parse_get_submodel_by_id_reference,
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
    :implements GetSubmodelById-Reference_AAS: ``GET /aas/submodels/{submodelIdentifier}/$reference``
    """
    return _get_submodel_by_id_reference(server, submodel_identifier).value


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
        aas._build_get_submodel_by_id_path(
            server.base_url, submodel_identifier, level=level
        ),
        aas._parse_get_submodel_by_id_path,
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
    :implements GetSubmodelById-Path_AAS: ``GET /aas/submodels/{submodelIdentifier}/$path``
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
        aas._build_get_all_submodel_elements(
            server.base_url,
            submodel_identifier,
            limit=limit,
            cursor=cursor,
            level=level,
            extent=extent,
        ),
        aas._parse_get_all_submodel_elements,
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
    :implements GetAllSubmodelElements_AAS: ``GET /aas/submodels/{submodelIdentifier}/submodel-elements``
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
        aas._build_post_submodel_element(
            server.base_url, submodel_identifier, submodel_element
        ),
        aas._parse_post_submodel_element,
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
    :implements PostSubmodelElement_AAS: ``POST /aas/submodels/{submodelIdentifier}/submodel-elements``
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
        aas._build_get_all_submodel_elements_metadata(
            server.base_url,
            submodel_identifier,
            limit=limit,
            cursor=cursor,
        ),
        aas._parse_get_all_submodel_elements_metadata,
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
    :implements GetAllSubmodelElements-Metadata_AAS: ``GET /aas/submodels/{submodelIdentifier}/submodel-elements/$metadata``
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
        aas._build_get_all_submodel_elements_value_only(
            server.base_url,
            submodel_identifier,
            limit=limit,
            cursor=cursor,
            level=level,
            extent=extent,
        ),
        aas._parse_get_all_submodel_elements_value_only,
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
    :implements GetAllSubmodelElements-ValueOnly_AAS: ``GET /aas/submodels/{submodelIdentifier}/submodel-elements/$value``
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
        aas._build_get_all_submodel_elements_reference(
            server.base_url,
            submodel_identifier,
            limit=limit,
            cursor=cursor,
        ),
        aas._parse_get_all_submodel_elements_reference,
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
    :implements GetAllSubmodelElementsReference_AAS: ``GET /aas/submodels/{submodelIdentifier}/submodel-elements/$reference``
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
        aas._build_get_all_submodel_elements_path(
            server.base_url,
            submodel_identifier,
            limit=limit,
            cursor=cursor,
            level=level,
        ),
        aas._parse_get_all_submodel_elements_path,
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
    :implements GetAllSubmodelElementsPath_AAS: ``GET /aas/submodels/{submodelIdentifier}/submodel-elements/$path``
    """
    return _get_all_submodel_elements_path(
        server,
        submodel_identifier,
        limit=limit,
        cursor=cursor,
        level=level,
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
        aas._build_get_submodel_element_by_path(
            server.base_url,
            submodel_identifier,
            id_short_path,
            level=level,
            extent=extent,
        ),
        aas._parse_get_submodel_element_by_path,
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
    :implements GetSubmodelElementByPath_AAS: ``GET /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}``
    """
    return _get_submodel_element_by_path(
        server,
        submodel_identifier,
        id_short_path,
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
def _post_submodel_element_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> _checks.Exchange[aas_types.SubmodelElement]:
    return _checks.exchange(
        server,
        aas._build_post_submodel_element_by_path(
            server.base_url,
            submodel_identifier,
            id_short_path,
            submodel_element,
        ),
        aas._parse_post_submodel_element_by_path,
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
    :implements PostSubmodelElementByPath_AAS: ``POST /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}``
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
        aas._build_put_submodel_element_by_path(
            server.base_url,
            submodel_identifier,
            id_short_path,
            submodel_element,
        ),
        aas._parse_put_submodel_element_by_path,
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
    :implements PutSubmodelElementByPath_AAS: ``PUT /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}``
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
def patch_submodel_element_value_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
    *,
    level: Optional[aas_types.Level] = None,
) -> None:
    """
    Update the existing submodel element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the element
    :param submodel_element: the submodel element with the updates
    :param level: depth of the update
    :implements PatchSubmodelElementValueByPath_AAS: ``PATCH /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}``
    """
    _checks.exchange(
        server,
        aas._build_patch_submodel_element_value_by_path(
            server.base_url,
            submodel_identifier,
            id_short_path,
            submodel_element,
            level=level,
        ),
        aas._parse_patch_submodel_element_value_by_path,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def delete_submodel_element_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
) -> None:
    """
    Delete the submodel element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the element
    :implements DeleteSubmodelElementByPath_AAS: ``DELETE /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}``
    """
    _checks.exchange(
        server,
        aas._build_delete_submodel_element_by_path(
            server.base_url, submodel_identifier, id_short_path
        ),
        aas._parse_delete_submodel_element_by_path,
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
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
) -> _checks.Exchange[aas_types.SubmodelElementMetadata]:
    return _checks.exchange(
        server,
        aas._build_get_submodel_element_by_path_metadata(
            server.base_url, submodel_identifier, id_short_path
        ),
        aas._parse_get_submodel_element_by_path_metadata,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def get_submodel_element_by_path_metadata(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
) -> aas_types.SubmodelElementMetadata:
    """
    Get the metadata of the submodel element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the element, such as ``Motor.Speed``
    :returns: the metadata of the submodel element
    :implements GetSubmodelElementByPath-Metadata_AAS: ``GET /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/$metadata``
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
def patch_submodel_element_value_by_path_metadata(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element_metadata: aas_types.SubmodelElementMetadata,
    *,
    level: Optional[aas_types.Level] = None,
) -> None:
    """
    Update the metadata of the submodel element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the element
    :param submodel_element_metadata: the new metadata of the submodel element
    :param level: depth of the submodel element in the request
    :implements PatchSubmodelElementValueByPath-Metadata_AAS: ``PATCH /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/$metadata``
    """
    _checks.exchange(
        server,
        aas._build_patch_submodel_element_value_by_path_metadata(
            server.base_url,
            submodel_identifier,
            id_short_path,
            submodel_element_metadata,
            level=level,
        ),
        aas._parse_patch_submodel_element_value_by_path_metadata,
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
) -> _checks.Exchange[aas_types.JsonValue]:
    return _checks.exchange(
        server,
        aas._build_get_submodel_element_by_path_value_only(
            server.base_url,
            submodel_identifier,
            id_short_path,
            level=level,
        ),
        aas._parse_get_submodel_element_by_path_value_only,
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
) -> aas_types.JsonValue:
    """
    Get the value of the submodel element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the element, such as ``Motor.Speed``
    :param level: depth of the returned value
    :returns: the value of the submodel element
    :implements GetSubmodelElementByPath-ValueOnly_AAS: ``GET /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/$value``
    """
    return _get_submodel_element_by_path_value_only(
        server,
        submodel_identifier,
        id_short_path,
        level=level,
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
def patch_submodel_element_value_by_path_value_only(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
    *,
    level: Optional[aas_types.Level] = None,
) -> None:
    """
    Update the value of the submodel element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the element
    :param submodel_element: the submodel element with the new value
    :param level: depth of the update
    :implements PatchSubmodelElementValueByPathValueOnly_AAS: ``PATCH /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/$value``
    """
    _checks.exchange(
        server,
        aas._build_patch_submodel_element_value_by_path_value_only(
            server.base_url,
            submodel_identifier,
            id_short_path,
            submodel_element,
            level=level,
        ),
        aas._parse_patch_submodel_element_value_by_path_value_only,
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
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
) -> _checks.Exchange[aas_types.Reference]:
    return _checks.exchange(
        server,
        aas._build_get_submodel_element_by_path_reference(
            server.base_url, submodel_identifier, id_short_path
        ),
        aas._parse_get_submodel_element_by_path_reference,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def get_submodel_element_by_path_reference(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
) -> aas_types.Reference:
    """
    Get a reference to the submodel element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the element, such as ``Motor.Speed``
    :returns: the reference to the submodel element
    :implements GetSubmodelElementByPath-Reference_AAS: ``GET /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/$reference``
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
        aas._build_get_submodel_element_by_path_path(
            server.base_url,
            submodel_identifier,
            id_short_path,
            level=level,
        ),
        aas._parse_get_submodel_element_by_path_path,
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
    :implements GetSubmodelElementByPath-Path_AAS: ``GET /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/$path``
    """
    return _get_submodel_element_by_path_path(
        server, submodel_identifier, id_short_path, level=level
    ).value


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@contextlib.contextmanager
@_checks.checked_errors
def get_file_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
) -> Iterator[http.Download]:
    """
    Download the content of the file element at the given ID-short path.

    The download is checked before it is given, since its content is streamed.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the file element, such as ``Manual``
    :yields: the download, valid only within the context
    :implements GetFileByPath_AAS: ``GET /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/attachment``
    """
    with aas.get_file_by_path(server, submodel_identifier, id_short_path) as download:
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
        aas._build_put_file_by_path(
            server.base_url,
            submodel_identifier,
            id_short_path,
            content,
            file_name=file_name,
            content_type=content_type,
        ),
        aas._parse_put_file_by_path,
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
    :implements PutFileByPath_AAS: ``PUT /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/attachment``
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
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
) -> _checks.Exchange[None]:
    return _checks.exchange(
        server,
        aas._build_delete_file_by_path(
            server.base_url, submodel_identifier, id_short_path
        ),
        aas._parse_delete_file_by_path,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@_checks.checked_errors
def delete_file_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
) -> None:
    """
    Delete the content of the file element at the given ID-short path.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the file element, such as ``Manual``
    :implements DeleteFileByPath_AAS: ``DELETE /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/attachment``
    """
    _delete_file_by_path(server, submodel_identifier, id_short_path)


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
def _invoke_operation_sync(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    operation_request: aas_types.OperationRequest,
) -> _checks.Exchange[aas_types.OperationResult]:
    return _checks.exchange(
        server,
        aas._build_invoke_operation_sync(
            server.base_url,
            submodel_identifier,
            id_short_path,
            operation_request,
        ),
        aas._parse_invoke_operation_sync,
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
def invoke_operation_sync(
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
    :implements InvokeOperationSync_AAS: ``POST /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/invoke``
    """
    return _invoke_operation_sync(
        server, submodel_identifier, id_short_path, operation_request
    ).value


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
def _invoke_operation_sync_value_only(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    operation_request: aas_types.OperationRequestValueOnly,
) -> _checks.Exchange[aas_types.OperationResultValueOnly]:
    return _checks.exchange(
        server,
        aas._build_invoke_operation_sync_value_only(
            server.base_url,
            submodel_identifier,
            id_short_path,
            operation_request,
        ),
        aas._parse_invoke_operation_sync_value_only,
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
def invoke_operation_sync_value_only(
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
    :implements InvokeOperationSync-ValueOnly_AAS: ``POST /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/invoke/$value``
    """
    return _invoke_operation_sync_value_only(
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
        aas._build_invoke_operation_async(
            server.base_url,
            submodel_identifier,
            id_short_path,
            operation_request,
        ),
        aas._parse_invoke_operation_async,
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
    :implements InvokeOperationAsync_AAS: ``POST /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/invoke-async``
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
        aas._build_invoke_operation_async_value_only(
            server.base_url,
            submodel_identifier,
            id_short_path,
            operation_request,
        ),
        aas._parse_invoke_operation_async_value_only,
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
    :implements InvokeOperationAsync-ValueOnly_AAS: ``POST /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/invoke-async/$value``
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
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    handle_id: str,
) -> _checks.Exchange[Union[aas_types.BaseOperationResult, str]]:
    return _checks.exchange(
        server,
        aas._build_get_operation_async_status(
            server.base_url,
            submodel_identifier,
            id_short_path,
            handle_id,
        ),
        aas._parse_get_operation_async_status,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@icontract.require(lambda handle_id: http.is_single_segment(handle_id))
@_checks.checked_errors
def get_operation_async_status(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    handle_id: str,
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
    :implements GetOperationAsyncStatus_AAS: ``GET /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/operation-status/{handleId}``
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
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    handle_id: str,
) -> _checks.Exchange[aas_types.OperationResult]:
    return _checks.exchange(
        server,
        aas._build_get_operation_async_result(
            server.base_url,
            submodel_identifier,
            id_short_path,
            handle_id,
        ),
        aas._parse_get_operation_async_result,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@icontract.require(lambda handle_id: http.is_single_segment(handle_id))
@_checks.checked_errors
def get_operation_async_result(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    handle_id: str,
) -> aas_types.OperationResult:
    """
    Get the result of the finished asynchronous invocation with the given handle.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the operation, such as ``Control.Start``
    :param handle_id: handle as given by :py:func:`invoke_operation_async`
    :returns: the result of the operation
    :implements GetOperationAsyncResult_AAS: ``GET /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/operation-results/{handleId}``
    """
    return _get_operation_async_result(
        server, submodel_identifier, id_short_path, handle_id
    ).value


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(lambda result: _checks.is_finished(result.value.execution_state))
def _get_operation_async_result_value_only(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    handle_id: str,
) -> _checks.Exchange[aas_types.OperationResultValueOnly]:
    return _checks.exchange(
        server,
        aas._build_get_operation_async_result_value_only(
            server.base_url,
            submodel_identifier,
            id_short_path,
            handle_id,
        ),
        aas._parse_get_operation_async_result_value_only,
    )


@icontract.require(lambda submodel_identifier: len(submodel_identifier) > 0)
@icontract.require(lambda id_short_path: http.is_single_segment(id_short_path))
@icontract.require(lambda handle_id: http.is_single_segment(handle_id))
@_checks.checked_errors
def get_operation_async_result_value_only(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    handle_id: str,
) -> aas_types.OperationResultValueOnly:
    """
    Get the result of the finished asynchronous invocation in Value-Only.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the operation, such as ``Control.Start``
    :param handle_id: handle as given by :py:func:`invoke_operation_async`
    :returns: the result of the operation
    :implements GetOperationAsyncResult-ValueOnly_AAS: ``GET /aas/submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/operation-results/{handleId}/$value``
    """
    return _get_operation_async_result_value_only(
        server, submodel_identifier, id_short_path, handle_id
    ).value
