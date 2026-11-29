# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Asset Administration Shell Basic Discovery API, from several
threads at once.

This module mirrors :py:mod:`aas_testing_client3_2.discovery`, with the same contracts
of each single call, which hold also when the calls overlap. The resources of this API
are not tracked in a history, so the operations are the same as there.
"""

from aas_testing_client3_2 import discovery as _base

# region Operations which are the same as in the testing client

get_all_asset_administration_shell_ids_by_asset_link = (
    _base.get_all_asset_administration_shell_ids_by_asset_link
)
search_all_asset_administration_shell_ids_by_asset_link = (
    _base.search_all_asset_administration_shell_ids_by_asset_link
)
get_all_asset_links_by_id = _base.get_all_asset_links_by_id
post_all_asset_links_by_id = _base.post_all_asset_links_by_id
delete_all_asset_links_by_id = _base.delete_all_asset_links_by_id

# endregion
