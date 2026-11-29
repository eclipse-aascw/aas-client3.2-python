# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Concept Description Repository API, from several threads at
once.

This module mirrors :py:mod:`aas_testing_client3_2.concept_description_repository`, with
the same contracts of each single call, which hold also when the calls overlap. If the
transport of the server carries a history (see
:py:mod:`aas_testing_client3_2.concurrent.history`), the writes of whole concept
descriptions are recorded in it, and every read of a concept description by its
identifier is checked against them.
"""

import aas_core3_2.types as aas_types

from aas_client3_2 import http

from aas_testing_client3_2 import _tracking
from aas_testing_client3_2 import concept_description_repository as _base


def _key(server: http.Server, identifier: str) -> object:
    """Identify the concept description in the history of the server."""
    return ("concept description", server.base_url, identifier)


# region Operations which are the same as in the testing client

get_all_concept_descriptions = _base.get_all_concept_descriptions
get_concept_description_by_id_signed = _base.get_concept_description_by_id_signed
get_all_concept_descriptions_recent_changes = (
    _base.get_all_concept_descriptions_recent_changes
)
query_concept_descriptions = _base.query_concept_descriptions
query_concept_description_ids = _base.query_concept_description_ids

# endregion


def post_concept_description(
    server: http.Server, concept_description: aas_types.ConceptDescription
) -> aas_types.ConceptDescription:
    """
    Write the whole concept description, and record the write in the history.

    See :py:func:`aas_testing_client3_2.concept_description_repository.post_concept_description`.
    """
    with _tracking.writing(
        server, _key(server, concept_description.id), concept_description
    ):
        return _base.post_concept_description(server, concept_description)


def get_concept_description_by_id(
    server: http.Server, cd_identifier: str
) -> aas_types.ConceptDescription:
    """
    Read the concept description, and check the read against the history.

    See :py:func:`aas_testing_client3_2.concept_description_repository.get_concept_description_by_id`.
    """
    return _tracking.reading(
        server,
        _key(server, cd_identifier),
        lambda: _base.get_concept_description_by_id(server, cd_identifier),
        _tracking.representation(None),
    )


def put_concept_description_by_id(
    server: http.Server,
    cd_identifier: str,
    concept_description: aas_types.ConceptDescription,
) -> None:
    """
    Write the whole concept description, and record the write in the history.

    See :py:func:`aas_testing_client3_2.concept_description_repository.put_concept_description_by_id`.
    """
    with _tracking.writing(server, _key(server, cd_identifier), concept_description):
        _base.put_concept_description_by_id(server, cd_identifier, concept_description)


def delete_concept_description_by_id(server: http.Server, cd_identifier: str) -> None:
    """
    Write the whole concept description, and record the write in the history.

    See :py:func:`aas_testing_client3_2.concept_description_repository.delete_concept_description_by_id`.
    """
    with _tracking.writing(server, _key(server, cd_identifier), None):
        _base.delete_concept_description_by_id(server, cd_identifier)
