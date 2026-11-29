# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Concept Description Repository API.

This module mirrors :py:mod:`aas_client3_2.concept_description_repository` with
the same function names and signatures. The preconditions check the arguments, so
that a failure is due to the server, not the test. The postconditions check
the responses of the server against the specification.

An unexpected status code raises the errors of :py:mod:`aas_client3_2.errors`, as
in the client, since the client already accepts exactly the status codes of
the specification.
"""

import datetime
from typing import Optional

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types
import icontract

from aas_client3_2 import concept_description_repository
from aas_client3_2 import http
from aas_client3_2 import query_results

from aas_testing_client3_2 import _checks


def _is_case_of(
    concept_description: aas_types.ConceptDescription, reference: aas_types.Reference
) -> bool:
    """
    Check that :paramref:`reference` is among the ``isCaseOf`` of the concept
    description.
    """
    return any(
        _checks.same(reference, is_case_of)
        for is_case_of in concept_description.over_is_case_of_or_empty()
    )


def _has_data_specification(
    concept_description: aas_types.ConceptDescription, reference: aas_types.Reference
) -> bool:
    """
    Check that the concept description embeds the data specification
    :paramref:`reference`.
    """
    return any(
        _checks.same(reference, embedded.data_specification)
        for embedded in concept_description.over_embedded_data_specifications_or_empty()
    )


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
@icontract.ensure(
    lambda id_short, result:
    id_short is None
    or all(
        concept_description.id_short == id_short
        for concept_description in result.value.over_result_or_empty()
    )
)
@icontract.ensure(
    lambda is_case_of, result:
    is_case_of is None
    or all(
        _is_case_of(concept_description, is_case_of)
        for concept_description in result.value.over_result_or_empty()
    )
)
@icontract.ensure(
    lambda data_specification_ref, result:
    data_specification_ref is None
    or all(
        _has_data_specification(concept_description, data_specification_ref)
        for concept_description in result.value.over_result_or_empty()
    )
)
# fmt: on
def _get_all_concept_descriptions(
    server: http.Server,
    *,
    id_short: Optional[str],
    is_case_of: Optional[aas_types.Reference],
    data_specification_ref: Optional[aas_types.Reference],
    created_from: Optional[datetime.datetime],
    updated_from: Optional[datetime.datetime],
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[aas_types.GetConceptDescriptionsResult]:
    return _checks.exchange(
        server,
        concept_description_repository._build_get_all_concept_descriptions(
            server.base_url,
            id_short=id_short,
            is_case_of=is_case_of,
            data_specification_ref=data_specification_ref,
            created_from=created_from,
            updated_from=updated_from,
            limit=limit,
            cursor=cursor,
        ),
        concept_description_repository._parse_get_all_concept_descriptions,
    )


# fmt: off
@icontract.require(lambda is_case_of: _checks.verifies(is_case_of))
@icontract.require(
    lambda data_specification_ref: _checks.verifies(data_specification_ref)
)
@icontract.require(lambda limit: limit is None or limit >= 1)
# fmt: on
@icontract.snapshot(lambda is_case_of: _checks.frozen(is_case_of))
@icontract.snapshot(lambda data_specification_ref: _checks.frozen(data_specification_ref))
@icontract.ensure(
    lambda OLD, is_case_of: _checks.unchanged(OLD.is_case_of, is_case_of),
    "The client does not change the argument is_case_of",
)
@icontract.ensure(
    lambda OLD, data_specification_ref: _checks.unchanged(OLD.data_specification_ref, data_specification_ref),
    "The client does not change the argument data_specification_ref",
)
@_checks.checked_errors
def get_all_concept_descriptions(
    server: http.Server,
    *,
    id_short: Optional[str] = None,
    is_case_of: Optional[aas_types.Reference] = None,
    data_specification_ref: Optional[aas_types.Reference] = None,
    created_from: Optional[datetime.datetime] = None,
    updated_from: Optional[datetime.datetime] = None,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> aas_types.GetConceptDescriptionsResult:
    """
    List a page of the concept descriptions in the repository.

    :param server: where to send the request
    :param id_short: if set, only the concept descriptions with this ID-short
    :param is_case_of:
        if set, only the concept descriptions with this reference among their
        ``isCaseOf``
    :param data_specification_ref:
        if set, only the concept descriptions with an embedded data specification
        of this reference
    :param created_from:
        if set, only the concept descriptions created at or after this time
    :param updated_from:
        if set, only the concept descriptions updated at or after this time
    :param limit: maximum number of the concept descriptions in the page
    :param cursor: where to continue the listing from
    :returns: a page of the concept descriptions
    :implements GetAllConceptDescriptions: ``GET /concept-descriptions``
    """
    return _get_all_concept_descriptions(
        server,
        id_short=id_short,
        is_case_of=is_case_of,
        data_specification_ref=data_specification_ref,
        created_from=created_from,
        updated_from=updated_from,
        limit=limit,
        cursor=cursor,
    ).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_location(result.response))
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda concept_description, result:
    _checks.same(concept_description, result.value)
)
# fmt: on
def _post_concept_description(
    server: http.Server, concept_description: aas_types.ConceptDescription
) -> _checks.Exchange[aas_types.ConceptDescription]:
    return _checks.exchange(
        server,
        concept_description_repository._build_post_concept_description(
            server.base_url, concept_description
        ),
        concept_description_repository._parse_post_concept_description,
    )


@icontract.require(lambda concept_description: _checks.verifies(concept_description))
@icontract.snapshot(lambda concept_description: _checks.frozen(concept_description))
@icontract.ensure(
    lambda OLD, concept_description: _checks.unchanged(
        OLD.concept_description, concept_description
    ),
    "The client does not change the argument concept_description",
)
@_checks.checked_errors
def post_concept_description(
    server: http.Server, concept_description: aas_types.ConceptDescription
) -> aas_types.ConceptDescription:
    """
    Create a new concept description in the repository.

    :param server: where to send the request
    :param concept_description: the concept description to be created
    :returns: the created concept description, as stored by the server
    :implements PostConceptDescription: ``POST /concept-descriptions``
    """
    return _post_concept_description(server, concept_description).value


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(lambda cd_identifier, result: result.value.id == cd_identifier)
def _get_concept_description_by_id(
    server: http.Server, cd_identifier: str
) -> _checks.Exchange[aas_types.ConceptDescription]:
    return _checks.exchange(
        server,
        concept_description_repository._build_get_concept_description_by_id(
            server.base_url, cd_identifier
        ),
        concept_description_repository._parse_get_concept_description_by_id,
    )


@icontract.require(lambda cd_identifier: len(cd_identifier) > 0)
@_checks.checked_errors
def get_concept_description_by_id(
    server: http.Server, cd_identifier: str
) -> aas_types.ConceptDescription:
    """
    Get the concept description with the given identifier.

    :param server: where to send the request
    :param cd_identifier: identifier of the concept description
    :returns: the concept description
    :implements GetConceptDescriptionById: ``GET /concept-descriptions/{cdIdentifier}``
    """
    return _get_concept_description_by_id(server, cd_identifier).value


# fmt: off
@icontract.ensure(
    lambda result:
    result.response.status_code != 201 or _checks.has_location(result.response)
)
@icontract.ensure(
    lambda concept_description, result:
    result.response.status_code != 201
    or _checks.body_is_same(
        result.response,
        aas_jsonization.concept_description_from_jsonable,
        concept_description,
    )
)
# fmt: on
def _put_concept_description_by_id(
    server: http.Server,
    cd_identifier: str,
    concept_description: aas_types.ConceptDescription,
) -> _checks.Exchange[None]:
    return _checks.exchange(
        server,
        concept_description_repository._build_put_concept_description_by_id(
            server.base_url, cd_identifier, concept_description
        ),
        concept_description_repository._parse_put_concept_description_by_id,
    )


@icontract.require(lambda cd_identifier: len(cd_identifier) > 0)
@icontract.require(lambda concept_description: _checks.verifies(concept_description))
@icontract.require(
    lambda cd_identifier, concept_description: concept_description.id == cd_identifier
)
@icontract.snapshot(lambda concept_description: _checks.frozen(concept_description))
@icontract.ensure(
    lambda OLD, concept_description: _checks.unchanged(
        OLD.concept_description, concept_description
    ),
    "The client does not change the argument concept_description",
)
@_checks.checked_errors
def put_concept_description_by_id(
    server: http.Server,
    cd_identifier: str,
    concept_description: aas_types.ConceptDescription,
) -> None:
    """
    Create or replace the concept description with the given identifier.

    :param server: where to send the request
    :param cd_identifier: identifier of the concept description
    :param concept_description: the concept description to be stored
    :implements PutConceptDescriptionById: ``PUT /concept-descriptions/{cdIdentifier}``
    """
    _put_concept_description_by_id(server, cd_identifier, concept_description)


@icontract.require(lambda cd_identifier: len(cd_identifier) > 0)
@_checks.checked_errors
def delete_concept_description_by_id(server: http.Server, cd_identifier: str) -> None:
    """
    Delete the concept description with the given identifier.

    :param server: where to send the request
    :param cd_identifier: identifier of the concept description
    :implements DeleteConceptDescriptionById: ``DELETE /concept-descriptions/{cdIdentifier}``
    """
    _checks.exchange(
        server,
        concept_description_repository._build_delete_concept_description_by_id(
            server.base_url, cd_identifier
        ),
        concept_description_repository._parse_delete_concept_description_by_id,
    )


# fmt: off
@icontract.ensure(
    lambda result: _checks.has_text_content_type(result.response),
    "The JWS is given as plain text with the content type text/plain"
)
@icontract.ensure(lambda result: _checks.jws_has_header_parameters(result.value))
@icontract.ensure(
    lambda cd_identifier, result:
    _checks.jws_payload_is(
        result.value,
        aas_jsonization.concept_description_from_jsonable,
        cd_identifier,
    )
)
# fmt: on
def _get_concept_description_by_id_signed(
    server: http.Server, cd_identifier: str
) -> _checks.Exchange[str]:
    return _checks.exchange(
        server,
        concept_description_repository._build_get_concept_description_by_id_signed(
            server.base_url, cd_identifier
        ),
        concept_description_repository._parse_get_concept_description_by_id_signed,
    )


@icontract.require(lambda cd_identifier: len(cd_identifier) > 0)
@_checks.checked_errors
def get_concept_description_by_id_signed(
    server: http.Server, cd_identifier: str
) -> str:
    """
    Get the concept description with the given identifier, signed by the server.

    :param server: where to send the request
    :param cd_identifier: identifier of the concept description
    :returns: the JWS in the compact serialization
    :implements GetConceptDescriptionByIdSigned: ``GET /concept-descriptions/{cdIdentifier}/$signed``
    """
    return _get_concept_description_by_id_signed(server, cd_identifier).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
@icontract.ensure(
    lambda created_from, updated_from, result:
    all(
        _checks.changed_from(
            change.created_at, change.updated_at, created_from, updated_from
        )
        for change in result.value.over_result_or_empty()
    ),
    "The changes match createdFrom or updatedFrom"
)
# fmt: on
def _get_all_concept_descriptions_recent_changes(
    server: http.Server,
    *,
    created_from: Optional[datetime.datetime],
    updated_from: Optional[datetime.datetime],
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[aas_types.GetAllConceptDescriptionsRecentChangesResult]:
    return _checks.exchange(
        server,
        concept_description_repository._build_get_all_concept_descriptions_recent_changes(
            server.base_url,
            created_from=created_from,
            updated_from=updated_from,
            limit=limit,
            cursor=cursor,
        ),
        concept_description_repository._parse_get_all_concept_descriptions_recent_changes,
    )


@icontract.require(lambda limit: limit is None or limit >= 1)
@_checks.checked_errors
def get_all_concept_descriptions_recent_changes(
    server: http.Server,
    *,
    created_from: Optional[datetime.datetime] = None,
    updated_from: Optional[datetime.datetime] = None,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> aas_types.GetAllConceptDescriptionsRecentChangesResult:
    """
    List a page of the changes of the concept descriptions in the repository.

    :param server: where to send the request
    :param created_from: if set, the concept descriptions created at or after this time
    :param updated_from: if set, the concept descriptions updated at or after this time
    :param limit: maximum number of the changes in the page
    :param cursor: where to continue the listing from
    :returns: a page of the changes
    :implements GetAllConceptDescriptionsRecentChanges: ``GET /concept-descriptions/$recent-changes``
    """
    return _get_all_concept_descriptions_recent_changes(
        server,
        created_from=created_from,
        updated_from=updated_from,
        limit=limit,
        cursor=cursor,
    ).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
# fmt: on
def _query_concept_descriptions(
    server: http.Server,
    query: aas_types.Query,
    *,
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[aas_types.GetConceptDescriptionsResult]:
    return _checks.exchange(
        server,
        concept_description_repository._build_query_concept_descriptions(
            server.base_url, query, limit=limit, cursor=cursor
        ),
        concept_description_repository._parse_query_concept_descriptions,
    )


# fmt: off
@icontract.require(lambda query: _checks.verifies(query))
@icontract.require(
    lambda query: query.select is None,
    "The query gives the full objects; query_concept_description_ids gives the identifiers"
)
@icontract.require(lambda limit: limit is None or limit >= 1)
# fmt: on
@icontract.snapshot(lambda query: _checks.frozen(query))
@icontract.ensure(
    lambda OLD, query: _checks.unchanged(OLD.query, query),
    "The client does not change the argument query",
)
@_checks.checked_errors
def query_concept_descriptions(
    server: http.Server,
    query: aas_types.Query,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> aas_types.GetConceptDescriptionsResult:
    """
    List a page of the concept descriptions which match :paramref:`query`.

    The concept descriptions are not checked against the condition of the query,
    since that would take an evaluator of the AAS Query Language.

    :param server: where to send the request
    :param query: query in the AAS Query Language
    :param limit: maximum number of the concept descriptions in the page
    :param cursor: where to continue the listing from
    :returns: a page of the matching concept descriptions
    :implements QueryConceptDescriptions: ``POST /query/concept-descriptions``
    """
    return _query_concept_descriptions(server, query, limit=limit, cursor=cursor).value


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
def _query_concept_description_ids(
    server: http.Server,
    query: aas_types.Query,
    *,
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[query_results.IdsResult]:
    return _checks.exchange(
        server,
        concept_description_repository._build_query_concept_description_ids(
            server.base_url, query, limit=limit, cursor=cursor
        ),
        concept_description_repository._parse_query_concept_description_ids,
    )


# fmt: off
@icontract.require(lambda query: _checks.verifies(query))
@icontract.require(
    lambda query: query.select is aas_types.QuerySelect.ID,
    "The query gives the identifiers; query_concept_descriptions gives the full objects"
)
@icontract.require(lambda limit: limit is None or limit >= 1)
# fmt: on
@icontract.snapshot(lambda query: _checks.frozen(query))
@icontract.ensure(
    lambda OLD, query: _checks.unchanged(OLD.query, query),
    "The client does not change the argument query",
)
@_checks.checked_errors
def query_concept_description_ids(
    server: http.Server,
    query: aas_types.Query,
    *,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> query_results.IdsResult:
    """
    List a page of the identifiers of the concept descriptions which match
    :paramref:`query`.

    :param server: where to send the request
    :param query: query in the AAS Query Language
    :param limit: maximum number of the identifiers in the page
    :param cursor: where to continue the listing from
    :returns: a page of the identifiers of the matching concept descriptions
    :implements QueryConceptDescriptions: ``POST /query/concept-descriptions``
    """
    return _query_concept_description_ids(
        server, query, limit=limit, cursor=cursor
    ).value
