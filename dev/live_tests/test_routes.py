# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Read the same submodel through every route against the live servers, and compare.

See :py:mod:`aas_testing_client3_2.routes` for the routes and the comparison.
"""

import contextlib
import unittest

import aas_core3_2.types as aas_types

import live_tests.common as live_tests_common
from aas_client3_2 import aas_repository as client_aas_repository
from aas_client3_2 import errors
from aas_client3_2 import submodel_repository as client_submodel_repository
from aas_testing_client3_2 import routes


def _property(id_short: str, value: str) -> aas_types.Property:
    return aas_types.Property(
        id_short=id_short, value_type=aas_types.DataTypeDefXSD.INT, value=value
    )


def _reference(value: str) -> aas_types.Reference:
    return aas_types.Reference(
        type=aas_types.ReferenceTypes.EXTERNAL_REFERENCE,
        keys=[aas_types.Key(type=aas_types.KeyTypes.GLOBAL_REFERENCE, value=value)],
    )


def _submodel(submodel_identifier: str) -> aas_types.Submodel:
    """
    Create a submodel with the kinds of elements which have a value.

    The collections are not empty, since Part 1 is unclear on the ValueOnly
    serialization of an empty collection (see the live tests of the ValueOnly
    serialization).
    """
    return aas_types.Submodel(
        id=submodel_identifier,
        id_short="routes",
        semantic_id=_reference("urn:example:semantic:routes"),
        submodel_elements=[
            _property("speed", "5"),
            aas_types.MultiLanguageProperty(
                id_short="title",
                value=[aas_types.LangStringTextType(language="en", text="Motor")],
            ),
            aas_types.Range(
                id_short="limits",
                value_type=aas_types.DataTypeDefXSD.INT,
                min="0",
                max="100",
            ),
            aas_types.ReferenceElement(
                id_short="manufacturer", value=_reference("urn:example:company")
            ),
            aas_types.SubmodelElementCollection(
                id_short="gearbox",
                value=[
                    _property("ratio", "3"),
                    aas_types.SubmodelElementCollection(
                        id_short="oil", value=[_property("level", "7")]
                    ),
                ],
            ),
            aas_types.SubmodelElementList(
                id_short="readings",
                type_value_list_element=aas_types.AASSubmodelElements.PROPERTY,
                value_type_list_element=aas_types.DataTypeDefXSD.INT,
                value=[
                    aas_types.Property(
                        value_type=aas_types.DataTypeDefXSD.INT, value="10"
                    ),
                    aas_types.Property(
                        value_type=aas_types.DataTypeDefXSD.INT, value="11"
                    ),
                ],
            ),
            aas_types.Entity(
                id_short="housing",
                entity_type=aas_types.EntityType.SELF_MANAGED_ENTITY,
                global_asset_id="urn:example:asset:housing",
                statements=[_property("weight", "12")],
            ),
            aas_types.RelationshipElement(
                id_short="drives",
                first=_reference("urn:example:motor"),
                second=_reference("urn:example:pump"),
            ),
        ],
    )


class TestRoutes(unittest.TestCase):
    def setUp(self) -> None:
        self.submodel_server = live_tests_common.server_from_environment(
            self, live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE
        )
        self.aas_server = live_tests_common.server_from_environment(
            self, live_tests_common.AAS_REPOSITORY_URL_VARIABLE
        )

        self.submodel = _submodel(live_tests_common.unique_identifier("submodel"))
        client_submodel_repository.post_submodel(self.submodel_server, self.submodel)
        self.addCleanup(self._delete_submodel)

        self.aas_identifier = live_tests_common.unique_identifier("aas")
        client_aas_repository.post_asset_administration_shell(
            self.aas_server,
            aas_types.AssetAdministrationShell(
                id=self.aas_identifier,
                asset_information=aas_types.AssetInformation(
                    asset_kind=aas_types.AssetKind.INSTANCE,
                    global_asset_id="urn:example:asset:routes",
                ),
                submodels=[
                    aas_types.Reference(
                        type=aas_types.ReferenceTypes.MODEL_REFERENCE,
                        keys=[
                            aas_types.Key(
                                type=aas_types.KeyTypes.SUBMODEL,
                                value=self.submodel.id,
                            )
                        ],
                    )
                ],
            ),
        )
        self.addCleanup(self._delete_shell)

    def _delete_submodel(self) -> None:
        with contextlib.suppress(errors.NotFound):
            client_submodel_repository.delete_submodel_by_id(
                self.submodel_server, self.submodel.id
            )

    def _delete_shell(self) -> None:
        with contextlib.suppress(errors.NotFound):
            client_aas_repository.delete_asset_administration_shell_by_id(
                self.aas_server, self.aas_identifier
            )

    def test_all_routes_agree(self) -> None:
        all_routes = routes.routes_to_submodel(
            self.submodel_server,
            self.submodel.id,
            aas_repository_server=self.aas_server,
            aas_identifier=self.aas_identifier,
        )
        self.assertEqual([], routes.disagreements(all_routes))


if __name__ == "__main__":
    unittest.main()
