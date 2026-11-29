# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Submodel Registry API, from several threads at once.

This module mirrors :py:mod:`aas_testing_client3_2.submodel_registry`, with the same
contracts of each single call, which hold also when the calls overlap. If the transport
of the server carries a history (see
:py:mod:`aas_testing_client3_2.concurrent.history`), the writes of whole submodel
descriptors are recorded in it, and every read of a submodel descriptor by its
identifier is checked against them.
"""

from typing import Sequence

import aas_core3_2.types as aas_types

from aas_client3_2 import http

from aas_testing_client3_2 import _tracking
from aas_testing_client3_2 import submodel_registry as _base


def _key(server: http.Server, identifier: str) -> object:
    """Identify the submodel descriptor in the history of the server."""
    return ("submodel descriptor", server.base_url, identifier)


# region Operations which are the same as in the testing client

get_all_submodel_descriptors = _base.get_all_submodel_descriptors
query_submodel_descriptors = _base.query_submodel_descriptors
query_submodel_descriptor_ids = _base.query_submodel_descriptor_ids

# endregion


def post_submodel_descriptor(
    server: http.Server, submodel_descriptor: aas_types.SubmodelDescriptor
) -> aas_types.SubmodelDescriptor:
    """
    Write the whole submodel descriptor, and record the write in the history.

    See :py:func:`aas_testing_client3_2.submodel_registry.post_submodel_descriptor`.
    """
    with _tracking.writing(
        server, _key(server, submodel_descriptor.id), submodel_descriptor
    ):
        return _base.post_submodel_descriptor(server, submodel_descriptor)


def get_submodel_descriptor_by_id(
    server: http.Server, submodel_identifier: str
) -> aas_types.SubmodelDescriptor:
    """
    Read the submodel descriptor, and check the read against the history.

    See :py:func:`aas_testing_client3_2.submodel_registry.get_submodel_descriptor_by_id`.
    """
    return _tracking.reading(
        server,
        _key(server, submodel_identifier),
        lambda: _base.get_submodel_descriptor_by_id(server, submodel_identifier),
        _tracking.representation(None),
    )


def put_submodel_descriptor_by_id(
    server: http.Server,
    submodel_identifier: str,
    submodel_descriptor: aas_types.SubmodelDescriptor,
) -> None:
    """
    Write the whole submodel descriptor, and record the write in the history.

    See :py:func:`aas_testing_client3_2.submodel_registry.put_submodel_descriptor_by_id`.
    """
    with _tracking.writing(
        server, _key(server, submodel_identifier), submodel_descriptor
    ):
        _base.put_submodel_descriptor_by_id(
            server, submodel_identifier, submodel_descriptor
        )


def delete_submodel_descriptor_by_id(
    server: http.Server, submodel_identifier: str
) -> None:
    """
    Write the whole submodel descriptor, and record the write in the history.

    See :py:func:`aas_testing_client3_2.submodel_registry.delete_submodel_descriptor_by_id`.
    """
    with _tracking.writing(server, _key(server, submodel_identifier), None):
        _base.delete_submodel_descriptor_by_id(server, submodel_identifier)


def bulk_post_submodel(
    server: http.Server, submodel_descriptors: Sequence[aas_types.SubmodelDescriptor]
) -> aas_types.OperationHandle:
    """
    Start the bulk operation, and stop tracking its resources.

    See :py:func:`aas_testing_client3_2.submodel_registry.bulk_post_submodel`.

    The bulk operation changes the resources asynchronously, so their
    reads are not checked any more.
    """
    for item in submodel_descriptors:
        _tracking.untrack(server, _key(server, item.id))
    return _base.bulk_post_submodel(server, submodel_descriptors)


def bulk_put_submodel_descriptors_by_id(
    server: http.Server, submodel_descriptors: Sequence[aas_types.SubmodelDescriptor]
) -> aas_types.OperationHandle:
    """
    Start the bulk operation, and stop tracking its resources.

    See :py:func:`aas_testing_client3_2.submodel_registry.bulk_put_submodel_descriptors_by_id`.

    The bulk operation changes the resources asynchronously, so their
    reads are not checked any more.
    """
    for item in submodel_descriptors:
        _tracking.untrack(server, _key(server, item.id))
    return _base.bulk_put_submodel_descriptors_by_id(server, submodel_descriptors)


def bulk_delete_submodel_descriptors_by_id(
    server: http.Server, submodel_identifiers: Sequence[str]
) -> aas_types.OperationHandle:
    """
    Start the bulk operation, and stop tracking its resources.

    See :py:func:`aas_testing_client3_2.submodel_registry.bulk_delete_submodel_descriptors_by_id`.

    The bulk operation changes the resources asynchronously, so their
    reads are not checked any more.
    """
    for item in submodel_identifiers:
        _tracking.untrack(server, _key(server, item))
    return _base.bulk_delete_submodel_descriptors_by_id(server, submodel_identifiers)
