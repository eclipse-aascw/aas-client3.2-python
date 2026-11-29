# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the Submodel Registry API against a live server through the testing client."""

import contextlib
import datetime
import unittest
import uuid
from typing import List, Optional, Set

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

import live_tests.common as live_tests_common
from aas_client3_2 import errors
from aas_client3_2 import pagination
from aas_testing_client3_2 import _checks
from aas_testing_client3_2 import submodel_registry


def _unique_id_short() -> str:
    # NOTE (mristin):
    # An ID-short must start with a letter, and contain only letters, digits and
    # underscores.
    return "desc_" + uuid.uuid4().hex


class _Case(unittest.TestCase):
    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.SUBMODEL_REGISTRY_URL_VARIABLE
        )
        self.ours: Set[str] = set()

    def _post(
        self, descriptor: aas_types.SubmodelDescriptor
    ) -> aas_types.SubmodelDescriptor:
        """Register :paramref:`descriptor`, and de-register it after the test."""
        created = submodel_registry.post_submodel_descriptor(self.server, descriptor)
        self.ours.add(descriptor.id)
        self.addCleanup(self._delete_if_exists, descriptor.id)
        return created

    def _delete_if_exists(self, submodel_identifier: str) -> None:
        with contextlib.suppress(errors.NotFound):
            submodel_registry.delete_submodel_descriptor_by_id(
                self.server, submodel_identifier
            )

    def _exists(self, submodel_identifier: str) -> bool:
        try:
            submodel_registry.get_submodel_descriptor_by_id(
                self.server, submodel_identifier
            )
        except errors.NotFound:
            return False

        return True


class TestSubmodelDescriptors(_Case):
    def test_round_trip(self) -> None:
        submodel_identifier = live_tests_common.unique_identifier("sm")
        descriptor = live_tests_common.submodel_descriptor(
            submodel_identifier, id_short=_unique_id_short()
        )
        descriptor.semantic_id = aas_types.Reference(
            type=aas_types.ReferenceTypes.EXTERNAL_REFERENCE,
            keys=[
                aas_types.Key(
                    type=aas_types.KeyTypes.GLOBAL_REFERENCE,
                    value="https://admin-shell.io/idta/nameplate/3/0/Nameplate",
                )
            ],
        )

        created = self._post(descriptor)
        self.assertEqual(
            aas_jsonization.to_jsonable(descriptor),
            aas_jsonization.to_jsonable(created),
        )

        got = submodel_registry.get_submodel_descriptor_by_id(
            self.server, submodel_identifier
        )
        self.assertEqual(
            aas_jsonization.to_jsonable(descriptor), aas_jsonization.to_jsonable(got)
        )

    def test_put_creates_and_then_replaces(self) -> None:
        submodel_identifier = live_tests_common.unique_identifier("sm")
        self.addCleanup(self._delete_if_exists, submodel_identifier)

        # NOTE (mristin):
        # We call the private functions of the testing client to see the status
        # codes, which distinguish between creating (201) and replacing (204).
        created = submodel_registry._put_submodel_descriptor_by_id(
            self.server,
            submodel_identifier,
            live_tests_common.submodel_descriptor(submodel_identifier),
        )
        self.assertEqual(201, created.response.status_code)

        replacement = live_tests_common.submodel_descriptor(
            submodel_identifier, id_short="replaced"
        )
        replaced = submodel_registry._put_submodel_descriptor_by_id(
            self.server, submodel_identifier, replacement
        )
        self.assertEqual(204, replaced.response.status_code)

        got = submodel_registry.get_submodel_descriptor_by_id(
            self.server, submodel_identifier
        )
        self.assertEqual("replaced", got.id_short)

    def test_post_existing_conflicts(self) -> None:
        submodel_identifier = live_tests_common.unique_identifier("sm")
        self._post(live_tests_common.submodel_descriptor(submodel_identifier))

        with self.assertRaises(errors.Conflict):
            submodel_registry.post_submodel_descriptor(
                self.server, live_tests_common.submodel_descriptor(submodel_identifier)
            )

    def test_delete(self) -> None:
        submodel_identifier = live_tests_common.unique_identifier("sm")
        self._post(live_tests_common.submodel_descriptor(submodel_identifier))

        submodel_registry.delete_submodel_descriptor_by_id(
            self.server, submodel_identifier
        )
        self.assertFalse(self._exists(submodel_identifier))

    def test_missing_is_not_found_with_a_result(self) -> None:
        with self.assertRaises(errors.NotFound) as context:
            submodel_registry.get_submodel_descriptor_by_id(
                self.server, live_tests_common.unique_identifier("sm")
            )

        self.assertIsNotNone(
            context.exception.result,
            f"Expected a Result in the body, but got: {context.exception.response.body!r}",
        )

    def test_pagination(self) -> None:
        # NOTE (mristin):
        # The listing has no filter except the times, so it may contain
        # the descriptors of other tests; we only look at ours.
        submodel_identifiers = sorted(
            self._post(
                live_tests_common.submodel_descriptor(
                    live_tests_common.unique_identifier("sm")
                )
            ).id
            for _ in range(3)
        )

        got = sorted(
            descriptor.id
            for descriptor in pagination.iterate(
                lambda cursor: submodel_registry.get_all_submodel_descriptors(
                    self.server, limit=1, cursor=cursor
                )
            )
            if descriptor.id in self.ours
        )
        self.assertEqual(submodel_identifiers, got)

    @live_tests_common.since_version(
        3, 2, "The filter createdFrom of the submodel descriptors"
    )
    def test_filter_by_created_from(self) -> None:
        # NOTE (mristin):
        # As for the repositories, we set createdAt in the past, so that the filters
        # with the dates far in the past and in the future give the same results
        # whether the server filters by the administrative information or by
        # the time when it stored the descriptor.
        descriptor = live_tests_common.submodel_descriptor(
            live_tests_common.unique_identifier("sm")
        )
        descriptor.administration = aas_types.AdministrativeInformation(
            created_at="2026-01-01T00:00:00Z", updated_at="2026-01-01T00:00:00Z"
        )
        self._post(descriptor)

        def ids(created_from: datetime.datetime) -> List[str]:
            return [
                got.id
                for got in pagination.iterate(
                    lambda cursor: submodel_registry.get_all_submodel_descriptors(
                        self.server, created_from=created_from, cursor=cursor
                    )
                )
                if got.id in self.ours
            ]

        self.assertEqual(
            [descriptor.id],
            ids(datetime.datetime(2000, 1, 1, tzinfo=datetime.timezone.utc)),
        )
        self.assertEqual(
            [], ids(datetime.datetime(2100, 1, 1, tzinfo=datetime.timezone.utc))
        )


class TestQuery(_Case):
    def setUp(self) -> None:
        super().setUp()
        self.id_short = _unique_id_short()
        self.condition = aas_types.EqualComparison(
            eq=(
                aas_types.FieldOperand(field="$smdesc#idShort"),
                aas_types.StringLiteral(str_val=self.id_short),
            )
        )

    def _post_matching(
        self, id_short: Optional[str] = None
    ) -> aas_types.SubmodelDescriptor:
        return self._post(
            live_tests_common.submodel_descriptor(
                live_tests_common.unique_identifier("sm"),
                id_short=id_short if id_short is not None else self.id_short,
            )
        )

    def test_query_by_id_short(self) -> None:
        descriptor = self._post_matching()
        self._post_matching(id_short=_unique_id_short())

        page = submodel_registry.query_submodel_descriptors(
            self.server, aas_types.Query(condition=self.condition)
        )
        self.assertEqual(
            [aas_jsonization.to_jsonable(descriptor)],
            [aas_jsonization.to_jsonable(got) for got in page.over_result_or_empty()],
        )

    def test_query_ids(self) -> None:
        submodel_identifiers = sorted(self._post_matching().id for _ in range(2))

        page = submodel_registry.query_submodel_descriptor_ids(
            self.server,
            aas_types.Query(select=aas_types.QuerySelect.ID, condition=self.condition),
        )
        self.assertEqual(submodel_identifiers, sorted(page.over_result_or_empty()))

    def test_pagination(self) -> None:
        submodel_identifiers = sorted(self._post_matching().id for _ in range(3))

        query = aas_types.Query(condition=self.condition)
        got = sorted(
            descriptor.id
            for descriptor in pagination.iterate(
                lambda cursor: submodel_registry.query_submodel_descriptors(
                    self.server, query, limit=1, cursor=cursor
                )
            )
        )
        self.assertEqual(submodel_identifiers, got)


class TestBulk(_Case):
    def test_post_put_and_delete(self) -> None:
        submodel_identifiers = [
            live_tests_common.unique_identifier("sm") for _ in range(2)
        ]
        for submodel_identifier in submodel_identifiers:
            self.addCleanup(self._delete_if_exists, submodel_identifier)

        handle = submodel_registry.bulk_post_submodel(
            self.server,
            [
                live_tests_common.submodel_descriptor(submodel_identifier)
                for submodel_identifier in submodel_identifiers
            ],
        )
        live_tests_common.wait_for_bulk(self.server, handle.handle_id)
        self.assertTrue(all(self._exists(an_id) for an_id in submodel_identifiers))

        handle = submodel_registry.bulk_put_submodel_descriptors_by_id(
            self.server,
            [
                live_tests_common.submodel_descriptor(
                    submodel_identifier, id_short="replaced"
                )
                for submodel_identifier in submodel_identifiers
            ],
        )
        live_tests_common.wait_for_bulk(self.server, handle.handle_id)
        for submodel_identifier in submodel_identifiers:
            got = submodel_registry.get_submodel_descriptor_by_id(
                self.server, submodel_identifier
            )
            self.assertEqual("replaced", got.id_short)

        handle = submodel_registry.bulk_delete_submodel_descriptors_by_id(
            self.server, submodel_identifiers
        )
        live_tests_common.wait_for_bulk(self.server, handle.handle_id)
        self.assertFalse(any(self._exists(an_id) for an_id in submodel_identifiers))

    def test_failed_bulk_is_atomic(self) -> None:
        existing = live_tests_common.unique_identifier("sm")
        self._post(live_tests_common.submodel_descriptor(existing))
        new = live_tests_common.unique_identifier("sm")
        self.addCleanup(self._delete_if_exists, new)

        handle = submodel_registry.bulk_post_submodel(
            self.server,
            [
                live_tests_common.submodel_descriptor(new),
                live_tests_common.submodel_descriptor(existing),
            ],
        )
        with self.assertRaises(errors.BadRequest):
            live_tests_common.wait_for_bulk(self.server, handle.handle_id)

        self.assertFalse(self._exists(new))

    def test_failed_bulk_post_leaves_the_existing_descriptor(self) -> None:
        existing = live_tests_common.submodel_descriptor(
            live_tests_common.unique_identifier("sm"), id_short="original"
        )
        self._post(existing)

        handle = submodel_registry.bulk_post_submodel(
            self.server,
            [
                live_tests_common.submodel_descriptor(
                    live_tests_common.unique_identifier("sm"), id_short="other"
                ),
                live_tests_common.submodel_descriptor(existing.id, id_short="replaced"),
            ],
        )
        with self.assertRaises(errors.BadRequest):
            live_tests_common.wait_for_bulk(self.server, handle.handle_id)

        # NOTE (mristin):
        # Part 2 asks the bulk operations to be atomic: "A client must not expect
        # that any part of the request has been persisted". The conflicting item
        # must not have overwritten the existing descriptor either.
        got = submodel_registry.get_submodel_descriptor_by_id(self.server, existing.id)
        self.assertTrue(_checks.same(existing, got))

    def test_failed_bulk_delete_is_atomic(self) -> None:
        existing = live_tests_common.unique_identifier("sm")
        self._post(live_tests_common.submodel_descriptor(existing))
        unknown = live_tests_common.unique_identifier("sm")

        handle = submodel_registry.bulk_delete_submodel_descriptors_by_id(
            self.server, [existing, unknown]
        )
        with self.assertRaises((errors.BadRequest, errors.NotFound)):
            live_tests_common.wait_for_bulk(self.server, handle.handle_id)

        self.assertTrue(self._exists(existing))

    def test_failed_bulk_gives_a_result(self) -> None:
        existing = live_tests_common.unique_identifier("sm")
        self._post(live_tests_common.submodel_descriptor(existing))

        handle = submodel_registry.bulk_post_submodel(
            self.server, [live_tests_common.submodel_descriptor(existing)]
        )
        with self.assertRaises(errors.BadRequest) as context:
            live_tests_common.wait_for_bulk(self.server, handle.handle_id)

        self.assertIsNotNone(
            context.exception.result,
            f"Expected a Result in the body, but got: {context.exception.response.body!r}",
        )


if __name__ == "__main__":
    unittest.main()
