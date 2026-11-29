# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Asset Administration Shell Basic Discovery API.

This module mirrors :py:mod:`aas_client3_2.discovery` with the same function names
and signatures. The preconditions check the arguments, so that a failure is due to
the server, not the test. The postconditions check the responses of the server
against the specification.

An unexpected status code raises the errors of :py:mod:`aas_client3_2.errors`, as
in the client, since the client already accepts exactly the status codes of
the specification.
"""

from typing import List, Optional, Sequence

import aas_core3_2.types as aas_types
import icontract

from aas_client3_2 import discovery
from aas_client3_2 import http
from aas_client3_2 import query_results

from aas_testing_client3_2 import _checks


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
def _get_all_asset_administration_shell_ids_by_asset_link(
    server: http.Server,
    *,
    asset_ids: Optional[Sequence[aas_types.SpecificAssetID]],
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[query_results.IdsResult]:
    return _checks.exchange(
        server,
        discovery._build_get_all_asset_administration_shell_ids_by_asset_link(
            server.base_url, asset_ids=asset_ids, limit=limit, cursor=cursor
        ),
        discovery._parse_get_all_asset_administration_shell_ids_by_asset_link,
    )


# fmt: off
@icontract.require(
    lambda asset_ids:
    asset_ids is None
    or all(_checks.verifies(asset_id) for asset_id in asset_ids)
)
@icontract.require(lambda limit: limit is None or limit >= 1)
# fmt: on
@icontract.snapshot(lambda asset_ids: _checks.frozen(asset_ids))
@icontract.ensure(
    lambda OLD, asset_ids: _checks.unchanged(OLD.asset_ids, asset_ids),
    "The client does not change the argument asset_ids",
)
@_checks.checked_errors
def get_all_asset_administration_shell_ids_by_asset_link(
    server: http.Server,
    *,
    asset_ids: Optional[Sequence[aas_types.SpecificAssetID]] = None,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> query_results.IdsResult:
    """
    List a page of the identifiers of the shells linked to all the given asset IDs.

    :param server: where to send the request
    :param asset_ids: if set, only the shells linked to all these asset IDs
    :param limit: maximum number of the identifiers in the page
    :param cursor: where to continue the listing from
    :returns: a page of the identifiers of the shells
    :implements GetAllAssetAdministrationShellIdsByAssetLink: ``GET /lookup/shells``
    """
    return _get_all_asset_administration_shell_ids_by_asset_link(
        server, asset_ids=asset_ids, limit=limit, cursor=cursor
    ).value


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
def _search_all_asset_administration_shell_ids_by_asset_link(
    server: http.Server,
    asset_links: Sequence[aas_types.AssetLink],
    *,
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[query_results.IdsResult]:
    return _checks.exchange(
        server,
        discovery._build_search_all_asset_administration_shell_ids_by_asset_link(
            server.base_url, asset_links, limit=limit, cursor=cursor
        ),
        discovery._parse_search_all_asset_administration_shell_ids_by_asset_link,
    )


# fmt: off
@icontract.require(
    lambda asset_links:
    all(_checks.verifies(asset_link) for asset_link in asset_links)
)
@icontract.require(lambda limit: limit is None or limit >= 1)
# fmt: on
@icontract.snapshot(lambda asset_links: _checks.frozen(asset_links))
@icontract.ensure(
    lambda OLD, asset_links: _checks.unchanged(OLD.asset_links, asset_links),
    "The client does not change the argument asset_links",
)
@_checks.checked_errors
def search_all_asset_administration_shell_ids_by_asset_link(
    server: http.Server,
    asset_links: Sequence[aas_types.AssetLink],
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> query_results.IdsResult:
    """
    List a page of the identifiers of the shells linked to all :paramref:`asset_links`.

    :param server: where to send the request
    :param asset_links: the asset links which all must match
    :param limit: maximum number of the identifiers in the page
    :param cursor: where to continue the listing from
    :returns: a page of the identifiers of the shells
    :implements SearchAllAssetAdministrationShellIdsByAssetLink: ``POST /lookup/shellsByAssetLink``
    """
    return _search_all_asset_administration_shell_ids_by_asset_link(
        server, asset_links, limit=limit, cursor=cursor
    ).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(
    lambda result: all(_checks.verifies(asset_id) for asset_id in result.value)
)
# fmt: on
def _get_all_asset_links_by_id(
    server: http.Server, aas_identifier: str
) -> _checks.Exchange[List[aas_types.SpecificAssetID]]:
    return _checks.exchange(
        server,
        discovery._build_get_all_asset_links_by_id(server.base_url, aas_identifier),
        discovery._parse_get_all_asset_links_by_id,
    )


@icontract.require(lambda aas_identifier: len(aas_identifier) > 0)
@_checks.checked_errors
def get_all_asset_links_by_id(
    server: http.Server, aas_identifier: str
) -> List[aas_types.SpecificAssetID]:
    """
    Get the asset IDs linked to the shell with the given identifier.

    :param server: where to send the request
    :param aas_identifier: identifier of the Asset Administration Shell
    :returns: the linked asset IDs
    :implements GetAllAssetLinksById: ``GET /lookup/shells/{aasIdentifier}``
    """
    return _get_all_asset_links_by_id(server, aas_identifier).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(
    lambda result: all(_checks.verifies(asset_id) for asset_id in result.value)
)
@icontract.ensure(
    lambda specific_asset_ids, result:
    _checks.same_asset_links(specific_asset_ids, result.value),
    "The server gives the links as they were sent"
)
# fmt: on
def _post_all_asset_links_by_id(
    server: http.Server,
    aas_identifier: str,
    specific_asset_ids: Sequence[aas_types.SpecificAssetID],
) -> _checks.Exchange[List[aas_types.SpecificAssetID]]:
    return _checks.exchange(
        server,
        discovery._build_post_all_asset_links_by_id(
            server.base_url, aas_identifier, specific_asset_ids
        ),
        discovery._parse_post_all_asset_links_by_id,
        location_on_201=False,
    )


# fmt: off
@icontract.require(lambda aas_identifier: len(aas_identifier) > 0)
@icontract.require(
    lambda specific_asset_ids:
    len(specific_asset_ids) > 0
    and all(_checks.verifies(asset_id) for asset_id in specific_asset_ids)
)
@icontract.require(
    lambda specific_asset_ids:
    all(
        asset_id.external_subject_id is None
        for asset_id in specific_asset_ids
        if asset_id.name == "globalAssetId"
    ),
    "Part 2 forbids an external subject ID for the global asset ID"
)
# fmt: on
@icontract.snapshot(lambda specific_asset_ids: _checks.frozen(specific_asset_ids))
@icontract.ensure(
    lambda OLD, specific_asset_ids: _checks.unchanged(OLD.specific_asset_ids, specific_asset_ids),
    "The client does not change the argument specific_asset_ids",
)
@_checks.checked_errors
def post_all_asset_links_by_id(
    server: http.Server,
    aas_identifier: str,
    specific_asset_ids: Sequence[aas_types.SpecificAssetID],
) -> List[aas_types.SpecificAssetID]:
    """
    Create or replace all the asset IDs linked to the shell with the given identifier.

    :param server: where to send the request
    :param aas_identifier: identifier of the Asset Administration Shell
    :param specific_asset_ids: the asset IDs to be linked
    :returns: the linked asset IDs, as stored by the server
    :implements PostAllAssetLinksById: ``POST /lookup/shells/{aasIdentifier}``
    """
    return _post_all_asset_links_by_id(server, aas_identifier, specific_asset_ids).value


@icontract.require(lambda aas_identifier: len(aas_identifier) > 0)
@_checks.checked_errors
def delete_all_asset_links_by_id(server: http.Server, aas_identifier: str) -> None:
    """
    Delete all the asset IDs linked to the shell with the given identifier.

    :param server: where to send the request
    :param aas_identifier: identifier of the Asset Administration Shell
    :implements DeleteAllAssetLinksById: ``DELETE /lookup/shells/{aasIdentifier}``
    """
    _checks.exchange(
        server,
        discovery._build_delete_all_asset_links_by_id(server.base_url, aas_identifier),
        discovery._parse_delete_all_asset_links_by_id,
    )
