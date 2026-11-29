# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Concept Description Repository API one call after another.

This module mirrors :py:mod:`aas_testing_client3_2.concept_description_repository`,
and checks the effect of the operations which change the server (see
:py:mod:`aas_testing_client3_2.sequential`). The operations which only read are
the same as there.
"""

from typing import Callable

import aas_core3_2.types as aas_types
import icontract

from aas_client3_2 import concept_description_repository as _client
from aas_client3_2 import http

from aas_testing_client3_2 import _snapshots
from aas_testing_client3_2 import concept_description_repository as _base


def _stored_concept_description(
    server: http.Server, cd_identifier: str
) -> Callable[[], aas_types.ConceptDescription]:
    """Give the function which reads the concept description as stored."""
    return lambda: _client.get_concept_description_by_id(server, cd_identifier)


# region Operations which only read

get_all_concept_descriptions = _base.get_all_concept_descriptions
get_all_concept_descriptions_recent_changes = (
    _base.get_all_concept_descriptions_recent_changes
)
get_concept_description_by_id = _base.get_concept_description_by_id
get_concept_description_by_id_signed = _base.get_concept_description_by_id_signed
query_concept_descriptions = _base.query_concept_descriptions
query_concept_description_ids = _base.query_concept_description_ids

# endregion


@_snapshots.unchanged_if_rejected(
    lambda server, concept_description: _stored_concept_description(
        server, concept_description.id
    )
)
@icontract.snapshot(
    lambda server, concept_description: _snapshots.Later(
        _stored_concept_description(server, concept_description.id)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD, concept_description: _snapshots.same(
        concept_description, OLD.after.value
    ),
    "The server stores the concept description as sent",
)
def post_concept_description(
    server: http.Server, concept_description: aas_types.ConceptDescription
) -> aas_types.ConceptDescription:
    """
    Create a new concept description, and check that the server stores it.

    See :py:func:`aas_testing_client3_2.concept_description_repository.post_concept_description`.
    """
    return _base.post_concept_description(server, concept_description)


@icontract.snapshot(
    lambda server, cd_identifier: _snapshots.read(
        _stored_concept_description(server, cd_identifier)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server, cd_identifier: _snapshots.Later(
        _stored_concept_description(server, cd_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD, result: (result.status_code == 201) == (not OLD.before.exists),
    "The server responds with 201 if it created the concept description, "
    "and with 204 if it replaced it",
)
@icontract.ensure(
    lambda OLD, concept_description: _snapshots.same(
        concept_description, OLD.after.value
    ),
    "The server stores the concept description as sent",
)
def _put_concept_description_by_id(
    server: http.Server,
    cd_identifier: str,
    concept_description: aas_types.ConceptDescription,
) -> _snapshots.Outcome[None]:
    return _snapshots.call(
        server,
        lambda recorded: _base.put_concept_description_by_id(
            recorded, cd_identifier, concept_description
        ),
    )


@_snapshots.unchanged_if_rejected(
    lambda server, cd_identifier: _stored_concept_description(server, cd_identifier)
)
def put_concept_description_by_id(
    server: http.Server,
    cd_identifier: str,
    concept_description: aas_types.ConceptDescription,
) -> None:
    """
    Create or replace the concept description, and check that the server stores it.

    See :py:func:`aas_testing_client3_2.concept_description_repository.put_concept_description_by_id`.
    """
    _put_concept_description_by_id(server, cd_identifier, concept_description)


@_snapshots.unchanged_if_rejected(
    lambda server, cd_identifier: _stored_concept_description(server, cd_identifier)
)
@icontract.snapshot(
    lambda server, cd_identifier: _snapshots.Later(
        _stored_concept_description(server, cd_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD: not OLD.after.state.exists,
    "The deleted concept description is gone",
)
def delete_concept_description_by_id(server: http.Server, cd_identifier: str) -> None:
    """
    Delete the concept description, and check that it is gone.

    See :py:func:`aas_testing_client3_2.concept_description_repository.delete_concept_description_by_id`.
    """
    _base.delete_concept_description_by_id(server, cd_identifier)
