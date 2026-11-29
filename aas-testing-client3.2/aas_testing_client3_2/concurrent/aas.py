# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Asset Administration Shell API, from several threads at once.

This module mirrors :py:mod:`aas_testing_client3_2.aas`, with the same contracts of each
single call, which hold also when the calls overlap. The resources of this API are not
tracked in a history, so the operations are the same as there.
"""

from aas_testing_client3_2 import aas as _base

# region Operations which are the same as in the testing client

get_asset_administration_shell = _base.get_asset_administration_shell
put_asset_administration_shell = _base.put_asset_administration_shell
get_asset_administration_shell_reference = (
    _base.get_asset_administration_shell_reference
)
get_asset_information = _base.get_asset_information
put_asset_information = _base.put_asset_information
get_all_submodel_references = _base.get_all_submodel_references
post_submodel_reference = _base.post_submodel_reference
delete_submodel_reference = _base.delete_submodel_reference
get_thumbnail = _base.get_thumbnail
put_thumbnail = _base.put_thumbnail
delete_thumbnail = _base.delete_thumbnail
get_submodel_by_id = _base.get_submodel_by_id
put_submodel_by_id = _base.put_submodel_by_id
patch_submodel_by_id = _base.patch_submodel_by_id
delete_submodel_by_id = _base.delete_submodel_by_id
get_submodel_by_id_metadata = _base.get_submodel_by_id_metadata
patch_submode_by_id_metadata = _base.patch_submode_by_id_metadata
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
invoke_operation_sync = _base.invoke_operation_sync
invoke_operation_sync_value_only = _base.invoke_operation_sync_value_only
invoke_operation_async = _base.invoke_operation_async
invoke_operation_async_value_only = _base.invoke_operation_async_value_only
get_operation_async_status = _base.get_operation_async_status
get_operation_async_result = _base.get_operation_async_result
get_operation_async_result_value_only = _base.get_operation_async_result_value_only

# endregion
