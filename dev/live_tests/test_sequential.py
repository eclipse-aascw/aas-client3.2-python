# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test sequences of changes against a live server through the sequential testing client.

Each test changes the server step by step. The sequential testing client checks
the effect of every step with its snapshots (see
:py:mod:`aas_testing_client3_2.sequential`), and the tests check on top of it:

* that PUT and DELETE are idempotent, as HTTP requires (RFC 9110, section 9.2.2),
* that a rejected request has no effect, and
* that all the views of a submodel agree with each other after every step, since
  Part 2 defines them as the serializations of the same submodel, and
* that a request whose connection drops in the middle leaves either the old or
  the complete new resource, and
* that an asynchronous write, a bulk operation or an asynchronous upload of
  a package, has its full effect once it succeeded, and none once it failed.

These properties hold for every reader if the server implements its resources as
regular registers: a read which does not overlap a write gives the last write.
They do not need the reads to be concurrent, so they are checked here one call
after another.
"""

import contextlib
import time
import unittest
from typing import Final, Optional, Tuple

import aas_core3_2.types as aas_types

import live_tests.common as live_tests_common
from aas_client3_2 import aas_registry as client_aas_registry
from aas_client3_2 import aasx_file_server as client_aasx_file_server
from aas_client3_2 import errors
from aas_client3_2 import http
from aas_client3_2 import pagination
from aas_client3_2 import submodel_registry as client_submodel_registry
from aas_client3_2 import submodel_repository as client_submodel_repository
from aas_testing_client3_2 import _checks
from aas_testing_client3_2 import routes
from aas_testing_client3_2.sequential import aas_registry
from aas_testing_client3_2.sequential import aas_repository
from aas_testing_client3_2.sequential import aasx_file_server
from aas_testing_client3_2.sequential import concept_description_repository
from aas_testing_client3_2.sequential import discovery
from aas_testing_client3_2.sequential import interrupted
from aas_testing_client3_2.sequential import submodel_registry
from aas_testing_client3_2.sequential import submodel_repository


def _property(id_short: Optional[str], value: str) -> aas_types.Property:
    return aas_types.Property(
        id_short=id_short, value_type=aas_types.DataTypeDefXSD.INT, value=value
    )


def _submodel(submodel_identifier: str) -> aas_types.Submodel:
    """
    Create a submodel with a nested collection and a list.

    The collections are not empty, since Part 1 is unclear on the value-only
    serialization of an empty collection (see the live tests of the value-only
    serialization).
    """
    return aas_types.Submodel(
        id=submodel_identifier,
        id_short="motor",
        submodel_elements=[
            _property("speed", "1"),
            aas_types.SubmodelElementCollection(
                id_short="limits",
                value=[_property("maximum", "100"), _property("minimum", "0")],
            ),
            aas_types.SubmodelElementList(
                id_short="readings",
                type_value_list_element=aas_types.AASSubmodelElements.PROPERTY,
                value_type_list_element=aas_types.DataTypeDefXSD.INT,
                value=[_property(None, "10"), _property(None, "11")],
            ),
        ],
    )


class _SequentialCase(unittest.TestCase):
    server: http.Server

    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE
        )

    def new_submodel(self) -> aas_types.Submodel:
        submodel = _submodel(live_tests_common.unique_identifier("submodel"))
        submodel_repository.post_submodel(self.server, submodel)
        self.addCleanup(self.delete_quietly, submodel.id)
        return submodel

    def delete_quietly(self, submodel_identifier: str) -> None:
        with contextlib.suppress(errors.NotFound):
            client_submodel_repository.delete_submodel_by_id(
                self.server, submodel_identifier
            )

    def assert_views_agree(self, submodel_identifier: str) -> None:
        """
        Check that all the views of the submodel and of its elements agree.

        The views are compared through the Submodel Repository and through
        the Submodel API at the endpoint of the submodel.
        """
        self.assertEqual(
            [],
            routes.disagreements(
                routes.routes_to_submodel(self.server, submodel_identifier)
            ),
        )


class TestSubmodelLifecycle(_SequentialCase):
    def test_create_replace_patch_and_delete(self) -> None:
        submodel = self.new_submodel()
        self.assert_views_agree(submodel.id)

        replaced = _submodel(submodel.id)
        replaced.category = "PARAMETER"
        submodel_repository.put_submodel_by_id(self.server, submodel.id, replaced)
        self.assert_views_agree(submodel.id)

        submodel_repository.patch_submodel_by_id_metadata(
            self.server,
            submodel.id,
            aas_types.SubmodelMetadata(
                id=submodel.id, id_short="motor", category="CONSTANT"
            ),
        )
        self.assert_views_agree(submodel.id)

        with_new_values = _submodel(submodel.id)
        speed = with_new_values.submodel_elements[0]  # type: ignore[index]
        assert isinstance(speed, aas_types.Property)
        speed.value = "2"
        submodel_repository.patch_submodel_by_id_value_only(
            self.server, submodel.id, with_new_values
        )
        self.assert_views_agree(submodel.id)

        submodel_repository.delete_submodel_by_id(self.server, submodel.id)

    def test_put_is_idempotent(self) -> None:
        submodel = self.new_submodel()

        replaced = _submodel(submodel.id)
        replaced.category = "PARAMETER"
        submodel_repository.put_submodel_by_id(self.server, submodel.id, replaced)
        submodel_repository.put_submodel_by_id(self.server, submodel.id, replaced)
        self.assert_views_agree(submodel.id)

    def test_put_creates_after_delete(self) -> None:
        submodel = self.new_submodel()
        submodel_repository.delete_submodel_by_id(self.server, submodel.id)

        # NOTE (mristin):
        # The sequential client checks that the server answers with 201 now.
        submodel_repository.put_submodel_by_id(self.server, submodel.id, submodel)
        self.assert_views_agree(submodel.id)

    def test_delete_is_idempotent(self) -> None:
        submodel = self.new_submodel()
        submodel_repository.delete_submodel_by_id(self.server, submodel.id)

        # NOTE (mristin):
        # The second deletion finds nothing to delete. The sequential client checks
        # that the rejection has no effect, so the submodel stays deleted.
        with self.assertRaises(errors.NotFound):
            submodel_repository.delete_submodel_by_id(self.server, submodel.id)

    def test_post_of_an_existing_submodel_has_no_effect(self) -> None:
        submodel = self.new_submodel()

        other = _submodel(submodel.id)
        other.category = "PARAMETER"
        with self.assertRaises(errors.Conflict):
            submodel_repository.post_submodel(self.server, other)

        self.assert_views_agree(submodel.id)


class TestElementLifecycle(_SequentialCase):
    def test_add_replace_patch_and_delete(self) -> None:
        submodel = self.new_submodel()

        submodel_repository.post_submodel_element(
            self.server, submodel.id, _property("torque", "5")
        )
        self.assert_views_agree(submodel.id)

        submodel_repository.post_submodel_element_by_path(
            self.server, submodel.id, "limits", _property("nominal", "50")
        )
        self.assert_views_agree(submodel.id)

        submodel_repository.put_submodel_element_by_path(
            self.server, submodel.id, "speed", _property("speed", "3")
        )
        self.assert_views_agree(submodel.id)

        submodel_repository.patch_submodel_element_by_path_value_only(
            self.server, submodel.id, "limits.maximum", _property("maximum", "90")
        )
        self.assert_views_agree(submodel.id)

        submodel_repository.patch_submodel_element_by_path_metadata(
            self.server,
            submodel.id,
            "speed",
            aas_types.PropertyMetadata(
                id_short="speed",
                value_type=aas_types.DataTypeDefXSD.INT,
                category="PARAMETER",
            ),
        )
        self.assert_views_agree(submodel.id)

        submodel_repository.delete_submodel_element_by_path(
            self.server, submodel.id, "limits.minimum"
        )
        self.assert_views_agree(submodel.id)

    # NOTE (mristin):
    # The OpenAPI declares Location for the 201 of PostSubmodelElementByPath, and
    # without it the created resource would be the list itself (RFC 9110, section
    # 15.3.2). BaSyx Go up to v1.1.3 left it out for an item added to a list.
    def test_add_an_item_to_a_list(self) -> None:
        submodel = self.new_submodel()

        submodel_repository.post_submodel_element_by_path(
            self.server, submodel.id, "readings", _property(None, "12")
        )
        self.assert_views_agree(submodel.id)

    def test_put_creates_an_element(self) -> None:
        submodel = self.new_submodel()

        # NOTE (mristin):
        # The sequential client checks that the server answers with 201, since
        # the element did not exist.
        submodel_repository.put_submodel_element_by_path(
            self.server, submodel.id, "limits.nominal", _property("nominal", "50")
        )
        self.assert_views_agree(submodel.id)

    def test_put_of_an_element_is_idempotent(self) -> None:
        submodel = self.new_submodel()

        for _ in range(2):
            submodel_repository.put_submodel_element_by_path(
                self.server, submodel.id, "speed", _property("speed", "3")
            )
        self.assert_views_agree(submodel.id)

    def test_delete_of_an_element_is_idempotent(self) -> None:
        submodel = self.new_submodel()
        submodel_repository.delete_submodel_element_by_path(
            self.server, submodel.id, "limits.minimum"
        )

        with self.assertRaises(errors.NotFound):
            submodel_repository.delete_submodel_element_by_path(
                self.server, submodel.id, "limits.minimum"
            )
        self.assert_views_agree(submodel.id)

    def test_rejected_requests_have_no_effect(self) -> None:
        submodel = self.new_submodel()

        # NOTE (mristin):
        # The request with a duplicate ID-short is rejected.
        with self.assertRaises(errors.Conflict):
            submodel_repository.post_submodel_element(
                self.server, submodel.id, _property("speed", "7")
            )

        # NOTE (mristin):
        # The request with a missing parent is rejected.
        with self.assertRaises(errors.NotFound):
            submodel_repository.post_submodel_element_by_path(
                self.server, submodel.id, "gearbox", _property("ratio", "3")
            )

        # NOTE (mristin):
        # The request with a patch of a missing element is rejected.
        with self.assertRaises(errors.NotFound):
            submodel_repository.patch_submodel_element_by_path_value_only(
                self.server, submodel.id, "torque", _property("torque", "1")
            )

        self.assert_views_agree(submodel.id)


def _shell(aas_identifier: str) -> aas_types.AssetAdministrationShell:
    return aas_types.AssetAdministrationShell(
        id=aas_identifier,
        id_short="machine",
        asset_information=aas_types.AssetInformation(
            asset_kind=aas_types.AssetKind.INSTANCE,
            global_asset_id="urn:example:asset:1",
        ),
    )


def _submodel_reference(submodel_identifier: str) -> aas_types.Reference:
    return aas_types.Reference(
        type=aas_types.ReferenceTypes.MODEL_REFERENCE,
        keys=[
            aas_types.Key(type=aas_types.KeyTypes.SUBMODEL, value=submodel_identifier)
        ],
    )


#: Content of a thumbnail; the server does not need to decode it
_THUMBNAIL: Final[bytes] = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


class TestShellLifecycle(unittest.TestCase):
    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.AAS_REPOSITORY_URL_VARIABLE
        )

    def delete_quietly(self, aas_identifier: str) -> None:
        with contextlib.suppress(errors.NotFound):
            aas_repository.delete_asset_administration_shell_by_id(
                self.server, aas_identifier
            )

    def test_create_change_and_delete(self) -> None:
        shell = _shell(live_tests_common.unique_identifier("aas"))
        aas_repository.post_asset_administration_shell(self.server, shell)
        self.addCleanup(self.delete_quietly, shell.id)

        replaced = _shell(shell.id)
        replaced.id_short = "replaced"
        aas_repository.put_asset_administration_shell_by_id(
            self.server, shell.id, replaced
        )

        aas_repository.put_asset_information(
            self.server,
            shell.id,
            aas_types.AssetInformation(
                asset_kind=aas_types.AssetKind.INSTANCE,
                global_asset_id="urn:example:asset:2",
            ),
        )

        submodel_identifier = live_tests_common.unique_identifier("submodel")
        aas_repository.post_submodel_reference(
            self.server, shell.id, _submodel_reference(submodel_identifier)
        )
        aas_repository.delete_submodel_reference(
            self.server, shell.id, submodel_identifier
        )

        # NOTE (mristin):
        # We give the file name, since BaSyx Go rejects the first upload of
        # a thumbnail without one (see the live tests of the AAS Repository).
        aas_repository.put_thumbnail(
            self.server,
            shell.id,
            _THUMBNAIL,
            file_name="thumbnail.png",
            content_type="image/png",
        )
        aas_repository.delete_thumbnail(self.server, shell.id)

        aas_repository.delete_asset_administration_shell_by_id(self.server, shell.id)

    def test_put_creates(self) -> None:
        shell = _shell(live_tests_common.unique_identifier("aas"))
        self.addCleanup(self.delete_quietly, shell.id)

        # NOTE (mristin):
        # The sequential client checks that the server answers with 201 now,
        # and with 204 the second time.
        for _ in range(2):
            aas_repository.put_asset_administration_shell_by_id(
                self.server, shell.id, shell
            )


class TestSuperpathLifecycle(_SequentialCase):
    """
    Change a submodel through the shell which refers to it.

    The sequential testing client reads the submodel through the same superpath
    before and after each step. We check on top that the views of the Submodel
    Repository agree at the end, since the superpath and the repository serve
    the same submodel. We compare the views only once per test, as the comparison
    reads every view of every element, which is slow.
    """

    def setUp(self) -> None:
        super().setUp()
        self.aas_server = live_tests_common.server_from_environment(
            self, live_tests_common.AAS_REPOSITORY_URL_VARIABLE
        )

    def new_shell_with_submodel(self) -> Tuple[str, aas_types.Submodel]:
        submodel = self.new_submodel()

        shell = _shell(live_tests_common.unique_identifier("aas"))
        shell.submodels = [_submodel_reference(submodel.id)]
        aas_repository.post_asset_administration_shell(self.aas_server, shell)
        self.addCleanup(self.delete_shell_quietly, shell.id)

        return shell.id, submodel

    def delete_shell_quietly(self, aas_identifier: str) -> None:
        with contextlib.suppress(errors.NotFound):
            aas_repository.delete_asset_administration_shell_by_id(
                self.aas_server, aas_identifier
            )

    def test_replace_and_patch_the_submodel(self) -> None:
        aas_identifier, submodel = self.new_shell_with_submodel()

        replaced = _submodel(submodel.id)
        replaced.category = "PARAMETER"
        aas_repository.put_submodel_by_id(
            self.aas_server, aas_identifier, submodel.id, replaced
        )
        patched = _submodel(submodel.id)
        patched.category = "VARIABLE"
        aas_repository.patch_submodel(
            self.aas_server, aas_identifier, submodel.id, patched
        )
        aas_repository.patch_submodel_by_id_metadata(
            self.aas_server,
            aas_identifier,
            submodel.id,
            aas_types.SubmodelMetadata(
                id=submodel.id, id_short="motor", category="CONSTANT"
            ),
        )
        with_new_values = _submodel(submodel.id)
        speed = with_new_values.submodel_elements[0]  # type: ignore[index]
        assert isinstance(speed, aas_types.Property)
        speed.value = "2"
        aas_repository.patch_submodel_by_id_value_only(
            self.aas_server, aas_identifier, submodel.id, with_new_values
        )
        self.assert_views_agree(submodel.id)

    def test_change_the_elements(self) -> None:
        aas_identifier, submodel = self.new_shell_with_submodel()

        aas_repository.post_submodel_element(
            self.aas_server, aas_identifier, submodel.id, _property("torque", "5")
        )
        aas_repository.post_submodel_element_by_path(
            self.aas_server,
            aas_identifier,
            submodel.id,
            "limits",
            _property("nominal", "50"),
        )
        aas_repository.put_submodel_element_by_path(
            self.aas_server,
            aas_identifier,
            submodel.id,
            "speed",
            _property("speed", "3"),
        )
        aas_repository.patch_submodel_element_value_by_path(
            self.aas_server,
            aas_identifier,
            submodel.id,
            "speed",
            _property("speed", "4"),
        )
        aas_repository.patch_submodel_element_value_by_path_value_only(
            self.aas_server,
            aas_identifier,
            submodel.id,
            "limits.maximum",
            _property("maximum", "90"),
        )
        aas_repository.patch_submodel_element_value_by_path_metadata(
            self.aas_server,
            aas_identifier,
            submodel.id,
            "speed",
            aas_types.PropertyMetadata(
                id_short="speed",
                value_type=aas_types.DataTypeDefXSD.INT,
                category="PARAMETER",
            ),
        )
        aas_repository.delete_submodel_element_by_path(
            self.aas_server, aas_identifier, submodel.id, "limits.minimum"
        )
        self.assert_views_agree(submodel.id)

    def test_upload_and_delete_an_attachment(self) -> None:
        aas_identifier, submodel = self.new_shell_with_submodel()
        aas_repository.post_submodel_element(
            self.aas_server,
            aas_identifier,
            submodel.id,
            aas_types.File(id_short="manual", content_type="text/plain"),
        )

        aas_repository.put_file_by_path(
            self.aas_server,
            aas_identifier,
            submodel.id,
            "manual",
            b"Read me.",
            file_name="manual.txt",
            content_type="text/plain",
        )
        aas_repository.delete_file_by_path(
            self.aas_server, aas_identifier, submodel.id, "manual"
        )
        self.assert_views_agree(submodel.id)

    def test_delete_the_submodel(self) -> None:
        aas_identifier, submodel = self.new_shell_with_submodel()

        # NOTE (mristin):
        # The sequential client checks that the submodel is gone from the shell.
        aas_repository.delete_submodel_by_id(
            self.aas_server, aas_identifier, submodel.id
        )


class TestConceptDescriptionLifecycle(unittest.TestCase):
    def test_create_replace_and_delete(self) -> None:
        server = live_tests_common.server_from_environment(
            self, live_tests_common.CONCEPT_DESCRIPTION_REPOSITORY_URL_VARIABLE
        )
        concept_description = aas_types.ConceptDescription(
            id=live_tests_common.unique_identifier("cd"), id_short="speed"
        )
        concept_description_repository.post_concept_description(
            server, concept_description
        )

        replaced = aas_types.ConceptDescription(
            id=concept_description.id, id_short="rotationSpeed"
        )
        concept_description_repository.put_concept_description_by_id(
            server, concept_description.id, replaced
        )

        concept_description_repository.delete_concept_description_by_id(
            server, concept_description.id
        )

        # NOTE (mristin):
        # The sequential client checks that the server answers with 201 now.
        concept_description_repository.put_concept_description_by_id(
            server, concept_description.id, replaced
        )
        concept_description_repository.delete_concept_description_by_id(
            server, concept_description.id
        )


class TestDescriptorLifecycle(unittest.TestCase):
    def test_shell_descriptor(self) -> None:
        server = live_tests_common.server_from_environment(
            self, live_tests_common.AAS_REGISTRY_URL_VARIABLE
        )
        descriptor = aas_types.AssetAdministrationShellDescriptor(
            id=live_tests_common.unique_identifier("aas"), id_short="machine"
        )
        aas_registry.post_asset_administration_shell_descriptor(server, descriptor)

        replaced = aas_types.AssetAdministrationShellDescriptor(
            id=descriptor.id, id_short="replaced"
        )
        aas_registry.put_asset_administration_shell_descriptor_by_id(
            server, descriptor.id, replaced
        )

        submodel_descriptor = live_tests_common.submodel_descriptor(
            live_tests_common.unique_identifier("submodel")
        )
        aas_registry.post_submodel_descriptor_through_superpath(
            server, descriptor.id, submodel_descriptor
        )
        aas_registry.delete_submodel_descriptor_by_id_through_superpath(
            server, descriptor.id, submodel_descriptor.id
        )

        aas_registry.delete_asset_administration_shell_descriptor_by_id(
            server, descriptor.id
        )

    def test_submodel_descriptor(self) -> None:
        server = live_tests_common.server_from_environment(
            self, live_tests_common.SUBMODEL_REGISTRY_URL_VARIABLE
        )
        descriptor = live_tests_common.submodel_descriptor(
            live_tests_common.unique_identifier("submodel")
        )
        submodel_registry.post_submodel_descriptor(server, descriptor)

        replaced = live_tests_common.submodel_descriptor(
            descriptor.id, id_short="replaced"
        )
        submodel_registry.put_submodel_descriptor_by_id(server, descriptor.id, replaced)
        submodel_registry.delete_submodel_descriptor_by_id(server, descriptor.id)

        # NOTE (mristin):
        # The sequential client checks that the server answers with 201 now.
        submodel_registry.put_submodel_descriptor_by_id(server, descriptor.id, replaced)
        submodel_registry.delete_submodel_descriptor_by_id(server, descriptor.id)


class TestBulkLifecycle(unittest.TestCase):
    """
    Register, replace and de-register several descriptors at once.

    The bulk operations are asynchronous, so the sequential testing client checks
    their effect once the result tells their outcome: a successful bulk request
    stored or deleted all the descriptors, and a failed one left all of them as
    they were.
    """

    def test_shell_descriptors(self) -> None:
        server = live_tests_common.server_from_environment(
            self, live_tests_common.AAS_REGISTRY_URL_VARIABLE
        )
        aas_identifiers = [live_tests_common.unique_identifier("aas") for _ in range(3)]
        for aas_identifier in aas_identifiers:
            self.addCleanup(
                self._delete_shell_descriptor_quietly, server, aas_identifier
            )

        handle = aas_registry.bulk_post_asset_administration_shell_descriptor(
            server,
            [
                aas_types.AssetAdministrationShellDescriptor(
                    id=aas_identifier, id_short="machine"
                )
                for aas_identifier in aas_identifiers[:2]
            ],
        )
        live_tests_common.wait_for_bulk(server, handle.handle_id)

        handle = aas_registry.bulk_put_asset_administration_shell_descriptor_by_id(
            server,
            [
                aas_types.AssetAdministrationShellDescriptor(
                    id=aas_identifier, id_short="replaced"
                )
                for aas_identifier in aas_identifiers[:2]
            ],
        )
        live_tests_common.wait_for_bulk(server, handle.handle_id)

        # NOTE (mristin):
        # The first descriptor exists, so the whole bulk request fails, and the
        # sequential testing client checks that neither descriptor changed.
        handle = aas_registry.bulk_post_asset_administration_shell_descriptor(
            server,
            [
                aas_types.AssetAdministrationShellDescriptor(
                    id=aas_identifiers[2], id_short="new"
                ),
                aas_types.AssetAdministrationShellDescriptor(
                    id=aas_identifiers[0], id_short="conflicting"
                ),
            ],
        )
        with self.assertRaises(errors.BadRequest):
            live_tests_common.wait_for_bulk(server, handle.handle_id)

        handle = aas_registry.bulk_delete_asset_administration_shell_descriptor_by_id(
            server, aas_identifiers[:2]
        )
        live_tests_common.wait_for_bulk(server, handle.handle_id)

    def test_submodel_descriptors(self) -> None:
        server = live_tests_common.server_from_environment(
            self, live_tests_common.SUBMODEL_REGISTRY_URL_VARIABLE
        )
        submodel_identifiers = [
            live_tests_common.unique_identifier("submodel") for _ in range(3)
        ]
        for submodel_identifier in submodel_identifiers:
            self.addCleanup(
                self._delete_submodel_descriptor_quietly, server, submodel_identifier
            )

        handle = submodel_registry.bulk_post_submodel(
            server,
            [
                live_tests_common.submodel_descriptor(submodel_identifier)
                for submodel_identifier in submodel_identifiers[:2]
            ],
        )
        live_tests_common.wait_for_bulk(server, handle.handle_id)

        handle = submodel_registry.bulk_put_submodel_descriptors_by_id(
            server,
            [
                live_tests_common.submodel_descriptor(
                    submodel_identifier, id_short="replaced"
                )
                for submodel_identifier in submodel_identifiers[:2]
            ],
        )
        live_tests_common.wait_for_bulk(server, handle.handle_id)

        handle = submodel_registry.bulk_post_submodel(
            server,
            [
                live_tests_common.submodel_descriptor(submodel_identifiers[2]),
                live_tests_common.submodel_descriptor(
                    submodel_identifiers[0], id_short="conflicting"
                ),
            ],
        )
        with self.assertRaises(errors.BadRequest):
            live_tests_common.wait_for_bulk(server, handle.handle_id)

        handle = submodel_registry.bulk_delete_submodel_descriptors_by_id(
            server, submodel_identifiers[:2]
        )
        live_tests_common.wait_for_bulk(server, handle.handle_id)

    @staticmethod
    def _delete_shell_descriptor_quietly(
        server: http.Server, aas_identifier: str
    ) -> None:
        with contextlib.suppress(errors.NotFound):
            client_aas_registry.delete_asset_administration_shell_descriptor_by_id(
                server, aas_identifier
            )

    @staticmethod
    def _delete_submodel_descriptor_quietly(
        server: http.Server, submodel_identifier: str
    ) -> None:
        with contextlib.suppress(errors.NotFound):
            client_submodel_registry.delete_submodel_descriptor_by_id(
                server, submodel_identifier
            )


class TestAssetLinkLifecycle(unittest.TestCase):
    def test_link_replace_and_delete(self) -> None:
        server = live_tests_common.server_from_environment(
            self, live_tests_common.DISCOVERY_URL_VARIABLE
        )
        aas_identifier = live_tests_common.unique_identifier("aas")

        discovery.post_all_asset_links_by_id(
            server,
            aas_identifier,
            [aas_types.SpecificAssetID(name="serialNumber", value="1234")],
        )
        discovery.post_all_asset_links_by_id(
            server,
            aas_identifier,
            [aas_types.SpecificAssetID(name="batch", value="42")],
        )
        discovery.delete_all_asset_links_by_id(server, aas_identifier)


class TestInterruptedRequests(_SequentialCase):
    """
    Drop the connection in the middle of the requests with large bodies.

    The interrupted testing client checks that the server keeps either the old or
    the complete new resource. We cut the body right at the start, in the middle
    and right before its end, since a server which parses the body as a stream
    might store a part of it at any point.
    """

    FRACTIONS = (0.0, 0.5, 0.99)

    def large_submodel(self, submodel_identifier: str) -> aas_types.Submodel:
        return aas_types.Submodel(
            id=submodel_identifier,
            id_short="large",
            submodel_elements=[
                _property(f"property{index}", str(index)) for index in range(2000)
            ],
        )

    def test_put_of_a_submodel(self) -> None:
        submodel = self.new_submodel()
        for fraction in self.FRACTIONS:
            with self.subTest(fraction=fraction):
                interrupted.put_submodel_by_id(
                    self.server,
                    submodel.id,
                    self.large_submodel(submodel.id),
                    fraction=fraction,
                )
        self.assert_views_agree(submodel.id)

    def test_post_of_a_submodel(self) -> None:
        submodel = self.large_submodel(live_tests_common.unique_identifier("submodel"))
        self.addCleanup(self.delete_quietly, submodel.id)
        for fraction in self.FRACTIONS:
            with self.subTest(fraction=fraction):
                interrupted.post_submodel(self.server, submodel, fraction=fraction)

    def test_put_of_an_element(self) -> None:
        submodel = self.new_submodel()
        collection = aas_types.SubmodelElementCollection(
            id_short="limits",
            value=[_property(f"limit{index}", str(index)) for index in range(2000)],
        )
        for fraction in self.FRACTIONS:
            with self.subTest(fraction=fraction):
                interrupted.put_submodel_element_by_path(
                    self.server, submodel.id, "limits", collection, fraction=fraction
                )
        self.assert_views_agree(submodel.id)

    def test_upload_of_an_attachment(self) -> None:
        submodel = self.new_submodel()
        submodel_repository.post_submodel_element(
            self.server,
            submodel.id,
            aas_types.File(id_short="manual", content_type="application/pdf"),
        )
        submodel_repository.put_file_by_path(
            self.server,
            submodel.id,
            "manual",
            b"old content",
            file_name="manual.pdf",
            content_type="application/pdf",
        )

        content = bytes(range(256)) * 4096
        for fraction in self.FRACTIONS:
            with self.subTest(fraction=fraction):
                interrupted.put_file_by_path(
                    self.server,
                    submodel.id,
                    "manual",
                    content,
                    file_name="manual.pdf",
                    content_type="application/pdf",
                    fraction=fraction,
                )


class TestInterruptedShellRequests(unittest.TestCase):
    def test_put_of_a_shell(self) -> None:
        server = live_tests_common.server_from_environment(
            self, live_tests_common.AAS_REPOSITORY_URL_VARIABLE
        )
        aas_identifier = live_tests_common.unique_identifier("aas")
        aas_repository.post_asset_administration_shell(
            server,
            aas_types.AssetAdministrationShell(
                id=aas_identifier,
                asset_information=aas_types.AssetInformation(
                    asset_kind=aas_types.AssetKind.INSTANCE,
                    global_asset_id="urn:example:asset:1",
                ),
            ),
        )
        self.addCleanup(
            aas_repository.delete_asset_administration_shell_by_id,
            server,
            aas_identifier,
        )

        large = aas_types.AssetAdministrationShell(
            id=aas_identifier,
            asset_information=aas_types.AssetInformation(
                asset_kind=aas_types.AssetKind.INSTANCE,
                global_asset_id="urn:example:asset:1",
            ),
            submodels=[
                aas_types.Reference(
                    type=aas_types.ReferenceTypes.MODEL_REFERENCE,
                    keys=[
                        aas_types.Key(
                            type=aas_types.KeyTypes.SUBMODEL,
                            value=f"urn:example:submodel:{index}",
                        )
                    ],
                )
                for index in range(2000)
            ],
        )
        for fraction in TestInterruptedRequests.FRACTIONS:
            with self.subTest(fraction=fraction):
                interrupted.put_asset_administration_shell_by_id(
                    server, aas_identifier, large, fraction=fraction
                )


class TestInterruptedPackageRequests(unittest.TestCase):
    def test_put_of_a_package(self) -> None:
        server = live_tests_common.server_from_environment(
            self, live_tests_common.AASX_FILE_SERVER_URL_VARIABLE
        )
        aas_identifier = live_tests_common.unique_identifier("aas")
        package = live_tests_common.minimal_aasx(aas_identifier)
        description = aasx_file_server.post_aasx_package(
            server, package, aas_ids=[aas_identifier], file_name="machine.aasx"
        )
        self.addCleanup(
            aasx_file_server.delete_aasx_by_package_id, server, description.package_id
        )

        for fraction in TestInterruptedRequests.FRACTIONS:
            with self.subTest(fraction=fraction):
                interrupted.put_aasx_by_package_id(
                    server,
                    description.package_id,
                    package + b"\x00" * 100_000,
                    file_name="machine.aasx",
                    fraction=fraction,
                )


class TestPackageLifecycle(unittest.TestCase):
    def test_upload_replace_and_delete(self) -> None:
        server = live_tests_common.server_from_environment(
            self, live_tests_common.AASX_FILE_SERVER_URL_VARIABLE
        )
        aas_identifier = live_tests_common.unique_identifier("aas")

        description = aasx_file_server.post_aasx_package(
            server,
            live_tests_common.minimal_aasx(aas_identifier),
            aas_ids=[aas_identifier],
            file_name="machine.aasx",
        )
        aasx_file_server.put_aasx_by_package_id(
            server,
            description.package_id,
            live_tests_common.minimal_aasx(aas_identifier),
            aas_ids=[aas_identifier],
            file_name="machine.aasx",
        )
        aasx_file_server.delete_aasx_by_package_id(server, description.package_id)

    @live_tests_common.since_version(3, 2, "The asynchronous upload of the packages")
    def test_asynchronous_upload(self) -> None:
        # NOTE (mristin):
        # The sequential testing client checks, once the status tells the outcome,
        # that the server lists a new package with the uploaded content.
        server = live_tests_common.server_from_environment(
            self, live_tests_common.AASX_FILE_SERVER_URL_VARIABLE
        )
        aas_identifier = live_tests_common.unique_identifier("aas")
        self.addCleanup(self._delete_packages_of, server, aas_identifier)

        handle = aasx_file_server.post_async_aasx_package(
            server,
            live_tests_common.minimal_aasx(aas_identifier),
            aas_ids=[aas_identifier],
            file_name="machine.aasx",
        )

        deadline = time.monotonic() + 30.0
        while True:
            status = aasx_file_server.get_aasx_async_status(server, handle.handle_id)
            if _checks.is_finished(status.execution_state):
                break
            self.assertLess(time.monotonic(), deadline, "The upload did not finish")
            time.sleep(0.1)

        self.assertEqual(aas_types.ExecutionState.COMPLETED, status.execution_state)

    @staticmethod
    def _delete_packages_of(server: http.Server, aas_identifier: str) -> None:
        for description in pagination.iterate(
            lambda cursor: client_aasx_file_server.get_all_aasx_package_ids(
                server, aas_id=aas_identifier, cursor=cursor
            )
        ):
            client_aasx_file_server.delete_aasx_by_package_id(
                server, description.package_id
            )


if __name__ == "__main__":
    unittest.main()
