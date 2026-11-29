# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Discovery API one call after another.

This module mirrors :py:mod:`aas_testing_client3_2.discovery`, and checks the effect
of the operations which change the server (see
:py:mod:`aas_testing_client3_2.sequential`). The operations which only read are
the same as there.
"""

from typing import Callable, List, Sequence

import aas_core3_2.types as aas_types
import icontract

from aas_client3_2 import discovery as _client
from aas_client3_2 import http

from aas_testing_client3_2 import _checks
from aas_testing_client3_2 import _snapshots
from aas_testing_client3_2 import discovery as _base


def _stored_links(
    server: http.Server, aas_identifier: str
) -> Callable[[], List[aas_types.SpecificAssetID]]:
    """Give the function which reads the asset links of the shell as stored."""
    return lambda: _client.get_all_asset_links_by_id(server, aas_identifier)


# region Operations which only read

get_all_asset_administration_shell_ids_by_asset_link = (
    _base.get_all_asset_administration_shell_ids_by_asset_link
)
search_all_asset_administration_shell_ids_by_asset_link = (
    _base.search_all_asset_administration_shell_ids_by_asset_link
)
get_all_asset_links_by_id = _base.get_all_asset_links_by_id

# endregion


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server, aas_identifier: _stored_links(server, aas_identifier)
)
@icontract.snapshot(
    lambda server, aas_identifier: _snapshots.Later(
        _stored_links(server, aas_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD, specific_asset_ids:
    OLD.after.value is not None
    and _checks.same_asset_links(specific_asset_ids, OLD.after.value),
    "Part 2 creates or replaces all the asset links of the shell, so the server "
    "gives back exactly the sent ones",
)
# fmt: on
def post_all_asset_links_by_id(
    server: http.Server,
    aas_identifier: str,
    specific_asset_ids: Sequence[aas_types.SpecificAssetID],
) -> List[aas_types.SpecificAssetID]:
    """
    Create or replace the asset links of the shell, and check that they are stored.

    See :py:func:`aas_testing_client3_2.discovery.post_all_asset_links_by_id`.
    """
    return _base.post_all_asset_links_by_id(server, aas_identifier, specific_asset_ids)


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server, aas_identifier: _stored_links(server, aas_identifier)
)
@icontract.snapshot(
    lambda server, aas_identifier: _snapshots.Later(
        _stored_links(server, aas_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD: not OLD.after.state.exists or len(OLD.after.value or []) == 0,
    "The deleted asset links are gone; Part 2 does not say whether reading them "
    "afterwards gives 404 or no links, so we accept both",
)
# fmt: on
def delete_all_asset_links_by_id(server: http.Server, aas_identifier: str) -> None:
    """
    Delete all the asset links of the shell, and check that they are gone.

    See :py:func:`aas_testing_client3_2.discovery.delete_all_asset_links_by_id`.
    """
    _base.delete_all_asset_links_by_id(server, aas_identifier)
