# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the Serialization API against a live server through the testing client."""

import json
import unittest
import zipfile
import io

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

import live_tests.common as live_tests_common
from aas_client3_2 import serialization as client_serialization
from aas_testing_client3_2 import aas_repository
from aas_testing_client3_2 import concept_description_repository
from aas_testing_client3_2 import serialization
from aas_testing_client3_2 import submodel_repository

_Format = client_serialization.SerializationFormat


class TestSerialization(unittest.TestCase):
    def setUp(self) -> None:
        # NOTE (mristin):
        # The AAS Environment of BaSyx Go shares the database with
        # the repositories, so it serializes what we store there.
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.AAS_ENVIRONMENT_URL_VARIABLE
        )
        aas_server = live_tests_common.server_from_environment(
            self, live_tests_common.AAS_REPOSITORY_URL_VARIABLE
        )
        submodel_server = live_tests_common.server_from_environment(
            self, live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE
        )
        cd_server = live_tests_common.server_from_environment(
            self, live_tests_common.CONCEPT_DESCRIPTION_REPOSITORY_URL_VARIABLE
        )

        self.cd_identifier = live_tests_common.unique_identifier("cd")
        concept_description_repository.post_concept_description(
            cd_server, aas_types.ConceptDescription(id=self.cd_identifier)
        )
        self.addCleanup(
            concept_description_repository.delete_concept_description_by_id,
            cd_server,
            self.cd_identifier,
        )

        self.submodel_identifier = live_tests_common.unique_identifier("sm")
        submodel_repository.post_submodel(
            submodel_server,
            aas_types.Submodel(
                id=self.submodel_identifier,
                submodel_elements=[
                    aas_types.Property(
                        id_short="speed",
                        value_type=aas_types.DataTypeDefXSD.INT,
                        value="5",
                        semantic_id=aas_types.Reference(
                            type=aas_types.ReferenceTypes.MODEL_REFERENCE,
                            keys=[
                                aas_types.Key(
                                    type=aas_types.KeyTypes.CONCEPT_DESCRIPTION,
                                    value=self.cd_identifier,
                                )
                            ],
                        ),
                    )
                ],
            ),
        )
        self.addCleanup(
            submodel_repository.delete_submodel_by_id,
            submodel_server,
            self.submodel_identifier,
        )

        self.aas_identifier = live_tests_common.unique_identifier("aas")
        aas_repository.post_asset_administration_shell(
            aas_server,
            aas_types.AssetAdministrationShell(
                id=self.aas_identifier,
                asset_information=aas_types.AssetInformation(
                    asset_kind=aas_types.AssetKind.INSTANCE,
                    global_asset_id="urn:example:asset:1",
                ),
            ),
        )
        self.addCleanup(
            aas_repository.delete_asset_administration_shell_by_id,
            aas_server,
            self.aas_identifier,
        )

    def _environment(self, include_concept_descriptions: bool) -> aas_types.Environment:
        with serialization.generate_serialization_by_ids(
            self.server,
            aas_ids=[self.aas_identifier],
            submodel_ids=[self.submodel_identifier],
            include_concept_descriptions=include_concept_descriptions,
            serialization_format=_Format.JSON,
        ) as download:
            return aas_jsonization.environment_from_jsonable(
                json.loads(b"".join(download.iter_chunks()))
            )

    def test_json(self) -> None:
        environment = self._environment(include_concept_descriptions=True)

        self.assertEqual(
            [self.aas_identifier],
            [
                shell.id
                for shell in environment.over_asset_administration_shells_or_empty()
            ],
        )
        self.assertEqual(
            [self.submodel_identifier],
            [submodel.id for submodel in environment.over_submodels_or_empty()],
        )
        self.assertEqual(
            [self.cd_identifier],
            [cd.id for cd in environment.over_concept_descriptions_or_empty()],
        )

    def test_without_concept_descriptions(self) -> None:
        environment = self._environment(include_concept_descriptions=False)
        self.assertEqual([], list(environment.over_concept_descriptions_or_empty()))

    def test_xml(self) -> None:
        with serialization.generate_serialization_by_ids(
            self.server,
            aas_ids=[self.aas_identifier],
            serialization_format=_Format.XML,
        ) as download:
            content = b"".join(download.iter_chunks()).decode("utf-8")

        self.assertIn("https://admin-shell.io/aas/3/2", content)

    # NOTE (mristin):
    # The OpenAPI gives the AASX package as application/aas+zip, while the table
    # of the HTTP API in Part 2 gives application/aasx+xml, and the AASX File
    # Server API gives application/asset-administration-shell-package. The client
    # follows the OpenAPI.
    def test_aasx(self) -> None:
        with serialization.generate_serialization_by_ids(
            self.server,
            aas_ids=[self.aas_identifier],
            serialization_format=_Format.AASX,
        ) as download:
            content = b"".join(download.iter_chunks())

        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            self.assertIn("[Content_Types].xml", archive.namelist())


if __name__ == "__main__":
    unittest.main()
