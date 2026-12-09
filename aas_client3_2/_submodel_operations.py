# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Build the requests and parse the responses of the operations on a submodel.

This module is internal to the client. The same operations on a submodel are served
under different paths by different APIs, such as the Submodel Repository API
(``/submodels/{submodelIdentifier}/...``) and the Asset Administration Shell
Repository API (``/shells/{aasIdentifier}/submodels/{submodelIdentifier}/...``).
Hence the builders take the already encoded path of the submodel as the argument
``submodel_path``, and the API modules give it. Every variant stays
a public function of its own in the module of its API, since the OpenAPI names
the variants differently (*e.g.*, ``GetSubmodel`` and ``GetSubmodelById``), while
their implementation is shared here. The operations are named after those of
the Submodel Repository API.

Where the variants of an operation differ in their query parameters, the builder
takes all of them, and each API module passes only those of its own operation.
"""

from typing import IO, List, Optional, Union

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

from aas_client3_2 import _files
from aas_client3_2 import _invocation
from aas_client3_2 import _json
from aas_client3_2 import _metadata
from aas_client3_2 import _query
from aas_client3_2 import _value_only
from aas_client3_2 import errors
from aas_client3_2 import http


def element_path(submodel_path: str, id_short_path: str) -> str:
    """Build the path of the element at :paramref:`id_short_path` in the submodel."""
    return (
        submodel_path + "/submodel-elements/" + http.encode_id_short_path(id_short_path)
    )


def operation_path(
    submodel_path: str, id_short_path: str, suffix: str, handle_id: str
) -> str:
    """Build the path of the status or the result of an asynchronous invocation."""
    return (
        element_path(submodel_path, id_short_path)
        + suffix
        + _invocation.encode_handle_id(handle_id)
    )


def build_get_submodel_by_id(
    base_url: str,
    submodel_path: str,
    *,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> http.Request:
    """Build the request of ``GetSubmodelById`` and its variants."""
    return _json.build_request(
        "GET",
        http.build_url(
            base_url,
            submodel_path,
            _query.modifiers(level, extent),
        ),
    )


def parse_get_submodel_by_id(response: http.Response) -> aas_types.Submodel:
    """Parse the response of ``GetSubmodelById`` and its variants."""
    errors.raise_for_unexpected_status(response, {200})
    return _json.parse(response, aas_jsonization.submodel_from_jsonable)


def build_put_submodel_by_id(
    base_url: str, submodel_path: str, submodel: aas_types.Submodel
) -> http.Request:
    """Build the request of ``PutSubmodelById`` and its variants."""
    return _json.build_request("PUT", http.build_url(base_url, submodel_path), submodel)


def parse_put_submodel_by_id(response: http.Response) -> None:
    """
    Parse the response of ``PutSubmodelById``.

    The server responds with 201 and the submodel if it created the submodel, or
    with 204 if it updated an existing one. We do not parse the submodel, since it
    is the one which the users sent.
    """
    errors.raise_for_unexpected_status(response, {201, 204})


def build_patch_submodel_by_id(
    base_url: str, submodel_path: str, submodel: aas_types.Submodel
) -> http.Request:
    """Build the request of ``PatchSubmodelById`` and its variants."""
    return _json.build_request(
        "PATCH", http.build_url(base_url, submodel_path), submodel
    )


def parse_patch_submodel_by_id(response: http.Response) -> None:
    """Parse the response of ``PatchSubmodelById`` and its variants."""
    errors.raise_for_unexpected_status(response, {204})


def build_delete_submodel_by_id(base_url: str, submodel_path: str) -> http.Request:
    """Build the request of ``DeleteSubmodelById`` and its variants."""
    return _json.build_request("DELETE", http.build_url(base_url, submodel_path))


def parse_delete_submodel_by_id(response: http.Response) -> None:
    """Parse the response of ``DeleteSubmodelById`` and its variants."""
    errors.raise_for_unexpected_status(response, {204})


def build_get_submodel_by_id_metadata(
    base_url: str, submodel_path: str
) -> http.Request:
    """Build the request of ``GetSubmodelById-Metadata`` and its variants."""
    return _json.build_request(
        "GET",
        http.build_url(base_url, submodel_path + "/$metadata"),
    )


def parse_get_submodel_by_id_metadata(
    response: http.Response,
) -> aas_types.SubmodelMetadata:
    """Parse the response of ``GetSubmodelById-Metadata`` and its variants."""
    errors.raise_for_unexpected_status(response, {200})
    return _metadata.parse(response, aas_jsonization.submodel_metadata_from_jsonable)


def build_patch_submodel_by_id_metadata(
    base_url: str,
    submodel_path: str,
    submodel_metadata: aas_types.SubmodelMetadata,
) -> http.Request:
    """Build the request of ``PatchSubmodelById-Metadata`` and its variants."""
    return _metadata.build_request(
        "PATCH",
        http.build_url(base_url, submodel_path + "/$metadata"),
        submodel_metadata,
    )


def parse_patch_submodel_by_id_metadata(response: http.Response) -> None:
    """Parse the response of ``PatchSubmodelById-Metadata`` and its variants."""
    errors.raise_for_unexpected_status(response, {204})


def build_get_submodel_by_id_value_only(
    base_url: str,
    submodel_path: str,
    *,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> http.Request:
    """Build the request of ``GetSubmodelById-ValueOnly`` and its variants."""
    return _json.build_request(
        "GET",
        http.build_url(
            base_url,
            submodel_path + "/$value",
            _query.modifiers(level, extent),
        ),
    )


def parse_get_submodel_by_id_value_only(
    response: http.Response,
) -> aas_types.JsonObject:
    """Parse the response of ``GetSubmodelById-ValueOnly`` and its variants."""
    errors.raise_for_unexpected_status(response, {200})
    return _json.parse(response, aas_jsonization.json_object_from_jsonable)


def build_patch_submodel_by_id_value_only(
    base_url: str, submodel_path: str, submodel: aas_types.Submodel
) -> http.Request:
    """Build the request of ``PatchSubmodelById-ValueOnly`` and its variants."""
    return _value_only.build_request(
        "PATCH",
        http.build_url(base_url, submodel_path + "/$value"),
        submodel,
    )


def parse_patch_submodel_by_id_value_only(response: http.Response) -> None:
    """Parse the response of ``PatchSubmodelById-ValueOnly`` and its variants."""
    errors.raise_for_unexpected_status(response, {204})


def build_get_submodel_by_id_reference(
    base_url: str, submodel_path: str
) -> http.Request:
    """Build the request of ``GetSubmodelById-Reference`` and its variants."""
    return _json.build_request(
        "GET",
        http.build_url(base_url, submodel_path + "/$reference"),
    )


def parse_get_submodel_by_id_reference(response: http.Response) -> aas_types.Reference:
    """Parse the response of ``GetSubmodelById-Reference`` and its variants."""
    errors.raise_for_unexpected_status(response, {200})
    return _json.parse(response, aas_jsonization.reference_from_jsonable)


def build_get_submodel_by_id_path(
    base_url: str,
    submodel_path: str,
    *,
    level: Optional[aas_types.Level] = None,
) -> http.Request:
    """Build the request of ``GetSubmodelById-Path`` and its variants."""
    return _json.build_request(
        "GET",
        http.build_url(
            base_url,
            submodel_path + "/$path",
            _query.modifiers(level, None),
        ),
    )


def parse_get_submodel_by_id_path(response: http.Response) -> List[str]:
    """Parse the response of ``GetSubmodelById-Path`` and its variants."""
    errors.raise_for_unexpected_status(response, {200})
    return _json.parse(response, _json.path_items_from_jsonable)


def build_get_all_submodel_elements(
    base_url: str,
    submodel_path: str,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> http.Request:
    """
    Build the request of ``GetAllSubmodelElements_SubmodelRepository`` and its variants.
    """
    return _json.build_request(
        "GET",
        http.build_url(
            base_url,
            submodel_path + "/submodel-elements",
            _query.page(limit, cursor) + _query.modifiers(level, extent),
        ),
    )


def parse_get_all_submodel_elements(
    response: http.Response,
) -> aas_types.GetSubmodelElementsResult:
    """
    Parse the response of ``GetAllSubmodelElements_SubmodelRepository`` and its
    variants.
    """
    errors.raise_for_unexpected_status(response, {200})
    return _json.parse_page(
        response, aas_jsonization.get_submodel_elements_result_from_jsonable
    )


def build_post_submodel_element(
    base_url: str,
    submodel_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> http.Request:
    """Build the request of ``PostSubmodelElement_SubmodelRepo`` and its variants."""
    return _json.build_request(
        "POST",
        http.build_url(base_url, submodel_path + "/submodel-elements"),
        submodel_element,
    )


def parse_post_submodel_element(
    response: http.Response,
) -> aas_types.SubmodelElement:
    """Parse the response of ``PostSubmodelElement_SubmodelRepo`` and its variants."""
    errors.raise_for_unexpected_status(response, {201})
    return _json.parse(response, aas_jsonization.submodel_element_from_jsonable)


def build_get_all_submodel_elements_metadata(
    base_url: str,
    submodel_path: str,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> http.Request:
    """
    Build the request of ``GetAllSubmodelElements-Metadata_SubmodelRepo`` and its
    variants.
    """
    return _json.build_request(
        "GET",
        http.build_url(
            base_url,
            submodel_path + "/submodel-elements/$metadata",
            _query.page(limit, cursor),
        ),
    )


def parse_get_all_submodel_elements_metadata(
    response: http.Response,
) -> aas_types.GetSubmodelElementsMetadataResult:
    """
    Parse the response of ``GetAllSubmodelElements-Metadata_SubmodelRepo`` and its
    variants.
    """
    errors.raise_for_unexpected_status(response, {200})
    return _metadata.parse_page(
        response, aas_jsonization.get_submodel_elements_metadata_result_from_jsonable
    )


def build_get_all_submodel_elements_value_only(
    base_url: str,
    submodel_path: str,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> http.Request:
    """
    Build the request of ``GetAllSubmodelElements-ValueOnly_SubmodelRepo`` and its
    variants.
    """
    return _json.build_request(
        "GET",
        http.build_url(
            base_url,
            submodel_path + "/submodel-elements/$value",
            _query.page(limit, cursor) + _query.modifiers(level, extent),
        ),
    )


def parse_get_all_submodel_elements_value_only(
    response: http.Response,
) -> aas_types.GetSubmodelElementsValueResult:
    """
    Parse the response of ``GetAllSubmodelElements-ValueOnly_SubmodelRepo`` and its
    variants.

    The result is accepted both as an array of single-key objects and as a single
    object keyed by the ID-shorts (see :py:func:`_json.adapt_element_value_page`).
    """
    errors.raise_for_unexpected_status(response, {200})
    return _json.parse(
        response,
        aas_jsonization.get_submodel_elements_value_result_from_jsonable,
        _json.adapt_element_value_page,
    )


def build_get_all_submodel_elements_reference(
    base_url: str,
    submodel_path: str,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> http.Request:
    """
    Build the request of ``GetAllSubmodelElements-Reference_SubmodelRepo`` and its
    variants.
    """
    return _json.build_request(
        "GET",
        http.build_url(
            base_url,
            submodel_path + "/submodel-elements/$reference",
            _query.page(limit, cursor),
        ),
    )


def parse_get_all_submodel_elements_reference(
    response: http.Response,
) -> aas_types.GetReferencesResult:
    """
    Parse the response of ``GetAllSubmodelElements-Reference_SubmodelRepo`` and its
    variants.
    """
    errors.raise_for_unexpected_status(response, {200})
    return _json.parse_page(
        response, aas_jsonization.get_references_result_from_jsonable
    )


def build_get_all_submodel_elements_path(
    base_url: str,
    submodel_path: str,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> http.Request:
    """
    Build the request of ``GetAllSubmodelElements-Path_SubmodelRepo`` and its variants.

    Only ``GetAllSubmodelElements-Path_AasRepository`` takes :paramref:`extent`.
    """
    return _json.build_request(
        "GET",
        http.build_url(
            base_url,
            submodel_path + "/submodel-elements/$path",
            _query.page(limit, cursor) + _query.modifiers(level, extent),
        ),
    )


def parse_get_all_submodel_elements_path(
    response: http.Response,
) -> aas_types.GetPathItemsResult:
    """
    Parse the response of ``GetAllSubmodelElements-Path_SubmodelRepo`` and its variants.
    """
    errors.raise_for_unexpected_status(response, {200})
    return _json.parse_page(
        response, aas_jsonization.get_path_items_result_from_jsonable
    )


def build_get_submodel_element_by_path(
    base_url: str,
    submodel_path: str,
    id_short_path: str,
    *,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> http.Request:
    """
    Build the request of ``GetSubmodelElementByPath_SubmodelRepo`` and its variants.
    """
    return _json.build_request(
        "GET",
        http.build_url(
            base_url,
            element_path(submodel_path, id_short_path),
            _query.modifiers(level, extent),
        ),
    )


def parse_get_submodel_element_by_path(
    response: http.Response,
) -> aas_types.SubmodelElement:
    """
    Parse the response of ``GetSubmodelElementByPath_SubmodelRepo`` and its variants.
    """
    errors.raise_for_unexpected_status(response, {200})
    return _json.parse(response, aas_jsonization.submodel_element_from_jsonable)


def build_post_submodel_element_by_path(
    base_url: str,
    submodel_path: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> http.Request:
    """
    Build the request of ``PostSubmodelElementByPath_SubmodelRepo`` and its variants.
    """
    return _json.build_request(
        "POST",
        http.build_url(base_url, element_path(submodel_path, id_short_path)),
        submodel_element,
    )


def parse_post_submodel_element_by_path(
    response: http.Response,
) -> aas_types.SubmodelElement:
    """
    Parse the response of ``PostSubmodelElementByPath_SubmodelRepo`` and its variants.
    """
    errors.raise_for_unexpected_status(response, {201})
    return _json.parse(response, aas_jsonization.submodel_element_from_jsonable)


def build_put_submodel_element_by_path(
    base_url: str,
    submodel_path: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> http.Request:
    """
    Build the request of ``PutSubmodelElementByPath_SubmodelRepo`` and its variants.
    """
    return _json.build_request(
        "PUT",
        http.build_url(base_url, element_path(submodel_path, id_short_path)),
        submodel_element,
    )


def parse_put_submodel_element_by_path(response: http.Response) -> None:
    """
    Parse the response of ``PutSubmodelElementByPath_SubmodelRepo``.

    The server responds with 201 and the element if it created the element, or
    with 204 if it updated an existing one. We do not parse the element, since it
    is the one which the users sent.
    """
    errors.raise_for_unexpected_status(response, {201, 204})


def build_patch_submodel_element_by_path(
    base_url: str,
    submodel_path: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
    *,
    level: Optional[aas_types.Level] = None,
) -> http.Request:
    """
    Build the request of ``PatchSubmodelElementByPath_SubmodelRepo`` and its variants.

    Only ``PatchSubmodelElementValueByPath_AasRepository`` takes :paramref:`level`.
    """
    return _json.build_request(
        "PATCH",
        http.build_url(
            base_url,
            element_path(submodel_path, id_short_path),
            _query.modifiers(level, None),
        ),
        submodel_element,
    )


def parse_patch_submodel_element_by_path(response: http.Response) -> None:
    """
    Parse the response of ``PatchSubmodelElementByPath_SubmodelRepo`` and its variants.
    """
    errors.raise_for_unexpected_status(response, {204})


def build_delete_submodel_element_by_path(
    base_url: str, submodel_path: str, id_short_path: str
) -> http.Request:
    """
    Build the request of ``DeleteSubmodelElementByPath_SubmodelRepo`` and its variants.
    """
    return _json.build_request(
        "DELETE",
        http.build_url(base_url, element_path(submodel_path, id_short_path)),
    )


def parse_delete_submodel_element_by_path(response: http.Response) -> None:
    """
    Parse the response of ``DeleteSubmodelElementByPath_SubmodelRepo`` and its variants.
    """
    errors.raise_for_unexpected_status(response, {204})


def build_get_submodel_element_by_path_metadata(
    base_url: str, submodel_path: str, id_short_path: str
) -> http.Request:
    """
    Build the request of ``GetSubmodelElementByPath-Metadata_SubmodelRepo`` and its
    variants.
    """
    return _json.build_request(
        "GET",
        http.build_url(
            base_url, element_path(submodel_path, id_short_path) + "/$metadata"
        ),
    )


def parse_get_submodel_element_by_path_metadata(
    response: http.Response,
) -> aas_types.SubmodelElementMetadata:
    """
    Parse the response of ``GetSubmodelElementByPath-Metadata_SubmodelRepo`` and its
    variants.
    """
    errors.raise_for_unexpected_status(response, {200})
    return _metadata.parse(
        response, aas_jsonization.submodel_element_metadata_from_jsonable
    )


def build_patch_submodel_element_by_path_metadata(
    base_url: str,
    submodel_path: str,
    id_short_path: str,
    submodel_element_metadata: aas_types.SubmodelElementMetadata,
    *,
    level: Optional[aas_types.Level] = None,
) -> http.Request:
    """
    Build the request of ``PatchSubmodelElementByPath-Metadata_SubmodelRepo`` and its
    variants.

    Only ``PatchSubmodelElementValueByPath-Metadata_AAS`` takes :paramref:`level`.
    """
    return _metadata.build_request(
        "PATCH",
        http.build_url(
            base_url,
            element_path(submodel_path, id_short_path) + "/$metadata",
            _query.modifiers(level, None),
        ),
        submodel_element_metadata,
    )


def parse_patch_submodel_element_by_path_metadata(response: http.Response) -> None:
    """
    Parse the response of ``PatchSubmodelElementByPath-Metadata_SubmodelRepo`` and its
    variants.
    """
    errors.raise_for_unexpected_status(response, {204})


def build_get_submodel_element_by_path_value_only(
    base_url: str,
    submodel_path: str,
    id_short_path: str,
    *,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> http.Request:
    """
    Build the request of ``GetSubmodelElementByPath-ValueOnly_SubmodelRepo`` and its
    variants.
    """
    return _json.build_request(
        "GET",
        http.build_url(
            base_url,
            element_path(submodel_path, id_short_path) + "/$value",
            _query.modifiers(level, extent),
        ),
    )


def parse_get_submodel_element_by_path_value_only(
    response: http.Response,
) -> aas_types.JsonValue:
    """
    Parse the response of ``GetSubmodelElementByPath-ValueOnly_SubmodelRepo`` and its
    variants.
    """
    errors.raise_for_unexpected_status(response, {200})
    return _json.parse(response, aas_jsonization.json_value_from_jsonable)


def build_patch_submodel_element_by_path_value_only(
    base_url: str,
    submodel_path: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
    *,
    level: Optional[aas_types.Level] = None,
) -> http.Request:
    """
    Build the request of ``PatchSubmodelElementByPath-ValueOnly_SubmodelRepo`` and its
    variants.

    Only ``PatchSubmodelElementValueByPath-ValueOnly`` of the AAS Repository takes
    :paramref:`level`.
    """
    return _value_only.build_request(
        "PATCH",
        http.build_url(
            base_url,
            element_path(submodel_path, id_short_path) + "/$value",
            _query.modifiers(level, None),
        ),
        submodel_element,
    )


def parse_patch_submodel_element_by_path_value_only(response: http.Response) -> None:
    """
    Parse the response of ``PatchSubmodelElementByPath-ValueOnly_SubmodelRepo`` and its
    variants.
    """
    errors.raise_for_unexpected_status(response, {204})


def build_get_submodel_element_by_path_reference(
    base_url: str, submodel_path: str, id_short_path: str
) -> http.Request:
    """
    Build the request of ``GetSubmodelElementByPath-Reference_SubmodelRepo`` and its
    variants.
    """
    return _json.build_request(
        "GET",
        http.build_url(
            base_url, element_path(submodel_path, id_short_path) + "/$reference"
        ),
    )


def parse_get_submodel_element_by_path_reference(
    response: http.Response,
) -> aas_types.Reference:
    """
    Parse the response of ``GetSubmodelElementByPath-Reference_SubmodelRepo`` and its
    variants.
    """
    errors.raise_for_unexpected_status(response, {200})
    return _json.parse(response, aas_jsonization.reference_from_jsonable)


def build_get_submodel_element_by_path_path(
    base_url: str,
    submodel_path: str,
    id_short_path: str,
    *,
    level: Optional[aas_types.Level] = None,
) -> http.Request:
    """
    Build the request of ``GetSubmodelElementByPath-Path_SubmodelRepo`` and its
    variants.
    """
    return _json.build_request(
        "GET",
        http.build_url(
            base_url,
            element_path(submodel_path, id_short_path) + "/$path",
            _query.modifiers(level, None),
        ),
    )


def parse_get_submodel_element_by_path_path(response: http.Response) -> List[str]:
    """
    Parse the response of ``GetSubmodelElementByPath-Path_SubmodelRepo`` and its
    variants.
    """
    errors.raise_for_unexpected_status(response, {200})
    return _json.parse(response, _json.path_items_from_jsonable)


def build_get_file_by_path(
    base_url: str, submodel_path: str, id_short_path: str
) -> http.Request:
    """Build the request of ``GetFileByPath_SubmodelRepo`` and its variants."""
    return _files.build_download_request(
        http.build_url(
            base_url, element_path(submodel_path, id_short_path) + "/attachment"
        )
    )


def build_put_file_by_path(
    base_url: str,
    submodel_path: str,
    id_short_path: str,
    content: Union[bytes, IO[bytes]],
    *,
    file_name: Optional[str] = None,
    content_type: Optional[str] = None,
) -> http.Request:
    """Build the request of ``PutFileByPath_SubmodelRepo`` and its variants."""
    return _files.build_upload_request(
        "PUT",
        http.build_url(
            base_url, element_path(submodel_path, id_short_path) + "/attachment"
        ),
        content,
        file_name,
        content_type,
    )


def parse_put_file_by_path(response: http.Response) -> None:
    """Parse the response of ``PutFileByPath_SubmodelRepo`` and its variants."""
    errors.raise_for_unexpected_status(response, {204})


def build_delete_file_by_path(
    base_url: str, submodel_path: str, id_short_path: str
) -> http.Request:
    """Build the request of ``DeleteFileByPath_SubmodelRepo`` and its variants."""
    return _json.build_request(
        "DELETE",
        http.build_url(
            base_url, element_path(submodel_path, id_short_path) + "/attachment"
        ),
    )


def parse_delete_file_by_path(response: http.Response) -> None:
    """Parse the response of ``DeleteFileByPath_SubmodelRepo`` and its variants."""
    errors.raise_for_unexpected_status(response, {200})


def build_invoke_operation(
    base_url: str,
    submodel_path: str,
    id_short_path: str,
    operation_request: aas_types.OperationRequest,
) -> http.Request:
    """Build the request of ``InvokeOperation_SubmodelRepo`` and its variants."""
    return _json.build_request(
        "POST",
        http.build_url(
            base_url, element_path(submodel_path, id_short_path) + "/invoke"
        ),
        operation_request,
    )


def parse_invoke_operation(response: http.Response) -> aas_types.OperationResult:
    """Parse the response of ``InvokeOperation_SubmodelRepo`` and its variants."""
    errors.raise_for_unexpected_status(response, {200})
    return _json.parse(response, aas_jsonization.operation_result_from_jsonable)


def build_invoke_operation_value_only(
    base_url: str,
    submodel_path: str,
    id_short_path: str,
    operation_request: aas_types.OperationRequestValueOnly,
) -> http.Request:
    """
    Build the request of ``InvokeOperation-ValueOnly_SubmodelRepository`` and its
    variants.
    """
    return _json.build_request(
        "POST",
        http.build_url(
            base_url,
            element_path(submodel_path, id_short_path) + "/invoke/$value",
        ),
        operation_request,
    )


def parse_invoke_operation_value_only(
    response: http.Response,
) -> aas_types.OperationResultValueOnly:
    """
    Parse the response of ``InvokeOperation-ValueOnly_SubmodelRepository`` and its
    variants.
    """
    errors.raise_for_unexpected_status(response, {200})
    return _json.parse(
        response, aas_jsonization.operation_result_value_only_from_jsonable
    )


def build_invoke_operation_async(
    base_url: str,
    submodel_path: str,
    id_short_path: str,
    operation_request: aas_types.OperationRequestAsync,
) -> http.Request:
    """
    Build the request of ``InvokeOperationAsync_SubmodelRepository`` and its variants.
    """
    return _json.build_request(
        "POST",
        http.build_url(
            base_url,
            element_path(submodel_path, id_short_path) + "/invoke-async",
        ),
        operation_request,
    )


def parse_invoke_operation_async(
    response: http.Response,
) -> aas_types.OperationHandle:
    """
    Parse the response of ``InvokeOperationAsync_SubmodelRepository`` and its variants.
    """
    return _invocation.parse_accepted(response)


def build_invoke_operation_async_value_only(
    base_url: str,
    submodel_path: str,
    id_short_path: str,
    operation_request: aas_types.OperationRequestAsyncValueOnly,
) -> http.Request:
    """
    Build the request of ``InvokeOperationAsync-ValueOnly_SubmodelRepository`` and its
    variants.
    """
    return _json.build_request(
        "POST",
        http.build_url(
            base_url,
            element_path(submodel_path, id_short_path) + "/invoke-async/$value",
        ),
        operation_request,
    )


def parse_invoke_operation_async_value_only(
    response: http.Response,
) -> aas_types.OperationHandle:
    """
    Parse the response of ``InvokeOperationAsync-ValueOnly_SubmodelRepository`` and its
    variants.
    """
    return _invocation.parse_accepted(response)


def build_get_operation_async_status(
    base_url: str, submodel_path: str, id_short_path: str, handle_id: str
) -> http.Request:
    """
    Build the request of ``GetOperationAsyncStatus_SubmodelRepository`` and its
    variants.
    """
    return _json.build_request(
        "GET",
        http.build_url(
            base_url,
            operation_path(
                submodel_path, id_short_path, "/operation-status/", handle_id
            ),
        ),
    )


def parse_get_operation_async_status(
    response: http.Response,
) -> Union[aas_types.BaseOperationResult, str]:
    """
    Parse the response of ``GetOperationAsyncStatus_SubmodelRepository``.

    :returns: the status, or the location of the result if the transport did not
        follow the redirect to it
    """
    return _invocation.parse_status(response)


def build_get_operation_async_result(
    base_url: str, submodel_path: str, id_short_path: str, handle_id: str
) -> http.Request:
    """
    Build the request of ``GetOperationAsyncResult_SubmodelRepository`` and its
    variants.
    """
    return _json.build_request(
        "GET",
        http.build_url(
            base_url,
            operation_path(
                submodel_path, id_short_path, "/operation-results/", handle_id
            ),
        ),
    )


def parse_get_operation_async_result(
    response: http.Response,
) -> aas_types.OperationResult:
    """
    Parse the response of ``GetOperationAsyncResult_SubmodelRepository`` and its
    variants.
    """
    errors.raise_for_unexpected_status(response, {200})
    return _json.parse(response, aas_jsonization.operation_result_from_jsonable)


def build_get_operation_async_result_value_only(
    base_url: str, submodel_path: str, id_short_path: str, handle_id: str
) -> http.Request:
    """
    Build the request of ``GetOperationAsyncResult-ValueOnly_SubmodelRepository`` and
    its variants.
    """
    return _json.build_request(
        "GET",
        http.build_url(
            base_url,
            operation_path(
                submodel_path, id_short_path, "/operation-results/", handle_id
            )
            + "/$value",
        ),
    )


def parse_get_operation_async_result_value_only(
    response: http.Response,
) -> aas_types.OperationResultValueOnly:
    """
    Parse the response of ``GetOperationAsyncResult-ValueOnly_SubmodelRepository`` and
    its variants.
    """
    errors.raise_for_unexpected_status(response, {200})
    return _json.parse(
        response, aas_jsonization.operation_result_value_only_from_jsonable
    )
