# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Asset Administration Shell Repository API, from several
threads at once.

This module mirrors :py:mod:`aas_testing_client3_2.aas_repository`, with the same
contracts of each single call, which hold also when the calls overlap. If the transport
of the server carries a history (see
:py:mod:`aas_testing_client3_2.concurrent.history`), the writes of whole shells are
recorded in it, and every read of a shell by its identifier is checked against them.
"""

from typing import IO, Optional, Union

import aas_core3_2.types as aas_types

from aas_client3_2 import http

from aas_testing_client3_2 import _tracking
from aas_testing_client3_2 import aas_repository as _base


def _key(server: http.Server, identifier: str) -> object:
    """Identify the shell in the history of the server."""
    return ("shell", server.base_url, identifier)


# region Operations which are the same as in the testing client

get_all_asset_administration_shells = _base.get_all_asset_administration_shells
get_all_asset_administration_shells_reference = (
    _base.get_all_asset_administration_shells_reference
)
get_asset_administration_shell_by_id_reference = (
    _base.get_asset_administration_shell_by_id_reference
)
get_asset_information = _base.get_asset_information
get_all_submodel_references = _base.get_all_submodel_references
get_thumbnail = _base.get_thumbnail
get_asset_administration_shell_version_by_id_and_date = (
    _base.get_asset_administration_shell_version_by_id_and_date
)
get_asset_administration_shell_by_id_signed = (
    _base.get_asset_administration_shell_by_id_signed
)
get_all_asset_administration_shells_recent_changes = (
    _base.get_all_asset_administration_shells_recent_changes
)
query_asset_administration_shells = _base.query_asset_administration_shells
query_asset_administration_shell_ids = _base.query_asset_administration_shell_ids
get_submodel_by_id = _base.get_submodel_by_id
put_submodel_by_id = _base.put_submodel_by_id
patch_submodel = _base.patch_submodel
get_submodel_by_id_metadata = _base.get_submodel_by_id_metadata
patch_submodel_by_id_metadata = _base.patch_submodel_by_id_metadata
get_submodel_by_id_value_only = _base.get_submodel_by_id_value_only
patch_submodel_by_id_value_only = _base.patch_submodel_by_id_value_only
get_submodel_by_id_reference = _base.get_submodel_by_id_reference
get_submodel_by_id_path = _base.get_submodel_by_id_path
get_all_submodel_elements = _base.get_all_submodel_elements
post_submodel_element = _base.post_submodel_element
get_all_submodel_elements_metadata = _base.get_all_submodel_elements_metadata
get_all_submodel_elements_value_only = _base.get_all_submodel_elements_value_only
get_all_submodel_elements_reference = _base.get_all_submodel_elements_reference
get_all_submodel_elements_path = _base.get_all_submodel_elements_path
get_submodel_element_by_path = _base.get_submodel_element_by_path
post_submodel_element_by_path = _base.post_submodel_element_by_path
put_submodel_element_by_path = _base.put_submodel_element_by_path
patch_submodel_element_value_by_path = _base.patch_submodel_element_value_by_path
delete_submodel_element_by_path = _base.delete_submodel_element_by_path
get_submodel_element_by_path_metadata = _base.get_submodel_element_by_path_metadata
patch_submodel_element_value_by_path_metadata = (
    _base.patch_submodel_element_value_by_path_metadata
)
get_submodel_element_by_path_value_only = _base.get_submodel_element_by_path_value_only
patch_submodel_element_value_by_path_value_only = (
    _base.patch_submodel_element_value_by_path_value_only
)
get_submodel_element_by_path_reference = _base.get_submodel_element_by_path_reference
get_submodel_element_by_path_path = _base.get_submodel_element_by_path_path
get_file_by_path = _base.get_file_by_path
put_file_by_path = _base.put_file_by_path
delete_file_by_path = _base.delete_file_by_path
invoke_operation = _base.invoke_operation
invoke_operation_value_only = _base.invoke_operation_value_only
invoke_operation_async = _base.invoke_operation_async
invoke_operation_async_value_only = _base.invoke_operation_async_value_only
get_operation_async_status = _base.get_operation_async_status
get_operation_async_result = _base.get_operation_async_result
get_operation_async_result_value_only = _base.get_operation_async_result_value_only

# endregion


def post_asset_administration_shell(
    server: http.Server, asset_administration_shell: aas_types.AssetAdministrationShell
) -> aas_types.AssetAdministrationShell:
    """
    Write the whole shell, and record the write in the history.

    See :py:func:`aas_testing_client3_2.aas_repository.post_asset_administration_shell`.
    """
    with _tracking.writing(
        server, _key(server, asset_administration_shell.id), asset_administration_shell
    ):
        return _base.post_asset_administration_shell(server, asset_administration_shell)


def get_asset_administration_shell_by_id(
    server: http.Server, aas_identifier: str
) -> aas_types.AssetAdministrationShell:
    """
    Read the shell, and check the read against the history.

    See :py:func:`aas_testing_client3_2.aas_repository.get_asset_administration_shell_by_id`.
    """
    return _tracking.reading(
        server,
        _key(server, aas_identifier),
        lambda: _base.get_asset_administration_shell_by_id(server, aas_identifier),
        _tracking.representation(None),
    )


def put_asset_administration_shell_by_id(
    server: http.Server,
    aas_identifier: str,
    asset_administration_shell: aas_types.AssetAdministrationShell,
) -> None:
    """
    Write the whole shell, and record the write in the history.

    See :py:func:`aas_testing_client3_2.aas_repository.put_asset_administration_shell_by_id`.
    """
    with _tracking.writing(
        server, _key(server, aas_identifier), asset_administration_shell
    ):
        _base.put_asset_administration_shell_by_id(
            server, aas_identifier, asset_administration_shell
        )


def delete_asset_administration_shell_by_id(
    server: http.Server, aas_identifier: str
) -> None:
    """
    Write the whole shell, and record the write in the history.

    See :py:func:`aas_testing_client3_2.aas_repository.delete_asset_administration_shell_by_id`.
    """
    with _tracking.writing(server, _key(server, aas_identifier), None):
        _base.delete_asset_administration_shell_by_id(server, aas_identifier)


def put_asset_information(
    server: http.Server,
    aas_identifier: str,
    asset_information: aas_types.AssetInformation,
) -> None:
    """
    Change the shell in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.aas_repository.put_asset_information`.

    The operation changes the shell only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, aas_identifier))
    _base.put_asset_information(server, aas_identifier, asset_information)


def post_submodel_reference(
    server: http.Server, aas_identifier: str, submodel_reference: aas_types.Reference
) -> aas_types.Reference:
    """
    Change the shell in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.aas_repository.post_submodel_reference`.

    The operation changes the shell only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, aas_identifier))
    return _base.post_submodel_reference(server, aas_identifier, submodel_reference)


def delete_submodel_reference(
    server: http.Server, aas_identifier: str, submodel_identifier: str
) -> None:
    """
    Change the shell in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.aas_repository.delete_submodel_reference`.

    The operation changes the shell only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, aas_identifier))
    _base.delete_submodel_reference(server, aas_identifier, submodel_identifier)


def put_thumbnail(
    server: http.Server,
    aas_identifier: str,
    content: Union[bytes, IO[bytes]],
    *,
    file_name: Optional[str] = None,
    content_type: Optional[str] = None,
) -> None:
    """
    Change the shell in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.aas_repository.put_thumbnail`.

    The operation changes the shell only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, aas_identifier))
    _base.put_thumbnail(
        server, aas_identifier, content, file_name=file_name, content_type=content_type
    )


def delete_thumbnail(server: http.Server, aas_identifier: str) -> None:
    """
    Change the shell in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.aas_repository.delete_thumbnail`.

    The operation changes the shell only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, aas_identifier))
    _base.delete_thumbnail(server, aas_identifier)


def delete_submodel_by_id(
    server: http.Server, aas_identifier: str, submodel_identifier: str
) -> None:
    """
    Change the shell in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.aas_repository.delete_submodel_by_id`.

    The operation changes the shell only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, aas_identifier))
    _base.delete_submodel_by_id(server, aas_identifier, submodel_identifier)
