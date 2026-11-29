# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Submodel Repository API, from several threads at once.

This module mirrors :py:mod:`aas_testing_client3_2.submodel_repository`, with the same
contracts of each single call, which hold also when the calls overlap. If the transport
of the server carries a history (see
:py:mod:`aas_testing_client3_2.concurrent.history`), the writes of whole submodels are
recorded in it, and every read of a submodel by its identifier is checked against them.
"""

from typing import IO, Optional, Union

import aas_core3_2.types as aas_types

from aas_client3_2 import http

from aas_testing_client3_2 import _tracking
from aas_testing_client3_2 import submodel_repository as _base


def _key(server: http.Server, identifier: str) -> object:
    """Identify the submodel in the history of the server."""
    return ("submodel", server.base_url, identifier)


# region Operations which are the same as in the testing client

get_all_submodels = _base.get_all_submodels
get_all_submodels_metadata = _base.get_all_submodels_metadata
get_all_submodels_reference = _base.get_all_submodels_reference
get_all_submodels_value_only = _base.get_all_submodels_value_only
get_all_submodels_path = _base.get_all_submodels_path
get_submodel_by_id_metadata = _base.get_submodel_by_id_metadata
get_submodel_by_id_reference = _base.get_submodel_by_id_reference
get_submodel_by_id_value_only = _base.get_submodel_by_id_value_only
get_submodel_by_id_path = _base.get_submodel_by_id_path
get_all_submodel_elements = _base.get_all_submodel_elements
get_all_submodel_elements_metadata = _base.get_all_submodel_elements_metadata
get_all_submodel_elements_value_only = _base.get_all_submodel_elements_value_only
get_all_submodel_elements_reference = _base.get_all_submodel_elements_reference
get_all_submodel_elements_path = _base.get_all_submodel_elements_path
get_submodel_element_by_path = _base.get_submodel_element_by_path
get_submodel_element_by_path_metadata = _base.get_submodel_element_by_path_metadata
get_submodel_element_by_path_value_only = _base.get_submodel_element_by_path_value_only
get_submodel_element_by_path_reference = _base.get_submodel_element_by_path_reference
get_submodel_element_by_path_path = _base.get_submodel_element_by_path_path
get_file_by_path = _base.get_file_by_path
invoke_operation = _base.invoke_operation
invoke_operation_value_only = _base.invoke_operation_value_only
invoke_operation_async = _base.invoke_operation_async
invoke_operation_async_value_only = _base.invoke_operation_async_value_only
get_operation_async_status = _base.get_operation_async_status
get_operation_async_result = _base.get_operation_async_result
get_operation_async_result_value_only = _base.get_operation_async_result_value_only
get_submodel_version_by_id_and_date = _base.get_submodel_version_by_id_and_date
get_submodel_by_id_signed = _base.get_submodel_by_id_signed
get_all_submodels_recent_changes = _base.get_all_submodels_recent_changes
query_submodels = _base.query_submodels
query_submodel_ids = _base.query_submodel_ids

# endregion


def post_submodel(
    server: http.Server, submodel: aas_types.Submodel
) -> aas_types.Submodel:
    """
    Write the whole submodel, and record the write in the history.

    See :py:func:`aas_testing_client3_2.submodel_repository.post_submodel`.
    """
    with _tracking.writing(server, _key(server, submodel.id), submodel):
        return _base.post_submodel(server, submodel)


def get_submodel_by_id(
    server: http.Server,
    submodel_identifier: str,
    *,
    level: Optional[aas_types.Level] = None,
    extent: Optional[aas_types.Extent] = None,
) -> aas_types.Submodel:
    """
    Read the submodel, and check the read against the history.

    See :py:func:`aas_testing_client3_2.submodel_repository.get_submodel_by_id`.
    """
    return _tracking.reading(
        server,
        _key(server, submodel_identifier),
        lambda: _base.get_submodel_by_id(
            server, submodel_identifier, level=level, extent=extent
        ),
        (
            _tracking.representation(extent)
            if level in (None, aas_types.Level.DEEP)
            else None
        ),
    )


def put_submodel_by_id(
    server: http.Server, submodel_identifier: str, submodel: aas_types.Submodel
) -> None:
    """
    Write the whole submodel, and record the write in the history.

    See :py:func:`aas_testing_client3_2.submodel_repository.put_submodel_by_id`.
    """
    with _tracking.writing(server, _key(server, submodel_identifier), submodel):
        _base.put_submodel_by_id(server, submodel_identifier, submodel)


def patch_submodel_by_id(
    server: http.Server, submodel_identifier: str, submodel: aas_types.Submodel
) -> None:
    """
    Change the submodel in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.submodel_repository.patch_submodel_by_id`.

    The operation changes the submodel only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, submodel_identifier))
    _base.patch_submodel_by_id(server, submodel_identifier, submodel)


def delete_submodel_by_id(server: http.Server, submodel_identifier: str) -> None:
    """
    Write the whole submodel, and record the write in the history.

    See :py:func:`aas_testing_client3_2.submodel_repository.delete_submodel_by_id`.
    """
    with _tracking.writing(server, _key(server, submodel_identifier), None):
        _base.delete_submodel_by_id(server, submodel_identifier)


def patch_submodel_by_id_metadata(
    server: http.Server,
    submodel_identifier: str,
    submodel_metadata: aas_types.SubmodelMetadata,
) -> None:
    """
    Change the submodel in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.submodel_repository.patch_submodel_by_id_metadata`.

    The operation changes the submodel only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, submodel_identifier))
    _base.patch_submodel_by_id_metadata(server, submodel_identifier, submodel_metadata)


def patch_submodel_by_id_value_only(
    server: http.Server, submodel_identifier: str, submodel: aas_types.Submodel
) -> None:
    """
    Change the submodel in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.submodel_repository.patch_submodel_by_id_value_only`.

    The operation changes the submodel only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, submodel_identifier))
    _base.patch_submodel_by_id_value_only(server, submodel_identifier, submodel)


def post_submodel_element(
    server: http.Server,
    submodel_identifier: str,
    submodel_element: aas_types.SubmodelElement,
) -> aas_types.SubmodelElement:
    """
    Change the submodel in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.submodel_repository.post_submodel_element`.

    The operation changes the submodel only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, submodel_identifier))
    return _base.post_submodel_element(server, submodel_identifier, submodel_element)


def post_submodel_element_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> aas_types.SubmodelElement:
    """
    Change the submodel in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.submodel_repository.post_submodel_element_by_path`.

    The operation changes the submodel only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, submodel_identifier))
    return _base.post_submodel_element_by_path(
        server, submodel_identifier, id_short_path, submodel_element
    )


def put_submodel_element_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> None:
    """
    Change the submodel in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.submodel_repository.put_submodel_element_by_path`.

    The operation changes the submodel only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, submodel_identifier))
    _base.put_submodel_element_by_path(
        server, submodel_identifier, id_short_path, submodel_element
    )


def patch_submodel_element_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> None:
    """
    Change the submodel in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.submodel_repository.patch_submodel_element_by_path`.

    The operation changes the submodel only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, submodel_identifier))
    _base.patch_submodel_element_by_path(
        server, submodel_identifier, id_short_path, submodel_element
    )


def delete_submodel_element_by_path(
    server: http.Server, submodel_identifier: str, id_short_path: str
) -> None:
    """
    Change the submodel in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.submodel_repository.delete_submodel_element_by_path`.

    The operation changes the submodel only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, submodel_identifier))
    _base.delete_submodel_element_by_path(server, submodel_identifier, id_short_path)


def patch_submodel_element_by_path_metadata(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element_metadata: aas_types.SubmodelElementMetadata,
) -> None:
    """
    Change the submodel in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.submodel_repository.patch_submodel_element_by_path_metadata`.

    The operation changes the submodel only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, submodel_identifier))
    _base.patch_submodel_element_by_path_metadata(
        server, submodel_identifier, id_short_path, submodel_element_metadata
    )


def patch_submodel_element_by_path_value_only(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> None:
    """
    Change the submodel in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.submodel_repository.patch_submodel_element_by_path_value_only`.

    The operation changes the submodel only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, submodel_identifier))
    _base.patch_submodel_element_by_path_value_only(
        server, submodel_identifier, id_short_path, submodel_element
    )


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
    Change the submodel in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.submodel_repository.put_file_by_path`.

    The operation changes the submodel only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, submodel_identifier))
    _base.put_file_by_path(
        server,
        submodel_identifier,
        id_short_path,
        content,
        file_name=file_name,
        content_type=content_type,
    )


def delete_file_by_path(
    server: http.Server, submodel_identifier: str, id_short_path: str
) -> None:
    """
    Change the submodel in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.submodel_repository.delete_file_by_path`.

    The operation changes the submodel only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, submodel_identifier))
    _base.delete_file_by_path(server, submodel_identifier, id_short_path)
