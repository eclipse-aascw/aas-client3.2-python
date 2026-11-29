# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Asset Administration Shell Registry API one call after
another.

This module mirrors :py:mod:`aas_testing_client3_2.aas_registry`, and checks
the effect of the operations which change the server (see
:py:mod:`aas_testing_client3_2.sequential`). The operations which only read are
the same as there.
"""

import collections
from typing import Callable, Sequence

import aas_core3_2.types as aas_types
import icontract

from aas_client3_2 import aas_registry as _client
from aas_client3_2 import http

from aas_testing_client3_2 import _progress
from aas_testing_client3_2 import _snapshots
from aas_testing_client3_2 import aas_registry as _base


def _stored_shell_descriptor(
    server: http.Server, aas_identifier: str
) -> Callable[[], aas_types.AssetAdministrationShellDescriptor]:
    """Give the function which reads the shell descriptor as stored."""
    return lambda: _client.get_asset_administration_shell_descriptor_by_id(
        server, aas_identifier
    )


def _stored_submodel_descriptor(
    server: http.Server, aas_identifier: str, submodel_identifier: str
) -> Callable[[], aas_types.SubmodelDescriptor]:
    """Give the function which reads the submodel descriptor of the shell as stored."""
    return lambda: _client.get_submodel_descriptor_by_id_through_superpath(
        server, aas_identifier, submodel_identifier
    )


# region Operations which only read

get_all_asset_administration_shell_descriptors = (
    _base.get_all_asset_administration_shell_descriptors
)
get_asset_administration_shell_descriptor_by_id = (
    _base.get_asset_administration_shell_descriptor_by_id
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

# region Bulk operations

# NOTE (mristin):
# The bulk operations are asynchronous: the server accepts them, and carries them
# out later. Their effect is only known once the status or the result tells that
# they finished, so a snapshot after the call would see an arbitrary intermediate
# state. Hence we read the affected descriptors before the call, and check them
# once the outcome is known (see _progress.submitted).


def _stored_shell_descriptors(
    server: http.Server,
    asset_administration_shell_descriptors: Sequence[
        aas_types.AssetAdministrationShellDescriptor
    ],
) -> _progress.Effect:
    """Give the effect of a bulk request which stores the shell descriptors."""
    counts = collections.Counter(
        descriptor.id for descriptor in asset_administration_shell_descriptors
    )
    return _snapshots.bulk_effect(
        {
            descriptor.id: _stored_shell_descriptor(server, descriptor.id)
            for descriptor in asset_administration_shell_descriptors
        },
        {
            descriptor.id: descriptor
            for descriptor in asset_administration_shell_descriptors
            if counts[descriptor.id] == 1
        },
    )


def _deleted_shell_descriptors(
    server: http.Server, aas_identifiers: Sequence[str]
) -> _progress.Effect:
    """Give the effect of a bulk request which deletes the shell descriptors."""
    return _snapshots.bulk_effect(
        {
            aas_identifier: _stored_shell_descriptor(server, aas_identifier)
            for aas_identifier in aas_identifiers
        },
        dict.fromkeys(aas_identifiers),
    )


bulk_post_asset_administration_shell_descriptor = _progress.submitted(
    "bulk", _stored_shell_descriptors
)(_base.bulk_post_asset_administration_shell_descriptor)
bulk_put_asset_administration_shell_descriptor_by_id = _progress.submitted(
    "bulk", _stored_shell_descriptors
)(_base.bulk_put_asset_administration_shell_descriptor_by_id)
bulk_delete_asset_administration_shell_descriptor_by_id = _progress.submitted(
    "bulk", _deleted_shell_descriptors
)(_base.bulk_delete_asset_administration_shell_descriptor_by_id)

# endregion

# region Shell descriptors


@_snapshots.unchanged_if_rejected(
    lambda server, asset_administration_shell_descriptor: _stored_shell_descriptor(
        server, asset_administration_shell_descriptor.id
    )
)
@icontract.snapshot(
    lambda server, asset_administration_shell_descriptor: _snapshots.Later(
        _stored_shell_descriptor(server, asset_administration_shell_descriptor.id)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD, asset_administration_shell_descriptor: _snapshots.same(
        asset_administration_shell_descriptor, OLD.after.value
    ),
    "The server stores the shell descriptor as sent",
)
def post_asset_administration_shell_descriptor(
    server: http.Server,
    asset_administration_shell_descriptor: aas_types.AssetAdministrationShellDescriptor,
) -> aas_types.AssetAdministrationShellDescriptor:
    """
    Register a new shell descriptor, and check that the server stores it.

    See :py:func:`aas_testing_client3_2.aas_registry.post_asset_administration_shell_descriptor`.
    """
    return _base.post_asset_administration_shell_descriptor(
        server, asset_administration_shell_descriptor
    )


@icontract.snapshot(
    lambda server, aas_identifier: _snapshots.read(
        _stored_shell_descriptor(server, aas_identifier)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server, aas_identifier: _snapshots.Later(
        _stored_shell_descriptor(server, aas_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD, result: (result.status_code == 201) == (not OLD.before.exists),
    "The server responds with 201 if it created the shell descriptor, "
    "and with 204 if it replaced it",
)
@icontract.ensure(
    lambda OLD, asset_administration_shell_descriptor: _snapshots.same(
        asset_administration_shell_descriptor, OLD.after.value
    ),
    "The server stores the shell descriptor as sent",
)
def _put_asset_administration_shell_descriptor_by_id(
    server: http.Server,
    aas_identifier: str,
    asset_administration_shell_descriptor: aas_types.AssetAdministrationShellDescriptor,
) -> _snapshots.Outcome[None]:
    return _snapshots.call(
        server,
        lambda recorded: _base.put_asset_administration_shell_descriptor_by_id(
            recorded, aas_identifier, asset_administration_shell_descriptor
        ),
    )


@_snapshots.unchanged_if_rejected(
    lambda server, aas_identifier: _stored_shell_descriptor(server, aas_identifier)
)
def put_asset_administration_shell_descriptor_by_id(
    server: http.Server,
    aas_identifier: str,
    asset_administration_shell_descriptor: aas_types.AssetAdministrationShellDescriptor,
) -> None:
    """
    Create or replace the shell descriptor, and check that the server stores it.

    See :py:func:`aas_testing_client3_2.aas_registry.put_asset_administration_shell_descriptor_by_id`.
    """
    _put_asset_administration_shell_descriptor_by_id(
        server, aas_identifier, asset_administration_shell_descriptor
    )


@_snapshots.unchanged_if_rejected(
    lambda server, aas_identifier: _stored_shell_descriptor(server, aas_identifier)
)
@icontract.snapshot(
    lambda server, aas_identifier: _snapshots.Later(
        _stored_shell_descriptor(server, aas_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD: not OLD.after.state.exists,
    "The deleted shell descriptor is gone",
)
def delete_asset_administration_shell_descriptor_by_id(
    server: http.Server, aas_identifier: str
) -> None:
    """
    Unregister the shell descriptor, and check that it is gone.

    See :py:func:`aas_testing_client3_2.aas_registry.delete_asset_administration_shell_descriptor_by_id`.
    """
    _base.delete_asset_administration_shell_descriptor_by_id(server, aas_identifier)


# endregion

# region Submodel descriptors of a shell


@_snapshots.unchanged_if_rejected(
    lambda server, aas_identifier, submodel_descriptor: _stored_submodel_descriptor(
        server, aas_identifier, submodel_descriptor.id
    )
)
@icontract.snapshot(
    lambda server, aas_identifier, submodel_descriptor: _snapshots.Later(
        _stored_submodel_descriptor(server, aas_identifier, submodel_descriptor.id)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD, submodel_descriptor: _snapshots.same(
        submodel_descriptor, OLD.after.value
    ),
    "The server stores the submodel descriptor as sent",
)
def post_submodel_descriptor_through_superpath(
    server: http.Server,
    aas_identifier: str,
    submodel_descriptor: aas_types.SubmodelDescriptor,
) -> aas_types.SubmodelDescriptor:
    """
    Register a new submodel descriptor of the shell, and check that it is stored.

    See :py:func:`aas_testing_client3_2.aas_registry.post_submodel_descriptor_through_superpath`.
    """
    return _base.post_submodel_descriptor_through_superpath(
        server, aas_identifier, submodel_descriptor
    )


@icontract.snapshot(
    lambda server, aas_identifier, submodel_identifier: _snapshots.read(
        _stored_submodel_descriptor(server, aas_identifier, submodel_identifier)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server, aas_identifier, submodel_identifier: _snapshots.Later(
        _stored_submodel_descriptor(server, aas_identifier, submodel_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD, result: (result.status_code == 201) == (not OLD.before.exists),
    "The server responds with 201 if it created the submodel descriptor, "
    "and with 204 if it replaced it",
)
@icontract.ensure(
    lambda OLD, submodel_descriptor: _snapshots.same(
        submodel_descriptor, OLD.after.value
    ),
    "The server stores the submodel descriptor as sent",
)
def _put_submodel_descriptor_by_id_through_superpath(
    server: http.Server,
    aas_identifier: str,
    submodel_identifier: str,
    submodel_descriptor: aas_types.SubmodelDescriptor,
) -> _snapshots.Outcome[None]:
    return _snapshots.call(
        server,
        lambda recorded: _base.put_submodel_descriptor_by_id_through_superpath(
            recorded, aas_identifier, submodel_identifier, submodel_descriptor
        ),
    )


@_snapshots.unchanged_if_rejected(
    lambda server, aas_identifier, submodel_identifier: _stored_submodel_descriptor(
        server, aas_identifier, submodel_identifier
    )
)
def put_submodel_descriptor_by_id_through_superpath(
    server: http.Server,
    aas_identifier: str,
    submodel_identifier: str,
    submodel_descriptor: aas_types.SubmodelDescriptor,
) -> None:
    """
    Create or replace the submodel descriptor of the shell, and check that it is stored.

    See :py:func:`aas_testing_client3_2.aas_registry.put_submodel_descriptor_by_id_through_superpath`.
    """
    _put_submodel_descriptor_by_id_through_superpath(
        server, aas_identifier, submodel_identifier, submodel_descriptor
    )


@_snapshots.unchanged_if_rejected(
    lambda server, aas_identifier, submodel_identifier: _stored_submodel_descriptor(
        server, aas_identifier, submodel_identifier
    )
)
@icontract.snapshot(
    lambda server, aas_identifier, submodel_identifier: _snapshots.Later(
        _stored_submodel_descriptor(server, aas_identifier, submodel_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD: not OLD.after.state.exists,
    "The deleted submodel descriptor is gone",
)
def delete_submodel_descriptor_by_id_through_superpath(
    server: http.Server, aas_identifier: str, submodel_identifier: str
) -> None:
    """
    Unregister the submodel descriptor of the shell, and check that it is gone.

    See :py:func:`aas_testing_client3_2.aas_registry.delete_submodel_descriptor_by_id_through_superpath`.
    """
    _base.delete_submodel_descriptor_by_id_through_superpath(
        server, aas_identifier, submodel_identifier
    )


# endregion
