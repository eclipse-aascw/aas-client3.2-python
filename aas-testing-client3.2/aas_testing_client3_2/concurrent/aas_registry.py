# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Asset Administration Shell Registry API, from several threads
at once.

This module mirrors :py:mod:`aas_testing_client3_2.aas_registry`, with the same
contracts of each single call, which hold also when the calls overlap. If the transport
of the server carries a history (see
:py:mod:`aas_testing_client3_2.concurrent.history`), the writes of whole shell
descriptors are recorded in it, and every read of a shell descriptor by its identifier
is checked against them.
"""

from typing import Sequence

import aas_core3_2.types as aas_types

from aas_client3_2 import http

from aas_testing_client3_2 import _tracking
from aas_testing_client3_2 import aas_registry as _base


def _key(server: http.Server, identifier: str) -> object:
    """Identify the shell descriptor in the history of the server."""
    return ("shell descriptor", server.base_url, identifier)


# region Operations which are the same as in the testing client

get_all_asset_administration_shell_descriptors = (
    _base.get_all_asset_administration_shell_descriptors
)
get_all_submodel_descriptors_through_superpath = (
    _base.get_all_submodel_descriptors_through_superpath
)
get_submodel_descriptor_by_id_through_superpath = (
    _base.get_submodel_descriptor_by_id_through_superpath
)
query_asset_administration_shell_descriptors = (
    _base.query_asset_administration_shell_descriptors
)
query_asset_administration_shell_descriptor_ids = (
    _base.query_asset_administration_shell_descriptor_ids
)

# endregion


def post_asset_administration_shell_descriptor(
    server: http.Server,
    asset_administration_shell_descriptor: aas_types.AssetAdministrationShellDescriptor,
) -> aas_types.AssetAdministrationShellDescriptor:
    """
    Write the whole shell descriptor, and record the write in the history.

    See :py:func:`aas_testing_client3_2.aas_registry.post_asset_administration_shell_descriptor`.
    """
    with _tracking.writing(
        server,
        _key(server, asset_administration_shell_descriptor.id),
        asset_administration_shell_descriptor,
    ):
        return _base.post_asset_administration_shell_descriptor(
            server, asset_administration_shell_descriptor
        )


def get_asset_administration_shell_descriptor_by_id(
    server: http.Server, aas_identifier: str
) -> aas_types.AssetAdministrationShellDescriptor:
    """
    Read the shell descriptor, and check the read against the history.

    See :py:func:`aas_testing_client3_2.aas_registry.get_asset_administration_shell_descriptor_by_id`.
    """
    return _tracking.reading(
        server,
        _key(server, aas_identifier),
        lambda: _base.get_asset_administration_shell_descriptor_by_id(
            server, aas_identifier
        ),
        _tracking.representation(None),
    )


def put_asset_administration_shell_descriptor_by_id(
    server: http.Server,
    aas_identifier: str,
    asset_administration_shell_descriptor: aas_types.AssetAdministrationShellDescriptor,
) -> None:
    """
    Write the whole shell descriptor, and record the write in the history.

    See :py:func:`aas_testing_client3_2.aas_registry.put_asset_administration_shell_descriptor_by_id`.
    """
    with _tracking.writing(
        server, _key(server, aas_identifier), asset_administration_shell_descriptor
    ):
        _base.put_asset_administration_shell_descriptor_by_id(
            server, aas_identifier, asset_administration_shell_descriptor
        )


def delete_asset_administration_shell_descriptor_by_id(
    server: http.Server, aas_identifier: str
) -> None:
    """
    Write the whole shell descriptor, and record the write in the history.

    See :py:func:`aas_testing_client3_2.aas_registry.delete_asset_administration_shell_descriptor_by_id`.
    """
    with _tracking.writing(server, _key(server, aas_identifier), None):
        _base.delete_asset_administration_shell_descriptor_by_id(server, aas_identifier)


def post_submodel_descriptor_through_superpath(
    server: http.Server,
    aas_identifier: str,
    submodel_descriptor: aas_types.SubmodelDescriptor,
) -> aas_types.SubmodelDescriptor:
    """
    Change the shell descriptor in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.aas_registry.post_submodel_descriptor_through_superpath`.

    The operation changes the shell descriptor only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, aas_identifier))
    return _base.post_submodel_descriptor_through_superpath(
        server, aas_identifier, submodel_descriptor
    )


def put_submodel_descriptor_by_id_through_superpath(
    server: http.Server,
    aas_identifier: str,
    submodel_identifier: str,
    submodel_descriptor: aas_types.SubmodelDescriptor,
) -> None:
    """
    Change the shell descriptor in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.aas_registry.put_submodel_descriptor_by_id_through_superpath`.

    The operation changes the shell descriptor only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, aas_identifier))
    _base.put_submodel_descriptor_by_id_through_superpath(
        server, aas_identifier, submodel_identifier, submodel_descriptor
    )


def delete_submodel_descriptor_by_id_through_superpath(
    server: http.Server, aas_identifier: str, submodel_identifier: str
) -> None:
    """
    Change the shell descriptor in part, and stop tracking it.

    See :py:func:`aas_testing_client3_2.aas_registry.delete_submodel_descriptor_by_id_through_superpath`.

    The operation changes the shell descriptor only in part, so its reads
    are not checked any more.
    """
    _tracking.untrack(server, _key(server, aas_identifier))
    _base.delete_submodel_descriptor_by_id_through_superpath(
        server, aas_identifier, submodel_identifier
    )


def bulk_post_asset_administration_shell_descriptor(
    server: http.Server,
    asset_administration_shell_descriptors: Sequence[
        aas_types.AssetAdministrationShellDescriptor
    ],
) -> aas_types.OperationHandle:
    """
    Start the bulk operation, and stop tracking its resources.

    See :py:func:`aas_testing_client3_2.aas_registry.bulk_post_asset_administration_shell_descriptor`.

    The bulk operation changes the resources asynchronously, so their
    reads are not checked any more.
    """
    for item in asset_administration_shell_descriptors:
        _tracking.untrack(server, _key(server, item.id))
    return _base.bulk_post_asset_administration_shell_descriptor(
        server, asset_administration_shell_descriptors
    )


def bulk_put_asset_administration_shell_descriptor_by_id(
    server: http.Server,
    asset_administration_shell_descriptors: Sequence[
        aas_types.AssetAdministrationShellDescriptor
    ],
) -> aas_types.OperationHandle:
    """
    Start the bulk operation, and stop tracking its resources.

    See :py:func:`aas_testing_client3_2.aas_registry.bulk_put_asset_administration_shell_descriptor_by_id`.

    The bulk operation changes the resources asynchronously, so their
    reads are not checked any more.
    """
    for item in asset_administration_shell_descriptors:
        _tracking.untrack(server, _key(server, item.id))
    return _base.bulk_put_asset_administration_shell_descriptor_by_id(
        server, asset_administration_shell_descriptors
    )


def bulk_delete_asset_administration_shell_descriptor_by_id(
    server: http.Server, aas_identifiers: Sequence[str]
) -> aas_types.OperationHandle:
    """
    Start the bulk operation, and stop tracking its resources.

    See :py:func:`aas_testing_client3_2.aas_registry.bulk_delete_asset_administration_shell_descriptor_by_id`.

    The bulk operation changes the resources asynchronously, so their
    reads are not checked any more.
    """
    for item in aas_identifiers:
        _tracking.untrack(server, _key(server, item))
    return _base.bulk_delete_asset_administration_shell_descriptor_by_id(
        server, aas_identifiers
    )
