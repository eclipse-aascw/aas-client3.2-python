# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the Concept Description Repository API against a live server through the testing
client.
"""

import contextlib
import datetime
import unittest
import uuid
from typing import List, Optional, Sequence, Set

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

import live_tests.common as live_tests_common
from aas_client3_2 import errors
from aas_client3_2 import pagination
from aas_testing_client3_2 import concept_description_repository


def _unique_id_short() -> str:
    # NOTE (mristin):
    # An ID-short must start with a letter, and contain only letters, digits and
    # underscores.
    return "cd_" + uuid.uuid4().hex


def _reference(value: str) -> aas_types.Reference:
    return aas_types.Reference(
        type=aas_types.ReferenceTypes.EXTERNAL_REFERENCE,
        keys=[aas_types.Key(type=aas_types.KeyTypes.GLOBAL_REFERENCE, value=value)],
    )


def _iec61360(
    data_specification: aas_types.Reference,
) -> aas_types.EmbeddedDataSpecification:
    return aas_types.EmbeddedDataSpecification(
        data_specification=data_specification,
        data_specification_content=aas_types.DataSpecificationIEC61360(
            preferred_name=[
                aas_types.LangStringPreferredNameTypeIEC61360(
                    language="en", text="Rotation speed"
                )
            ],
            definition=[
                aas_types.LangStringDefinitionTypeIEC61360(
                    language="en", text="Speed of the rotation of the shaft"
                )
            ],
        ),
    )


def _concept_description(
    cd_identifier: str,
    id_short: Optional[str] = None,
    is_case_of: Optional[Sequence[aas_types.Reference]] = None,
    data_specification: Optional[aas_types.Reference] = None,
    updated_at: Optional[str] = None,
) -> aas_types.ConceptDescription:
    return aas_types.ConceptDescription(
        id=cd_identifier,
        id_short=id_short,
        is_case_of=list(is_case_of) if is_case_of is not None else None,
        embedded_data_specifications=(
            [_iec61360(data_specification)] if data_specification is not None else None
        ),
        administration=(
            aas_types.AdministrativeInformation(
                created_at="2026-01-01T00:00:00Z", updated_at=updated_at
            )
            if updated_at is not None
            else None
        ),
    )


class _Case(unittest.TestCase):
    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.CONCEPT_DESCRIPTION_REPOSITORY_URL_VARIABLE
        )

    def _post(
        self, concept_description: aas_types.ConceptDescription
    ) -> aas_types.ConceptDescription:
        """Create :paramref:`concept_description`, and delete it after the test."""
        created = concept_description_repository.post_concept_description(
            self.server, concept_description
        )
        self.addCleanup(self._delete_if_exists, concept_description.id)
        return created

    def _delete_if_exists(self, cd_identifier: str) -> None:
        with contextlib.suppress(errors.NotFound):
            concept_description_repository.delete_concept_description_by_id(
                self.server, cd_identifier
            )


class TestConceptDescriptionRepository(_Case):
    def test_round_trip(self) -> None:
        cd_identifier = live_tests_common.unique_identifier("cd")
        concept_description = _concept_description(
            cd_identifier,
            id_short=_unique_id_short(),
            is_case_of=[_reference("0173-1#02-AAO677#002")],
            data_specification=_reference(
                "https://admin-shell.io/DataSpecificationTemplates/DataSpecificationIec61360/3"
            ),
        )

        self._post(concept_description)

        got = concept_description_repository.get_concept_description_by_id(
            self.server, cd_identifier
        )
        self.assertEqual(
            aas_jsonization.to_jsonable(concept_description),
            aas_jsonization.to_jsonable(got),
        )

    def test_put_creates_and_then_updates(self) -> None:
        cd_identifier = live_tests_common.unique_identifier("cd")
        self.addCleanup(self._delete_if_exists, cd_identifier)

        # NOTE (mristin):
        # We call the private functions of the testing client to see the status
        # codes, which distinguish between creating (201) and updating (204).
        created = concept_description_repository._put_concept_description_by_id(
            self.server, cd_identifier, _concept_description(cd_identifier)
        )
        self.assertEqual(201, created.response.status_code)

        updated_concept_description = _concept_description(
            cd_identifier, id_short=_unique_id_short()
        )
        updated = concept_description_repository._put_concept_description_by_id(
            self.server, cd_identifier, updated_concept_description
        )
        self.assertEqual(204, updated.response.status_code)

        got = concept_description_repository.get_concept_description_by_id(
            self.server, cd_identifier
        )
        self.assertEqual(updated_concept_description.id_short, got.id_short)

    def test_post_existing_conflicts(self) -> None:
        cd_identifier = live_tests_common.unique_identifier("cd")
        self._post(_concept_description(cd_identifier))

        with self.assertRaises(errors.Conflict):
            concept_description_repository.post_concept_description(
                self.server, _concept_description(cd_identifier)
            )

    def test_delete(self) -> None:
        cd_identifier = live_tests_common.unique_identifier("cd")
        concept_description_repository.post_concept_description(
            self.server, _concept_description(cd_identifier)
        )

        concept_description_repository.delete_concept_description_by_id(
            self.server, cd_identifier
        )

        with self.assertRaises(errors.NotFound):
            concept_description_repository.get_concept_description_by_id(
                self.server, cd_identifier
            )

    def test_missing_is_not_found_with_a_result(self) -> None:
        cd_identifier = live_tests_common.unique_identifier("cd")

        with self.assertRaises(errors.NotFound) as context:
            concept_description_repository.get_concept_description_by_id(
                self.server, cd_identifier
            )

        # NOTE (mristin):
        # The specification defines the body of the error responses as a Result.
        self.assertIsNotNone(
            context.exception.result,
            f"Expected a Result in the body, but got: {context.exception.response.body!r}",
        )

        with self.assertRaises(errors.NotFound):
            concept_description_repository.delete_concept_description_by_id(
                self.server, cd_identifier
            )

    def test_pagination_with_id_short(self) -> None:
        id_short = _unique_id_short()
        cd_identifiers = sorted(
            live_tests_common.unique_identifier("cd") for _ in range(3)
        )
        for cd_identifier in cd_identifiers:
            self._post(_concept_description(cd_identifier, id_short=id_short))

        got = [
            concept_description.id
            for concept_description in pagination.iterate(
                lambda cursor: concept_description_repository.get_all_concept_descriptions(
                    self.server, id_short=id_short, limit=1, cursor=cursor
                )
            )
        ]
        self.assertEqual(cd_identifiers, sorted(got))

    def test_filter_by_is_case_of(self) -> None:
        is_case_of = _reference(f"urn:example:case:{uuid.uuid4()}")
        cd_identifier = live_tests_common.unique_identifier("cd")
        self._post(
            _concept_description(
                cd_identifier,
                is_case_of=[_reference("urn:example:case:other"), is_case_of],
            )
        )
        self._post(_concept_description(live_tests_common.unique_identifier("cd")))

        page = concept_description_repository.get_all_concept_descriptions(
            self.server, is_case_of=is_case_of
        )
        self.assertEqual(
            [cd_identifier],
            [
                concept_description.id
                for concept_description in page.over_result_or_empty()
            ],
        )

    def test_filter_by_data_specification_ref(self) -> None:
        data_specification = _reference(
            f"urn:example:data-specification:{uuid.uuid4()}"
        )
        cd_identifier = live_tests_common.unique_identifier("cd")
        self._post(
            _concept_description(cd_identifier, data_specification=data_specification)
        )
        self._post(_concept_description(live_tests_common.unique_identifier("cd")))

        page = concept_description_repository.get_all_concept_descriptions(
            self.server, data_specification_ref=data_specification
        )
        self.assertEqual(
            [cd_identifier],
            [
                concept_description.id
                for concept_description in page.over_result_or_empty()
            ],
        )

    def test_filters_are_combined_with_and(self) -> None:
        id_short = _unique_id_short()
        is_case_of = _reference(f"urn:example:case:{uuid.uuid4()}")
        both = live_tests_common.unique_identifier("cd")
        self._post(
            _concept_description(both, id_short=id_short, is_case_of=[is_case_of])
        )
        self._post(
            _concept_description(
                live_tests_common.unique_identifier("cd"), id_short=id_short
            )
        )
        self._post(
            _concept_description(
                live_tests_common.unique_identifier("cd"), is_case_of=[is_case_of]
            )
        )

        page = concept_description_repository.get_all_concept_descriptions(
            self.server, id_short=id_short, is_case_of=is_case_of
        )
        self.assertEqual(
            [both],
            [
                concept_description.id
                for concept_description in page.over_result_or_empty()
            ],
        )

    @live_tests_common.since_version(
        3, 2, "The filter createdFrom of the concept descriptions"
    )
    def test_filter_by_created_from(self) -> None:
        # NOTE (mristin):
        # As for the shells, we set createdAt in the past, so that the filters with
        # the dates far in the past and in the future give the same results whether
        # the server filters by the administrative information or by the time when
        # it stored the concept description.
        id_short = _unique_id_short()
        cd_identifier = live_tests_common.unique_identifier("cd")
        self._post(
            _concept_description(
                cd_identifier, id_short=id_short, updated_at="2026-01-01T00:00:00Z"
            )
        )

        past = concept_description_repository.get_all_concept_descriptions(
            self.server,
            id_short=id_short,
            created_from=datetime.datetime(2000, 1, 1, tzinfo=datetime.timezone.utc),
        )
        self.assertEqual(
            [cd_identifier],
            [
                concept_description.id
                for concept_description in past.over_result_or_empty()
            ],
        )

        future = concept_description_repository.get_all_concept_descriptions(
            self.server,
            id_short=id_short,
            created_from=datetime.datetime(2100, 1, 1, tzinfo=datetime.timezone.utc),
        )
        self.assertEqual([], list(future.over_result_or_empty()))


@live_tests_common.since_version(3, 2, "$signed of the concept descriptions")
class TestSigned(_Case):
    def test_signed(self) -> None:
        # NOTE (mristin):
        # GetConceptDescriptionByIdSigned belongs to the signature profile
        # (SSP-003) of the Concept Description Repository. BaSyx Go v1.1.5
        # implements only the profiles SSP-001 and SSP-002, as its description
        # states, and serves no route for $signed. This is a choice of a profile,
        # not a bug, so we skip the test instead of expecting it to fail.
        raise unittest.SkipTest(
            "BaSyx Go v1.1.5 does not implement the signature profile SSP-003"
        )


@live_tests_common.since_version(3, 2, "$recent-changes of the concept descriptions")
class TestRecentChanges(_Case):
    # NOTE (mristin):
    # As for the shells: createdAt and updatedAt are the data of the users, which
    # the server does not set, so the concept descriptions without them are not
    # listed (see https://github.com/eclipse-basyx/basyx-go-components/issues/821).
    # We set them to the dates in the past.
    #
    # Unlike the other repositories, GetAllConceptDescriptionsRecentChanges has no
    # filter by the ID-short, so the listings may contain the concept descriptions
    # of other tests. We therefore only look at the concept descriptions which
    # the test created.
    def setUp(self) -> None:
        super().setUp()
        self.ours: Set[str] = set()

    def _post_with_dates(self, updated_at: str = "2026-01-01T00:00:00Z") -> str:
        cd_identifier = live_tests_common.unique_identifier("cd")
        self._post(_concept_description(cd_identifier, updated_at=updated_at))
        self.ours.add(cd_identifier)
        return cd_identifier

    def _identifiers(
        self,
        created_from: Optional[datetime.datetime] = None,
        updated_from: Optional[datetime.datetime] = None,
    ) -> List[str]:
        return sorted(
            change.id
            for change in pagination.iterate(
                lambda cursor: (
                    concept_description_repository.get_all_concept_descriptions_recent_changes(
                        self.server,
                        created_from=created_from,
                        updated_from=updated_from,
                        cursor=cursor,
                    )
                )
            )
            if change.id in self.ours
        )

    def test_filter_by_dates(self) -> None:
        unchanged = self._post_with_dates()
        updated = self._post_with_dates(updated_at="2026-06-01T00:00:00Z")

        def utc(year: int, month: int = 1) -> datetime.datetime:
            return datetime.datetime(year, month, 1, tzinfo=datetime.timezone.utc)

        self.assertEqual(
            sorted([unchanged, updated]), self._identifiers(created_from=utc(2000))
        )
        self.assertEqual([], self._identifiers(created_from=utc(2100)))
        self.assertEqual([updated], self._identifiers(updated_from=utc(2026, 3)))
        self.assertEqual(
            [updated],
            self._identifiers(created_from=utc(2100), updated_from=utc(2026, 3)),
        )

    def test_pagination(self) -> None:
        cd_identifiers = sorted(self._post_with_dates() for _ in range(3))

        got = sorted(
            change.id
            for change in pagination.iterate(
                lambda cursor: (
                    concept_description_repository.get_all_concept_descriptions_recent_changes(
                        self.server,
                        created_from=datetime.datetime(
                            2000, 1, 1, tzinfo=datetime.timezone.utc
                        ),
                        limit=1,
                        cursor=cursor,
                    )
                )
            )
            if change.id in self.ours
        )
        self.assertEqual(cd_identifiers, got)


class TestQuery(_Case):
    def setUp(self) -> None:
        super().setUp()
        self.id_short = _unique_id_short()
        self.condition = aas_types.EqualComparison(
            eq=(
                aas_types.FieldOperand(field="$cd#idShort"),
                aas_types.StringLiteral(str_val=self.id_short),
            )
        )

    def _post_matching(
        self, id_short: Optional[str] = None
    ) -> aas_types.ConceptDescription:
        concept_description = _concept_description(
            live_tests_common.unique_identifier("cd"),
            id_short=id_short if id_short is not None else self.id_short,
        )
        self._post(concept_description)
        return concept_description

    def test_query_by_id_short(self) -> None:
        concept_description = self._post_matching()
        self._post_matching(id_short=_unique_id_short())

        page = concept_description_repository.query_concept_descriptions(
            self.server, aas_types.Query(condition=self.condition)
        )
        self.assertEqual(
            [aas_jsonization.to_jsonable(concept_description)],
            [aas_jsonization.to_jsonable(got) for got in page.over_result_or_empty()],
        )

    def test_query_ids(self) -> None:
        cd_identifiers = sorted(self._post_matching().id for _ in range(2))

        page = concept_description_repository.query_concept_description_ids(
            self.server,
            aas_types.Query(select=aas_types.QuerySelect.ID, condition=self.condition),
        )
        self.assertEqual(cd_identifiers, sorted(page.over_result_or_empty()))

    def test_pagination(self) -> None:
        cd_identifiers = sorted(self._post_matching().id for _ in range(3))

        query = aas_types.Query(condition=self.condition)
        got = sorted(
            concept_description.id
            for concept_description in pagination.iterate(
                lambda cursor: concept_description_repository.query_concept_descriptions(
                    self.server, query, limit=1, cursor=cursor
                )
            )
        )
        self.assertEqual(cd_identifiers, got)

        ids_query = aas_types.Query(
            select=aas_types.QuerySelect.ID, condition=self.condition
        )
        got_ids = sorted(
            pagination.iterate(
                lambda cursor: concept_description_repository.query_concept_description_ids(
                    self.server, ids_query, limit=1, cursor=cursor
                )
            )
        )
        self.assertEqual(cd_identifiers, got_ids)


if __name__ == "__main__":
    unittest.main()
