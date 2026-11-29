# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Submodel Registry API one call after another.

This module mirrors :py:mod:`aas_testing_client3_2.submodel_registry`, and checks
the effect of the operations which change the server (see
:py:mod:`aas_testing_client3_2.sequential`). The operations which only read are
the same as there.
"""

import collections
from typing import Callable, Sequence

import aas_core3_2.types as aas_types
import icontract

from aas_client3_2 import http
from aas_client3_2 import submodel_registry as _client

from aas_testing_client3_2 import _progress
from aas_testing_client3_2 import _snapshots
from aas_testing_client3_2 import submodel_registry as _base


def _stored_descriptor(
    server: http.Server, submodel_identifier: str
) -> Callable[[], aas_types.SubmodelDescriptor]:
    """Give the function which reads the submodel descriptor as stored."""
    return lambda: _client.get_submodel_descriptor_by_id(server, submodel_identifier)


# region Operations which only read

get_all_submodel_descriptors = _base.get_all_submodel_descriptors
get_submodel_descriptor_by_id = _base.get_submodel_descriptor_by_id
query_submodel_descriptors = _base.query_submodel_descriptors
query_submodel_descriptor_ids = _base.query_submodel_descriptor_ids

# endregion

# region Bulk operations

# NOTE (mristin):
# The bulk operations are asynchronous: the server accepts them, and carries them
# out later. Their effect is only known once the status or the result tells that
# they finished, so a snapshot after the call would see an arbitrary intermediate
# state. Hence we read the affected descriptors before the call, and check them
# once the outcome is known (see _progress.submitted).


def _stored_descriptors(
    server: http.Server, submodel_descriptors: Sequence[aas_types.SubmodelDescriptor]
) -> _progress.Effect:
    """Give the effect of a bulk request which stores the submodel descriptors."""
    counts = collections.Counter(descriptor.id for descriptor in submodel_descriptors)
    return _snapshots.bulk_effect(
        {
            descriptor.id: _stored_descriptor(server, descriptor.id)
            for descriptor in submodel_descriptors
        },
        {
            descriptor.id: descriptor
            for descriptor in submodel_descriptors
            if counts[descriptor.id] == 1
        },
    )


def _deleted_descriptors(
    server: http.Server, submodel_identifiers: Sequence[str]
) -> _progress.Effect:
    """Give the effect of a bulk request which deletes the submodel descriptors."""
    return _snapshots.bulk_effect(
        {
            submodel_identifier: _stored_descriptor(server, submodel_identifier)
            for submodel_identifier in submodel_identifiers
        },
        dict.fromkeys(submodel_identifiers),
    )


bulk_post_submodel = _progress.submitted("bulk", _stored_descriptors)(
    _base.bulk_post_submodel
)
bulk_put_submodel_descriptors_by_id = _progress.submitted("bulk", _stored_descriptors)(
    _base.bulk_put_submodel_descriptors_by_id
)
bulk_delete_submodel_descriptors_by_id = _progress.submitted(
    "bulk", _deleted_descriptors
)(_base.bulk_delete_submodel_descriptors_by_id)

# endregion


@_snapshots.unchanged_if_rejected(
    lambda server, submodel_descriptor: _stored_descriptor(
        server, submodel_descriptor.id
    )
)
@icontract.snapshot(
    lambda server, submodel_descriptor: _snapshots.Later(
        _stored_descriptor(server, submodel_descriptor.id)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD, submodel_descriptor: _snapshots.same(
        submodel_descriptor, OLD.after.value
    ),
    "The server stores the submodel descriptor as sent",
)
def post_submodel_descriptor(
    server: http.Server, submodel_descriptor: aas_types.SubmodelDescriptor
) -> aas_types.SubmodelDescriptor:
    """
    Register a new submodel descriptor, and check that the server stores it.

    See :py:func:`aas_testing_client3_2.submodel_registry.post_submodel_descriptor`.
    """
    return _base.post_submodel_descriptor(server, submodel_descriptor)


@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.read(
        _stored_descriptor(server, submodel_identifier)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.Later(
        _stored_descriptor(server, submodel_identifier)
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
def _put_submodel_descriptor_by_id(
    server: http.Server,
    submodel_identifier: str,
    submodel_descriptor: aas_types.SubmodelDescriptor,
) -> _snapshots.Outcome[None]:
    return _snapshots.call(
        server,
        lambda recorded: _base.put_submodel_descriptor_by_id(
            recorded, submodel_identifier, submodel_descriptor
        ),
    )


@_snapshots.unchanged_if_rejected(
    lambda server, submodel_identifier: _stored_descriptor(server, submodel_identifier)
)
def put_submodel_descriptor_by_id(
    server: http.Server,
    submodel_identifier: str,
    submodel_descriptor: aas_types.SubmodelDescriptor,
) -> None:
    """
    Create or replace the submodel descriptor, and check that the server stores it.

    See :py:func:`aas_testing_client3_2.submodel_registry.put_submodel_descriptor_by_id`.
    """
    _put_submodel_descriptor_by_id(server, submodel_identifier, submodel_descriptor)


@_snapshots.unchanged_if_rejected(
    lambda server, submodel_identifier: _stored_descriptor(server, submodel_identifier)
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.Later(
        _stored_descriptor(server, submodel_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD: not OLD.after.state.exists,
    "The deleted submodel descriptor is gone",
)
def delete_submodel_descriptor_by_id(
    server: http.Server, submodel_identifier: str
) -> None:
    """
    Unregister the submodel descriptor, and check that it is gone.

    See :py:func:`aas_testing_client3_2.submodel_registry.delete_submodel_descriptor_by_id`.
    """
    _base.delete_submodel_descriptor_by_id(server, submodel_identifier)
