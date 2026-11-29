# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the operations of the Concept Description Repository API."""

from typing import Final
import collections.abc
import datetime
import unittest

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

import tests.common as tests_common
from aas_client3_2 import concept_description_repository
from aas_client3_2 import errors
from aas_client3_2 import http

#: Identifier of the example concept description, with characters which need
#: encoding
_CD_ID: Final[str] = "https://example.com/ids/cd/1?x=ü"

_BASE_URL: Final[str] = tests_common.BASE_URL


def _example_concept_description() -> aas_types.ConceptDescription:
    return aas_types.ConceptDescription(
        id=_CD_ID,
        id_short="someConceptDescription",
        is_case_of=[_example_is_case_of()],
    )


def _example_is_case_of() -> aas_types.Reference:
    return aas_types.Reference(
        type=aas_types.ReferenceTypes.EXTERNAL_REFERENCE,
        keys=[
            aas_types.Key(
                type=aas_types.KeyTypes.GLOBAL_REFERENCE,
                value="0173-1#02-AAO677#002",
            )
        ],
    )


def _example_data_specification_ref() -> aas_types.Reference:
    return aas_types.Reference(
        type=aas_types.ReferenceTypes.EXTERNAL_REFERENCE,
        keys=[
            aas_types.Key(
                type=aas_types.KeyTypes.GLOBAL_REFERENCE,
                value="https://admin-shell.io/DataSpecificationTemplates/DataSpecificationIec61360/3",
            )
        ],
    )


class _Case(tests_common.OperationCase):
    golden_dir_name = "concept_description_repository"


_respond = tests_common.respond

_no_content = tests_common.no_content


class TestConceptDescriptions(_Case):
    def test_get_all_concept_descriptions(self) -> None:
        page = aas_types.GetConceptDescriptionsResult(
            paging_metadata=aas_types.PagingMetadata(cursor="next"),
            result=[_example_concept_description()],
        )

        got = self.call(
            lambda server: concept_description_repository.get_all_concept_descriptions(
                server,
                id_short="someConceptDescription",
                is_case_of=_example_is_case_of(),
                data_specification_ref=_example_data_specification_ref(),
                created_from=datetime.datetime(
                    2026, 1, 2, 3, 4, 5, tzinfo=datetime.timezone.utc
                ),
                updated_from=datetime.datetime(
                    2026, 6, 7, 8, 9, 10, tzinfo=datetime.timezone.utc
                ),
                limit=10,
                cursor="some cursor/with+special&chars",
            ),
            _respond(page),
            "get_all_concept_descriptions",
        )
        self.assert_same_instance(page, got)

    def test_get_all_concept_descriptions_without_query(self) -> None:
        page = aas_types.GetConceptDescriptionsResult(
            paging_metadata=aas_types.PagingMetadata()
        )
        got = self.call(
            concept_description_repository.get_all_concept_descriptions,
            _respond(page),
            "get_all_concept_descriptions_without_query",
        )
        self.assert_same_instance(page, got)

    def test_naive_date_time_is_rejected(self) -> None:
        transport = tests_common.FakeTransport([])
        with self.assertRaises(ValueError):
            concept_description_repository.get_all_concept_descriptions(
                http.Server(transport=transport, base_url=_BASE_URL),
                updated_from=datetime.datetime(2026, 1, 2),  # noqa: DTZ001
            )
        self.assertEqual([], transport.requests)

    def test_post_concept_description(self) -> None:
        got = self.call(
            lambda server: concept_description_repository.post_concept_description(
                server, _example_concept_description()
            ),
            _respond(_example_concept_description(), status_code=201),
            "post_concept_description",
        )
        self.assert_same_instance(_example_concept_description(), got)

    def test_get_concept_description_by_id(self) -> None:
        got = self.call(
            lambda server: concept_description_repository.get_concept_description_by_id(
                server, _CD_ID
            ),
            _respond(_example_concept_description()),
            "get_concept_description_by_id",
        )
        self.assert_same_instance(_example_concept_description(), got)

    def test_put_concept_description_by_id(self) -> None:
        for response in [
            _no_content(),
            _respond(_example_concept_description(), status_code=201),
        ]:
            self.call(
                lambda server: (
                    concept_description_repository.put_concept_description_by_id(
                        server, _CD_ID, _example_concept_description()
                    )
                ),
                response,
                "put_concept_description_by_id",
            )

    def test_delete_concept_description_by_id(self) -> None:
        self.call(
            lambda server: (
                concept_description_repository.delete_concept_description_by_id(
                    server, _CD_ID
                )
            ),
            _no_content(),
            "delete_concept_description_by_id",
        )


class TestSigned(_Case):
    def test_get_concept_description_by_id_signed(self) -> None:
        jws = tests_common.fake_jws(
            aas_jsonization.to_jsonable(_example_concept_description())
        )
        got = self.call(
            lambda server: (
                concept_description_repository.get_concept_description_by_id_signed(
                    server, _CD_ID
                )
            ),
            http.Response(
                status_code=200,
                headers={"Content-Type": "text/plain"},
                body=jws.encode("ascii"),
            ),
            "get_concept_description_by_id_signed",
        )
        self.assertEqual(jws, got)


class TestRecentChanges(_Case):
    def test_get_all_concept_descriptions_recent_changes(self) -> None:
        page = aas_types.GetAllConceptDescriptionsRecentChangesResult(
            paging_metadata=aas_types.PagingMetadata(),
            result=[
                aas_types.ConceptDescriptionRecentChange(
                    created_at="2026-01-01T00:00:00Z",
                    updated_at="2026-01-01T00:00:00Z",
                    id=_CD_ID,
                )
            ],
        )
        got = self.call(
            lambda server: (
                concept_description_repository.get_all_concept_descriptions_recent_changes(
                    server,
                    created_from=datetime.datetime(
                        2026, 1, 1, tzinfo=datetime.timezone.utc
                    ),
                    updated_from=datetime.datetime(
                        2026, 2, 1, tzinfo=datetime.timezone.utc
                    ),
                    limit=5,
                    cursor="abc",
                )
            ),
            _respond(page),
            "get_all_concept_descriptions_recent_changes",
        )
        self.assert_same_instance(page, got)


class TestQuery(_Case):
    def test_query_concept_descriptions(self) -> None:
        page = aas_types.GetConceptDescriptionsResult(
            paging_metadata=aas_types.PagingMetadata(cursor="next"),
            result=[_example_concept_description()],
        )
        jsonable = aas_jsonization.to_jsonable(page)
        assert isinstance(jsonable, collections.abc.MutableMapping)
        jsonable["paging_metadata"]["resultType"] = "ConceptDescription"

        got = self.call(
            lambda server: concept_description_repository.query_concept_descriptions(
                server, tests_common.example_query(), limit=5, cursor="abc"
            ),
            tests_common.raw_json_response(jsonable),
            "query_concept_descriptions",
        )
        self.assert_same_instance(page, got)

    def test_query_concept_description_ids(self) -> None:
        got = self.call(
            lambda server: concept_description_repository.query_concept_description_ids(
                server,
                tests_common.example_query(aas_types.QuerySelect.ID),
                limit=5,
                cursor="abc",
            ),
            tests_common.raw_json_response(
                {
                    "paging_metadata": {"cursor": "next", "resultType": "Identifier"},
                    "result": [_CD_ID],
                }
            ),
            "query_concept_description_ids",
        )
        self.assertEqual("next", got.paging_metadata.cursor)
        self.assertEqual([_CD_ID], list(got.over_result_or_empty()))

    def test_paging_metadata_is_required(self) -> None:
        # NOTE (mristin):
        # Unlike QueryResultAssetAdministrationShell, QueryResultConceptDescription
        # requires the paging metadata in the OpenAPI.
        transport = tests_common.FakeTransport(
            [
                tests_common.raw_json_response(
                    {
                        "result": [
                            aas_jsonization.to_jsonable(_example_concept_description())
                        ]
                    }
                ),
                tests_common.raw_json_response({"result": [_CD_ID]}),
            ]
        )
        server = http.Server(transport=transport, base_url=_BASE_URL)

        with self.assertRaises(errors.UnexpectedResponse):
            concept_description_repository.query_concept_descriptions(
                server, tests_common.example_query()
            )

        with self.assertRaises(errors.UnexpectedResponse):
            concept_description_repository.query_concept_description_ids(
                server, tests_common.example_query(aas_types.QuerySelect.ID)
            )

    def test_wrong_result_type(self) -> None:
        server = http.Server(
            transport=tests_common.FakeTransport(
                [
                    tests_common.raw_json_response(
                        {
                            "paging_metadata": {"resultType": "Submodel"},
                            "result": [],
                        }
                    )
                ]
            ),
            base_url=_BASE_URL,
        )
        with self.assertRaises(errors.UnexpectedResponse):
            concept_description_repository.query_concept_descriptions(
                server, tests_common.example_query()
            )

    def test_refuses_the_other_select(self) -> None:
        server = http.Server(
            transport=tests_common.FakeTransport([]), base_url=_BASE_URL
        )
        with self.assertRaises(ValueError):
            concept_description_repository.query_concept_descriptions(
                server, tests_common.example_query(aas_types.QuerySelect.ID)
            )
        with self.assertRaises(ValueError):
            concept_description_repository.query_concept_description_ids(
                server, tests_common.example_query()
            )


class TestErrors(unittest.TestCase):
    def _server(self, response: http.Response) -> http.Server:
        return http.Server(
            transport=tests_common.FakeTransport([response]), base_url=_BASE_URL
        )

    def test_not_found(self) -> None:
        result = aas_types.Result(
            messages=[
                aas_types.Message(
                    message_type=aas_types.MessageTypeEnum.ERROR, text="Not found"
                )
            ]
        )
        with self.assertRaises(errors.NotFound):
            concept_description_repository.get_concept_description_by_id(
                self._server(_respond(result, status_code=404)), _CD_ID
            )

    def test_unexpected_success_status_code(self) -> None:
        # NOTE (mristin):
        # The specification mandates 201 for creating a concept description.
        with self.assertRaises(errors.HttpError) as context:
            concept_description_repository.post_concept_description(
                self._server(_respond(_example_concept_description(), status_code=200)),
                _example_concept_description(),
            )
        self.assertEqual(200, context.exception.response.status_code)

    def test_invalid_instance(self) -> None:
        with self.assertRaises(errors.UnexpectedResponse) as context:
            concept_description_repository.get_concept_description_by_id(
                self._server(
                    tests_common.json_response(200, b'{"modelType": "Submodel"}')
                ),
                _CD_ID,
            )
        self.assertIsInstance(
            context.exception.error, aas_jsonization.DeserializationException
        )


if __name__ == "__main__":
    unittest.main()
