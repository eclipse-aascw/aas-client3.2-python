# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the contracts of the testing client for the Concept Description Repository API.
"""

import unittest
from typing import Final, Optional, Sequence

import aas_core3_2.types as aas_types
import icontract

import tests.common as tests_common
from aas_client3_2 import _json
from aas_client3_2 import http
from aas_testing_client3_2 import concept_description_repository

_CD_ID: Final[str] = "urn:example:cd:1"

_BASE_URL: Final[str] = tests_common.BASE_URL


def _reference(value: str) -> aas_types.Reference:
    return aas_types.Reference(
        type=aas_types.ReferenceTypes.EXTERNAL_REFERENCE,
        keys=[aas_types.Key(type=aas_types.KeyTypes.GLOBAL_REFERENCE, value=value)],
    )


_IS_CASE_OF: Final[aas_types.Reference] = _reference("urn:example:case:1")

_DATA_SPECIFICATION: Final[aas_types.Reference] = _reference(
    "https://admin-shell.io/DataSpecificationTemplates/DataSpecificationIec61360/3"
)


def _example_concept_description(
    an_id: str = _CD_ID,
    id_short: Optional[str] = "someConceptDescription",
    is_case_of: Optional[Sequence[aas_types.Reference]] = None,
    data_specification: Optional[aas_types.Reference] = None,
) -> aas_types.ConceptDescription:
    return aas_types.ConceptDescription(
        id=an_id,
        id_short=id_short,
        is_case_of=list(is_case_of) if is_case_of is not None else None,
        embedded_data_specifications=(
            [
                aas_types.EmbeddedDataSpecification(
                    data_specification=data_specification,
                    data_specification_content=aas_types.DataSpecificationIEC61360(
                        preferred_name=[
                            aas_types.LangStringPreferredNameTypeIEC61360(
                                language="en", text="Something"
                            )
                        ],
                        definition=[
                            aas_types.LangStringDefinitionTypeIEC61360(
                                language="en", text="Something to test with"
                            )
                        ],
                    ),
                )
            ]
            if data_specification is not None
            else None
        ),
    )


def _page(
    *concept_descriptions: aas_types.ConceptDescription,
) -> http.Response:
    return http.Response(
        status_code=200,
        headers={"Content-Type": "application/json"},
        body=_json.serialize(
            aas_types.GetConceptDescriptionsResult(
                paging_metadata=aas_types.PagingMetadata(),
                result=list(concept_descriptions),
            )
        ),
    )


def _server(*responses: http.Response) -> http.Server:
    return http.Server(
        transport=tests_common.FakeTransport(responses), base_url=_BASE_URL
    )


class TestGetAllConceptDescriptions(unittest.TestCase):
    def test_conformant(self) -> None:
        page = concept_description_repository.get_all_concept_descriptions(
            _server(
                _page(
                    _example_concept_description(
                        is_case_of=[_reference("urn:other"), _IS_CASE_OF],
                        data_specification=_DATA_SPECIFICATION,
                    )
                )
            ),
            id_short="someConceptDescription",
            is_case_of=_IS_CASE_OF,
            data_specification_ref=_DATA_SPECIFICATION,
        )
        self.assertEqual(1, len(list(page.over_result_or_empty())))

    def test_other_id_short(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            concept_description_repository.get_all_concept_descriptions(
                _server(_page(_example_concept_description(id_short="another"))),
                id_short="someConceptDescription",
            )

    def test_other_is_case_of(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            concept_description_repository.get_all_concept_descriptions(
                _server(
                    _page(
                        _example_concept_description(
                            is_case_of=[_reference("urn:other")]
                        )
                    )
                ),
                is_case_of=_IS_CASE_OF,
            )

    def test_without_the_data_specification(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            concept_description_repository.get_all_concept_descriptions(
                _server(_page(_example_concept_description())),
                data_specification_ref=_DATA_SPECIFICATION,
            )

    def test_page_exceeds_the_limit(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            concept_description_repository.get_all_concept_descriptions(
                _server(
                    _page(
                        _example_concept_description("urn:example:cd:1"),
                        _example_concept_description("urn:example:cd:2"),
                    )
                ),
                limit=1,
            )


class TestGetConceptDescriptionById(unittest.TestCase):
    def test_wrong_concept_description(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            concept_description_repository.get_concept_description_by_id(
                _server(
                    tests_common.respond(
                        _example_concept_description("urn:example:cd:other")
                    )
                ),
                _CD_ID,
            )


class TestPutConceptDescriptionById(unittest.TestCase):
    def test_identifier_must_match(self) -> None:
        transport = tests_common.FakeTransport([])
        with self.assertRaises(icontract.ViolationError):
            concept_description_repository.put_concept_description_by_id(
                http.Server(transport=transport, base_url=_BASE_URL),
                "urn:example:cd:other",
                _example_concept_description(),
            )
        self.assertEqual([], transport.requests)


if __name__ == "__main__":
    unittest.main()
