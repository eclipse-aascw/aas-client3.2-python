# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the AASX File Server API, from several threads at once.

This module mirrors :py:mod:`aas_testing_client3_2.aasx_file_server`, with the same
contracts of each single call, which hold also when the calls overlap. The resources of
this API are not tracked in a history, so the operations are the same as there.
"""

from aas_testing_client3_2 import aasx_file_server as _base

# region Operations which are the same as in the testing client

get_all_aasx_package_ids = _base.get_all_aasx_package_ids
post_aasx_package = _base.post_aasx_package
get_aasx_by_package_id = _base.get_aasx_by_package_id
put_aasx_by_package_id = _base.put_aasx_by_package_id
delete_aasx_by_package_id = _base.delete_aasx_by_package_id
post_async_aasx_package = _base.post_async_aasx_package
get_aasx_async_status = _base.get_aasx_async_status
get_aasx_async_result = _base.get_aasx_async_result

# endregion
