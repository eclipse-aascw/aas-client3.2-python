# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the Description API and the Basic Discovery API against live servers."""

from typing import Final, Tuple
import contextlib
import unittest
import uuid

import aas_core3_2.types as aas_types

import live_tests.common as live_tests_common
from aas_client3_2 import errors
from aas_client3_2 import pagination
from aas_testing_client3_2 import description
from aas_testing_client3_2 import discovery

#: Environment variables of all the servers, each of which gives its description
_ALL_URL_VARIABLES: Final[Tuple[str, ...]] = (
    live_tests_common.AAS_REPOSITORY_URL_VARIABLE,
    live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE,
    live_tests_common.CONCEPT_DESCRIPTION_REPOSITORY_URL_VARIABLE,
    live_tests_common.AAS_REGISTRY_URL_VARIABLE,
    live_tests_common.SUBMODEL_REGISTRY_URL_VARIABLE,
    live_tests_common.DISCOVERY_URL_VARIABLE,
    live_tests_common.AASX_FILE_SERVER_URL_VARIABLE,
    live_tests_common.AAS_ENVIRONMENT_URL_VARIABLE,
)


class TestDescription(unittest.TestCase):
    def test_every_server_describes_itself(self) -> None:
        for variable in _ALL_URL_VARIABLES:
            with self.subTest(variable=variable):
                server = live_tests_common.server_from_environment(self, variable)
                got = description.get_self_description(server)
                self.assertGreater(len(got.profiles), 0)

    def test_profiles_as_strings_include_the_known_ones(self) -> None:
        for variable in _ALL_URL_VARIABLES:
            with self.subTest(variable=variable):
                server = live_tests_common.server_from_environment(self, variable)
                known = description.get_self_description(server).profiles
                got = description.get_self_description_profiles(server)
                self.assertLessEqual({profile.value for profile in known}, set(got))


class TestDiscovery(unittest.TestCase):
    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.DISCOVERY_URL_VARIABLE
        )

    def _link(self, *specific_asset_ids: aas_types.SpecificAssetID) -> str:
        aas_identifier = live_tests_common.unique_identifier("aas")
        discovery.post_all_asset_links_by_id(
            self.server, aas_identifier, list(specific_asset_ids)
        )
        self.addCleanup(self._delete_if_exists, aas_identifier)
        return aas_identifier

    def _delete_if_exists(self, aas_identifier: str) -> None:
        with contextlib.suppress(errors.NotFound):
            discovery.delete_all_asset_links_by_id(self.server, aas_identifier)

    def test_round_trip(self) -> None:
        links = [
            aas_types.SpecificAssetID(
                name="globalAssetId", value=f"urn:example:asset:{uuid.uuid4()}"
            ),
            aas_types.SpecificAssetID(name="serialNumber", value=str(uuid.uuid4())),
        ]
        aas_identifier = self._link(*links)

        got = discovery.get_all_asset_links_by_id(self.server, aas_identifier)
        self.assertEqual(
            sorted((link.name, link.value) for link in links),
            sorted((link.name, link.value) for link in got),
        )

    def test_post_replaces_the_links(self) -> None:
        aas_identifier = self._link(
            aas_types.SpecificAssetID(name="serialNumber", value="first")
        )

        discovery.post_all_asset_links_by_id(
            self.server,
            aas_identifier,
            [aas_types.SpecificAssetID(name="batch", value="second")],
        )

        got = discovery.get_all_asset_links_by_id(self.server, aas_identifier)
        self.assertEqual([("batch", "second")], [(x.name, x.value) for x in got])

    def test_delete(self) -> None:
        aas_identifier = self._link(
            aas_types.SpecificAssetID(name="serialNumber", value="1")
        )

        discovery.delete_all_asset_links_by_id(self.server, aas_identifier)

        with self.assertRaises(errors.NotFound):
            discovery.get_all_asset_links_by_id(self.server, aas_identifier)

    def test_lookup_matches_all_the_asset_ids(self) -> None:
        serial_number = aas_types.SpecificAssetID(
            name="serialNumber", value=str(uuid.uuid4())
        )
        batch = aas_types.SpecificAssetID(name="batch", value=str(uuid.uuid4()))
        both = self._link(serial_number, batch)
        self._link(serial_number)

        page = discovery.get_all_asset_administration_shell_ids_by_asset_link(
            self.server, asset_ids=[serial_number, batch]
        )
        self.assertEqual([both], list(page.over_result_or_empty()))

        page = discovery.search_all_asset_administration_shell_ids_by_asset_link(
            self.server,
            [
                aas_types.AssetLink(name=serial_number.name, value=serial_number.value),
                aas_types.AssetLink(name=batch.name, value=batch.value),
            ],
        )
        self.assertEqual([both], list(page.over_result_or_empty()))

    def test_lookup_by_the_global_asset_id(self) -> None:
        global_asset_id = f"urn:example:asset:{uuid.uuid4()}"
        aas_identifier = self._link(
            aas_types.SpecificAssetID(name="globalAssetId", value=global_asset_id)
        )

        page = discovery.search_all_asset_administration_shell_ids_by_asset_link(
            self.server,
            [aas_types.AssetLink(name="globalAssetId", value=global_asset_id)],
        )
        self.assertEqual([aas_identifier], list(page.over_result_or_empty()))

    def test_pagination(self) -> None:
        serial_number = aas_types.SpecificAssetID(
            name="serialNumber", value=str(uuid.uuid4())
        )
        aas_identifiers = sorted(self._link(serial_number) for _ in range(3))

        got = sorted(
            pagination.iterate(
                lambda cursor: discovery.get_all_asset_administration_shell_ids_by_asset_link(
                    self.server, asset_ids=[serial_number], limit=1, cursor=cursor
                )
            )
        )
        self.assertEqual(aas_identifiers, got)

        got = sorted(
            pagination.iterate(
                lambda cursor: discovery.search_all_asset_administration_shell_ids_by_asset_link(
                    self.server,
                    [
                        aas_types.AssetLink(
                            name="serialNumber", value=serial_number.value
                        )
                    ],
                    limit=1,
                    cursor=cursor,
                )
            )
        )
        self.assertEqual(aas_identifiers, got)


if __name__ == "__main__":
    unittest.main()
