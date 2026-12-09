# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the Submodel Repository API against a live server through the testing client."""

import base64
import collections.abc
import contextlib
import copy
import datetime
import io
import json
import tempfile
import time
import unittest
import uuid
from typing import Any, Dict, Final, List, Mapping, Optional, Sequence, Tuple

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

import live_tests.common as live_tests_common
from aas_client3_2 import _metadata
from aas_client3_2 import _value_only
from aas_client3_2 import errors
from aas_testing_client3_2 import _checks
from aas_testing_client3_2 import submodel_repository


def _property(id_short: Optional[str], value: str) -> aas_types.Property:
    return aas_types.Property(
        id_short=id_short, value_type=aas_types.DataTypeDefXSD.INT, value=value
    )


def _semantic_id(value: str) -> aas_types.Reference:
    return aas_types.Reference(
        type=aas_types.ReferenceTypes.EXTERNAL_REFERENCE,
        keys=[aas_types.Key(type=aas_types.KeyTypes.GLOBAL_REFERENCE, value=value)],
    )


def _submodel(
    submodel_identifier: str,
    id_short: Optional[str] = None,
    semantic_id: Optional[aas_types.Reference] = None,
    supplemental_semantic_ids: Optional[List[aas_types.Reference]] = None,
) -> aas_types.Submodel:
    """Create a submodel with a nested collection and a list."""
    return aas_types.Submodel(
        id=submodel_identifier,
        id_short=id_short,
        semantic_id=semantic_id,
        supplemental_semantic_ids=supplemental_semantic_ids,
        submodel_elements=[
            _property("speed", "1"),
            aas_types.SubmodelElementCollection(
                id_short="motor",
                value=[
                    _property("temperature", "20"),
                    aas_types.SubmodelElementCollection(
                        id_short="gearbox", value=[_property("ratio", "3")]
                    ),
                ],
            ),
            aas_types.SubmodelElementList(
                id_short="readings",
                type_value_list_element=aas_types.AASSubmodelElements.PROPERTY,
                value_type_list_element=aas_types.DataTypeDefXSD.INT,
                value=[_property(None, "10"), _property(None, "11")],
            ),
        ],
    )


def _unique_id_short() -> str:
    return "submodel_" + uuid.uuid4().hex


def _jsonable(instance: aas_types.Class) -> object:
    """
    Serialize :paramref:`instance` to JSON for the comparison in the tests.

    The servers may order the elements named by their ID-shorts as they like (see
    :py:func:`aas_testing_client3_2._checks.canonical`).
    """
    return _checks.canonical(instance)


#: Fields, per model type, which Part 1 leaves out of the metadata
_NOT_IN_METADATA: Final[Mapping[str, Sequence[str]]] = {
    "Submodel": ["submodelElements"],
    "SubmodelElementCollection": ["value"],
    "SubmodelElementList": ["value"],
    "Entity": ["statements", "globalAssetId", "specificAssetIds"],
    "BasicEventElement": ["observed"],
    "Property": ["value", "valueId"],
    "MultiLanguageProperty": ["value", "valueId"],
    "Range": ["min", "max"],
    "ReferenceElement": ["value"],
    "RelationshipElement": ["first", "second"],
    "AnnotatedRelationshipElement": ["first", "second", "annotations"],
    "Blob": ["value", "contentType"],
    "File": ["value", "contentType"],
}


def _expected_metadata(instance: aas_types.Class) -> object:
    """Give the metadata of :paramref:`instance` as Part 1 defines it, in JSON."""
    jsonable = aas_jsonization.to_jsonable(instance)
    assert isinstance(jsonable, collections.abc.Mapping)

    left_out = _NOT_IN_METADATA[jsonable["modelType"]]
    return {key: value for key, value in jsonable.items() if key not in left_out}


def _metadata_jsonable(metadata: aas_types.Class) -> object:
    """Serialize :paramref:`metadata` to JSON as sent over HTTP."""
    jsonable = aas_jsonization.to_jsonable(metadata)
    _metadata.strip_metadata_suffix_from_model_type_in_situ(jsonable)
    return jsonable


class TestSubmodelRepository(unittest.TestCase):
    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE
        )

    def _post(self, submodel: aas_types.Submodel) -> None:
        """Create :paramref:`submodel`, and delete it after the test."""
        submodel_repository.post_submodel(self.server, submodel)
        self.addCleanup(self._delete_if_exists, submodel.id)

    def _delete_if_exists(self, submodel_identifier: str) -> None:
        with contextlib.suppress(errors.NotFound):
            submodel_repository.delete_submodel_by_id(self.server, submodel_identifier)

    def test_round_trip(self) -> None:
        submodel_identifier = live_tests_common.unique_identifier("sm")
        submodel = _submodel(submodel_identifier, id_short=_unique_id_short())
        self._post(submodel)

        got = submodel_repository.get_submodel_by_id(self.server, submodel_identifier)
        self.assertEqual(_jsonable(submodel), _jsonable(got))

        submodel_repository.get_submodel_by_id_reference(
            self.server, submodel_identifier
        )

    def test_submodel_without_id_short(self) -> None:
        submodel_identifier = live_tests_common.unique_identifier("sm")
        submodel = _submodel(submodel_identifier)
        self._post(submodel)

        got = submodel_repository.get_submodel_by_id(self.server, submodel_identifier)
        self.assertEqual(_jsonable(submodel), _jsonable(got))

    def test_put_creates_and_then_updates(self) -> None:
        submodel_identifier = live_tests_common.unique_identifier("sm")
        self.addCleanup(self._delete_if_exists, submodel_identifier)

        # NOTE (mristin):
        # We call the private functions of the testing client to see the status
        # codes, which distinguish between creating (201) and updating (204).
        created = submodel_repository._put_submodel_by_id(
            self.server,
            submodel_identifier,
            _submodel(submodel_identifier, id_short=_unique_id_short()),
        )
        self.assertEqual(201, created.response.status_code)

        updated_submodel = _submodel(submodel_identifier, id_short=_unique_id_short())
        updated = submodel_repository._put_submodel_by_id(
            self.server, submodel_identifier, updated_submodel
        )
        self.assertEqual(204, updated.response.status_code)

        got = submodel_repository.get_submodel_by_id(self.server, submodel_identifier)
        self.assertEqual(_jsonable(updated_submodel), _jsonable(got))

    def test_post_existing_submodel_conflicts(self) -> None:
        submodel_identifier = live_tests_common.unique_identifier("sm")
        self._post(_submodel(submodel_identifier))

        with self.assertRaises(errors.Conflict):
            submodel_repository.post_submodel(
                self.server, _submodel(submodel_identifier)
            )

    def test_delete(self) -> None:
        submodel_identifier = live_tests_common.unique_identifier("sm")
        submodel_repository.post_submodel(self.server, _submodel(submodel_identifier))

        submodel_repository.delete_submodel_by_id(self.server, submodel_identifier)

        with self.assertRaises(errors.NotFound) as context:
            submodel_repository.get_submodel_by_id(self.server, submodel_identifier)
        self.assertIsNotNone(context.exception.result)

        with self.assertRaises(errors.NotFound):
            submodel_repository.delete_submodel_by_id(self.server, submodel_identifier)

    def test_patch_submodel_by_id(self) -> None:
        submodel_identifier = live_tests_common.unique_identifier("sm")
        id_short = _unique_id_short()
        self._post(_submodel(submodel_identifier, id_short=id_short))

        # NOTE (mristin):
        # Part 2 requires the patched elements to exist on the server, so we keep
        # the structure and change only the values.
        patched = _submodel(submodel_identifier, id_short=id_short)
        speed = patched.submodel_elements[0] if patched.submodel_elements else None
        assert isinstance(speed, aas_types.Property)
        speed.value = "2"

        submodel_repository.patch_submodel_by_id(
            self.server, submodel_identifier, patched
        )

        got = submodel_repository.get_submodel_by_id(self.server, submodel_identifier)
        self.assertEqual(_jsonable(patched), _jsonable(got))

    def test_get_submodel_by_id_metadata(self) -> None:
        submodel_identifier = live_tests_common.unique_identifier("sm")
        submodel = _submodel(
            submodel_identifier,
            id_short=_unique_id_short(),
            semantic_id=_semantic_id("urn:example:metadata"),
        )
        self._post(submodel)

        got = submodel_repository.get_submodel_by_id_metadata(
            self.server, submodel_identifier
        )
        self.assertEqual(_expected_metadata(submodel), _metadata_jsonable(got))

    def test_get_all_submodels_metadata_with_id_short(self) -> None:
        submodel_identifier = live_tests_common.unique_identifier("sm")
        id_short = _unique_id_short()
        submodel = _submodel(submodel_identifier, id_short=id_short)
        self._post(submodel)

        page = submodel_repository.get_all_submodels_metadata(
            self.server, id_short=id_short
        )
        self.assertEqual(
            [_expected_metadata(submodel)],
            [_metadata_jsonable(item) for item in page.over_result_or_empty()],
        )

    def test_patch_submodel_by_id_metadata(self) -> None:
        submodel_identifier = live_tests_common.unique_identifier("sm")
        id_short = _unique_id_short()
        self._post(_submodel(submodel_identifier, id_short=id_short))

        semantic_id = _semantic_id("urn:example:patched")
        submodel_repository.patch_submodel_by_id_metadata(
            self.server,
            submodel_identifier,
            aas_types.SubmodelMetadata(
                id=submodel_identifier, id_short=id_short, semantic_id=semantic_id
            ),
        )

        # NOTE (mristin):
        # The submodel elements remain unchanged with the metadata.
        expected = _submodel(
            submodel_identifier, id_short=id_short, semantic_id=semantic_id
        )
        got = submodel_repository.get_submodel_by_id(self.server, submodel_identifier)
        self.assertEqual(_jsonable(expected), _jsonable(got))

    def test_pagination_with_id_short(self) -> None:
        id_short = _unique_id_short()
        submodel_identifiers = sorted(
            live_tests_common.unique_identifier("sm") for _ in range(3)
        )
        for submodel_identifier in submodel_identifiers:
            self._post(_submodel(submodel_identifier, id_short=id_short))

        got = [
            submodel.id
            for submodel in live_tests_common.iterate(
                lambda cursor: submodel_repository.get_all_submodels(
                    self.server, id_short=id_short, limit=1, cursor=cursor
                )
            )
        ]
        self.assertEqual(submodel_identifiers, sorted(got))

        references = [
            reference.keys[0].value
            for reference in live_tests_common.iterate(
                lambda cursor: submodel_repository.get_all_submodels_reference(
                    self.server, id_short=id_short, limit=2, cursor=cursor
                )
            )
        ]
        self.assertEqual(submodel_identifiers, sorted(references))

    def test_filter_by_semantic_id(self) -> None:
        semantic_id = _semantic_id(f"https://example.com/semantics/{uuid.uuid4()}")

        with_semantic_id = live_tests_common.unique_identifier("sm")
        self._post(_submodel(with_semantic_id, semantic_id=semantic_id))

        with_supplemental = live_tests_common.unique_identifier("sm")
        self._post(
            _submodel(
                with_supplemental,
                semantic_id=_semantic_id("https://example.com/semantics/other"),
                supplemental_semantic_ids=[semantic_id],
            )
        )

        self._post(_submodel(live_tests_common.unique_identifier("sm")))

        # NOTE (mristin):
        # The specification lets the parameter target both the semantic ID and
        # the supplemental semantic IDs.
        expected = sorted([with_semantic_id, with_supplemental])

        got = [
            submodel.id
            for submodel in live_tests_common.iterate(
                lambda cursor: submodel_repository.get_all_submodels(
                    self.server, semantic_id=semantic_id, cursor=cursor
                )
            )
        ]
        self.assertEqual(expected, sorted(got))

        references = [
            reference.keys[0].value
            for reference in live_tests_common.iterate(
                lambda cursor: submodel_repository.get_all_submodels_reference(
                    self.server, semantic_id=semantic_id, cursor=cursor
                )
            )
        ]
        self.assertEqual(expected, sorted(references))

    def test_blob_values_are_omitted_by_default(self) -> None:
        submodel_identifier = live_tests_common.unique_identifier("sm")
        self._post(_submodel(submodel_identifier, id_short=_unique_id_short()))

        # NOTE (mristin):
        # We add the blob with an update, which has no body in the response, so
        # that the test does not depend on whether the server sends the blob
        # values back when creating.
        blob = aas_types.Blob(
            id_short="image", content_type="image/png", value=b"\x89PNG\r\n\x1a\n"
        )
        with_blob = _submodel(submodel_identifier, id_short=_unique_id_short())
        assert with_blob.submodel_elements is not None
        with_blob.submodel_elements.append(blob)
        submodel_repository.put_submodel_by_id(
            self.server, submodel_identifier, with_blob
        )

        # NOTE (mristin):
        # The testing client checks that the blob values are omitted.
        submodel_repository.get_submodel_by_id(self.server, submodel_identifier)
        submodel_repository.get_submodel_element_by_path(
            self.server, submodel_identifier, "image"
        )

        got = submodel_repository.get_submodel_element_by_path(
            self.server,
            submodel_identifier,
            "image",
            extent=aas_types.Extent.WITH_BLOB_VALUE,
        )
        self.assertEqual(_jsonable(blob), _jsonable(got))


class TestSubmodelElements(unittest.TestCase):
    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE
        )

        self.submodel_identifier = live_tests_common.unique_identifier("sm")
        submodel_repository.post_submodel(
            self.server, _submodel(self.submodel_identifier)
        )
        self.addCleanup(
            submodel_repository.delete_submodel_by_id,
            self.server,
            self.submodel_identifier,
        )

    def test_get_all_submodel_elements_in_pages(self) -> None:
        got = [
            element.id_short
            for element in live_tests_common.iterate(
                lambda cursor: submodel_repository.get_all_submodel_elements(
                    self.server, self.submodel_identifier, limit=1, cursor=cursor
                )
            )
        ]
        # NOTE (mristin):
        # The elements of a submodel are not ordered, so the server may page them
        # in any order.
        self.assertEqual(["motor", "readings", "speed"], sorted(got))

    def test_get_all_submodel_elements_metadata_in_pages(self) -> None:
        got = sorted(
            (str(metadata.id_short), type(metadata).__name__)
            for metadata in live_tests_common.iterate(
                lambda cursor: submodel_repository.get_all_submodel_elements_metadata(
                    self.server, self.submodel_identifier, limit=1, cursor=cursor
                )
            )
        )
        self.assertEqual(
            [
                ("motor", "SubmodelElementCollectionMetadata"),
                ("readings", "SubmodelElementListMetadata"),
                ("speed", "PropertyMetadata"),
            ],
            got,
        )

    def test_get_submodel_element_by_path_metadata(self) -> None:
        got = submodel_repository.get_submodel_element_by_path_metadata(
            self.server, self.submodel_identifier, "motor.temperature"
        )
        self.assertEqual(
            _expected_metadata(_property("temperature", "20")),
            _metadata_jsonable(got),
        )

    def test_get_submodel_element_by_path_metadata_of_a_collection(self) -> None:
        got = submodel_repository.get_submodel_element_by_path_metadata(
            self.server, self.submodel_identifier, "motor"
        )
        self.assertEqual(
            {"idShort": "motor", "modelType": "SubmodelElementCollection"},
            _metadata_jsonable(got),
        )

    def test_get_submodel_element_by_path(self) -> None:
        got = submodel_repository.get_submodel_element_by_path(
            self.server, self.submodel_identifier, "motor.temperature"
        )
        self.assertEqual(_jsonable(_property("temperature", "20")), _jsonable(got))

    def test_get_submodel_element_of_a_list_by_index(self) -> None:
        got = submodel_repository.get_submodel_element_by_path(
            self.server, self.submodel_identifier, "readings[1]"
        )
        self.assertEqual(_jsonable(_property(None, "11")), _jsonable(got))

    def test_level_core_of_a_submodel(self) -> None:
        # NOTE (mristin):
        # The testing client checks that the direct children come without their
        # children.
        got = submodel_repository.get_submodel_by_id(
            self.server, self.submodel_identifier, level=aas_types.Level.CORE
        )
        self.assertEqual(
            ["motor", "readings", "speed"],
            sorted(
                str(element.id_short)
                for element in got.over_submodel_elements_or_empty()
            ),
        )

    def test_level_core_of_an_element(self) -> None:
        got = submodel_repository.get_submodel_element_by_path(
            self.server, self.submodel_identifier, "motor", level=aas_types.Level.CORE
        )
        assert isinstance(got, aas_types.SubmodelElementCollection)
        self.assertEqual(
            ["gearbox", "temperature"],
            sorted(str(element.id_short) for element in got.over_value_or_empty()),
        )

    def test_level_core_of_a_listing(self) -> None:
        page = submodel_repository.get_all_submodels(
            self.server, level=aas_types.Level.CORE, limit=10
        )
        self.assertGreater(len(list(page.over_result_or_empty())), 0)

    def test_missing_element_is_not_found(self) -> None:
        with self.assertRaises(errors.NotFound):
            submodel_repository.get_submodel_element_by_path(
                self.server, self.submodel_identifier, "motor.missing"
            )

    def test_post_submodel_element(self) -> None:
        element = _property("torque", "5")
        submodel_repository.post_submodel_element(
            self.server, self.submodel_identifier, element
        )

        got = submodel_repository.get_submodel_element_by_path(
            self.server, self.submodel_identifier, "torque"
        )
        self.assertEqual(_jsonable(element), _jsonable(got))

    def test_post_existing_submodel_element_conflicts(self) -> None:
        with self.assertRaises(errors.Conflict):
            submodel_repository.post_submodel_element(
                self.server, self.submodel_identifier, _property("speed", "2")
            )

    def test_post_submodel_element_by_path(self) -> None:
        element = _property("pressure", "3")
        submodel_repository.post_submodel_element_by_path(
            self.server, self.submodel_identifier, "motor", element
        )

        got = submodel_repository.get_submodel_element_by_path(
            self.server, self.submodel_identifier, "motor.pressure"
        )
        self.assertEqual(_jsonable(element), _jsonable(got))

    def test_put_submodel_element_by_path_updates(self) -> None:
        element = _property("temperature", "25")
        updated = submodel_repository._put_submodel_element_by_path(
            self.server, self.submodel_identifier, "motor.temperature", element
        )
        self.assertEqual(204, updated.response.status_code)

        got = submodel_repository.get_submodel_element_by_path(
            self.server, self.submodel_identifier, "motor.temperature"
        )
        self.assertEqual(_jsonable(element), _jsonable(got))

    def test_put_submodel_element_by_path_creates(self) -> None:
        element = _property("humidity", "40")
        created = submodel_repository._put_submodel_element_by_path(
            self.server, self.submodel_identifier, "motor.humidity", element
        )
        self.assertEqual(201, created.response.status_code)

        got = submodel_repository.get_submodel_element_by_path(
            self.server, self.submodel_identifier, "motor.humidity"
        )
        self.assertEqual(_jsonable(element), _jsonable(got))

    def test_patch_submodel_element_by_path(self) -> None:
        element = _property("temperature", "30")
        submodel_repository.patch_submodel_element_by_path(
            self.server, self.submodel_identifier, "motor.temperature", element
        )

        got = submodel_repository.get_submodel_element_by_path(
            self.server, self.submodel_identifier, "motor.temperature"
        )
        self.assertEqual(_jsonable(element), _jsonable(got))

    def test_patch_submodel_element_by_path_metadata(self) -> None:
        description = [aas_types.LangStringTextType(language="en", text="Heat")]
        submodel_repository.patch_submodel_element_by_path_metadata(
            self.server,
            self.submodel_identifier,
            "motor.temperature",
            aas_types.PropertyMetadata(
                id_short="temperature",
                value_type=aas_types.DataTypeDefXSD.INT,
                description=description,
            ),
        )

        # NOTE (mristin):
        # The value remains unchanged with the metadata.
        expected = _property("temperature", "20")
        expected.description = description

        got = submodel_repository.get_submodel_element_by_path(
            self.server, self.submodel_identifier, "motor.temperature"
        )
        self.assertEqual(_jsonable(expected), _jsonable(got))

    def test_delete_submodel_element_by_path(self) -> None:
        submodel_repository.delete_submodel_element_by_path(
            self.server, self.submodel_identifier, "motor.temperature"
        )

        with self.assertRaises(errors.NotFound):
            submodel_repository.get_submodel_element_by_path(
                self.server, self.submodel_identifier, "motor.temperature"
            )

        with self.assertRaises(errors.NotFound):
            submodel_repository.delete_submodel_element_by_path(
                self.server, self.submodel_identifier, "motor.temperature"
            )


def _external_reference(value: str) -> aas_types.Reference:
    return aas_types.Reference(
        type=aas_types.ReferenceTypes.EXTERNAL_REFERENCE,
        keys=[aas_types.Key(type=aas_types.KeyTypes.GLOBAL_REFERENCE, value=value)],
    )


def _value_submodel(
    submodel_identifier: str,
    id_short: str,
    speed: str = "1",
    temperature: str = "20",
) -> aas_types.Submodel:
    """
    Create a submodel with every kind of submodel element which has a value.

    We leave out the elements without a value, which
    ``test_value_only_omits_the_elements_without_a_value`` tests on its own, and
    the empty collections, which ``test_value_only_of_an_empty_collection`` tests
    on its own. We also
    give a multi-language property only one language, since the language strings
    are a set, and the servers may order them as they like. The boolean is given
    in its canonical form ``true``, since BaSyx Go stores ``1`` as ``true``,
    which is the same value of ``xs:boolean``.
    """
    return aas_types.Submodel(
        id=submodel_identifier,
        id_short=id_short,
        submodel_elements=[
            _property("speed", speed),
            aas_types.Property(
                id_short="flag",
                value_type=aas_types.DataTypeDefXSD.BOOLEAN,
                value="true",
            ),
            aas_types.Property(
                id_short="ratio",
                value_type=aas_types.DataTypeDefXSD.DOUBLE,
                value="1.5",
            ),
            aas_types.MultiLanguageProperty(
                id_short="label",
                value=[aas_types.LangStringTextType(language="en", text="Motor")],
            ),
            aas_types.Range(
                id_short="range",
                value_type=aas_types.DataTypeDefXSD.INT,
                min="1",
                max="5",
            ),
            aas_types.File(
                id_short="manual", content_type="text/plain", value="/manual.txt"
            ),
            aas_types.ReferenceElement(
                id_short="reference", value=_external_reference("urn:example:a")
            ),
            aas_types.RelationshipElement(
                id_short="relationship",
                first=_external_reference("urn:example:a"),
                second=_external_reference("urn:example:b"),
            ),
            aas_types.AnnotatedRelationshipElement(
                id_short="annotated",
                first=_external_reference("urn:example:a"),
                second=_external_reference("urn:example:b"),
                annotations=[
                    aas_types.Property(
                        id_short="note",
                        value_type=aas_types.DataTypeDefXSD.STRING,
                        value="checked",
                    )
                ],
            ),
            aas_types.Entity(
                id_short="entity",
                entity_type=aas_types.EntityType.SELF_MANAGED_ENTITY,
                global_asset_id="urn:example:asset",
                statements=[_property("count", "7")],
            ),
            # NOTE (mristin):
            # Constraint AASd-014 allows either the global asset ID or the specific
            # asset IDs of a self-managed entity, so we test them separately.
            aas_types.Entity(
                id_short="part",
                entity_type=aas_types.EntityType.SELF_MANAGED_ENTITY,
                specific_asset_ids=[
                    aas_types.SpecificAssetID(name="serial", value="42")
                ],
            ),
            aas_types.BasicEventElement(
                id_short="event",
                observed=aas_types.Reference(
                    type=aas_types.ReferenceTypes.MODEL_REFERENCE,
                    keys=[
                        aas_types.Key(
                            type=aas_types.KeyTypes.SUBMODEL, value=submodel_identifier
                        )
                    ],
                ),
                direction=aas_types.Direction.OUTPUT,
                state=aas_types.StateOfEvent.ON,
            ),
            aas_types.SubmodelElementCollection(
                id_short="motor",
                value=[
                    _property("temperature", temperature),
                    aas_types.SubmodelElementCollection(
                        id_short="gearbox", value=[_property("ratio", "3")]
                    ),
                ],
            ),
            aas_types.SubmodelElementList(
                id_short="readings",
                type_value_list_element=aas_types.AASSubmodelElements.PROPERTY,
                value_type_list_element=aas_types.DataTypeDefXSD.INT,
                value=[_property(None, "10"), _property(None, "11")],
            ),
        ],
    )


def _without_children(element: aas_types.SubmodelElement) -> aas_types.SubmodelElement:
    """
    Copy :paramref:`element` without its children, as the modifier Level=Core cuts it.

    The children are the same as in ``_checks.respects_level``.
    """
    result = copy.deepcopy(element)
    if isinstance(
        result, (aas_types.SubmodelElementCollection, aas_types.SubmodelElementList)
    ):
        result.value = None
    elif isinstance(result, aas_types.Entity):
        result.statements = None
    elif isinstance(result, aas_types.AnnotatedRelationshipElement):
        result.annotations = None

    return result


def _core(submodel: aas_types.Submodel) -> aas_types.Submodel:
    """Copy :paramref:`submodel` as the modifier Level=Core gives it."""
    result = copy.deepcopy(submodel)
    result.submodel_elements = [
        _without_children(element)
        for element in submodel.over_submodel_elements_or_empty()
    ]
    return result


class TestValueOnly(unittest.TestCase):
    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE
        )

        self.submodel_identifier = live_tests_common.unique_identifier("sm")
        self.id_short = _unique_id_short()
        self.submodel = _value_submodel(self.submodel_identifier, self.id_short)
        submodel_repository.post_submodel(self.server, self.submodel)
        self.addCleanup(
            submodel_repository.delete_submodel_by_id,
            self.server,
            self.submodel_identifier,
        )

    def test_get_submodel_by_id_value_only(self) -> None:
        got = submodel_repository.get_submodel_by_id_value_only(
            self.server, self.submodel_identifier
        )
        self.assertEqual(_value_only.serialize(self.submodel), got)

    def test_get_all_submodels_value_only_with_id_short(self) -> None:
        page = submodel_repository.get_all_submodels_value_only(
            self.server, id_short=self.id_short
        )
        self.assertEqual(
            [_value_only.serialize(self.submodel)], list(page.over_result_or_empty())
        )

    def test_get_all_submodel_elements_value_only(self) -> None:
        got: Dict[str, object] = {}
        for item in live_tests_common.iterate(
            lambda cursor: submodel_repository.get_all_submodel_elements_value_only(
                self.server, self.submodel_identifier, limit=5, cursor=cursor
            )
        ):
            got.update(item)

        self.assertEqual(_value_only.serialize(self.submodel), got)

    def test_get_submodel_element_by_path_value_only(self) -> None:
        for element in self.submodel.over_submodel_elements_or_empty():
            assert element.id_short is not None
            with self.subTest(id_short=element.id_short):
                got = submodel_repository.get_submodel_element_by_path_value_only(
                    self.server, self.submodel_identifier, element.id_short
                )
                self.assertEqual(_value_only.serialize(element), got)

    def test_get_submodel_element_of_a_list_by_index_value_only(self) -> None:
        got = submodel_repository.get_submodel_element_by_path_value_only(
            self.server, self.submodel_identifier, "readings[1]"
        )
        self.assertEqual(11, got)

    def test_patch_submodel_by_id_value_only(self) -> None:
        patched = _value_submodel(
            self.submodel_identifier, self.id_short, speed="2", temperature="30"
        )
        submodel_repository.patch_submodel_by_id_value_only(
            self.server, self.submodel_identifier, patched
        )

        got = submodel_repository.get_submodel_by_id(
            self.server, self.submodel_identifier
        )
        self.assertEqual(_jsonable(patched), _jsonable(got))

    def test_patch_submodel_element_by_path_value_only(self) -> None:
        submodel_repository.patch_submodel_element_by_path_value_only(
            self.server,
            self.submodel_identifier,
            "motor.temperature",
            _property("temperature", "30"),
        )

        expected = _value_submodel(
            self.submodel_identifier, self.id_short, temperature="30"
        )
        got = submodel_repository.get_submodel_by_id(
            self.server, self.submodel_identifier
        )
        self.assertEqual(_jsonable(expected), _jsonable(got))

    def test_value_only_level_core_of_a_submodel(self) -> None:
        # NOTE (mristin):
        # The annex "SerializationModifier Examples" of Part 2 gives
        # {"RotationSpeed": {}} for a submodel with a single collection.
        got = submodel_repository.get_submodel_by_id_value_only(
            self.server, self.submodel_identifier, level=aas_types.Level.CORE
        )
        self.assertEqual(_value_only.serialize(_core(self.submodel)), got)

    def test_value_only_level_core_of_a_listing(self) -> None:
        page = submodel_repository.get_all_submodels_value_only(
            self.server, id_short=self.id_short, level=aas_types.Level.CORE
        )
        self.assertEqual(
            [_value_only.serialize(_core(self.submodel))],
            list(page.over_result_or_empty()),
        )

    def test_value_only_level_core_of_an_element(self) -> None:
        got = submodel_repository.get_submodel_element_by_path_value_only(
            self.server, self.submodel_identifier, "motor", level=aas_types.Level.CORE
        )
        self.assertEqual({"temperature": 20, "gearbox": {}}, got)

    # NOTE (mristin):
    # We do not test the modifier Level on the listing of the submodel elements,
    # since Part 2 does not say whether the requested hierarchy level is the
    # submodel or the listed elements (see _get_all_submodel_elements of
    # the testing client).

    def test_value_only_omits_the_elements_without_a_value(self) -> None:
        submodel = aas_types.Submodel(
            id=live_tests_common.unique_identifier("sm"),
            submodel_elements=[
                _property("speed", "1"),
                aas_types.Property(
                    id_short="nothing", value_type=aas_types.DataTypeDefXSD.INT
                ),
                aas_types.MultiLanguageProperty(id_short="label"),
                aas_types.ReferenceElement(id_short="reference"),
                aas_types.Range(
                    id_short="range", value_type=aas_types.DataTypeDefXSD.INT, min="1"
                ),
                aas_types.File(id_short="manual", content_type="text/plain"),
            ],
        )
        submodel_repository.post_submodel(self.server, submodel)
        self.addCleanup(
            submodel_repository.delete_submodel_by_id, self.server, submodel.id
        )

        got = submodel_repository.get_submodel_by_id_value_only(
            self.server, submodel.id
        )
        self.assertEqual(
            {
                "speed": 1,
                "range": {"min": 1},
                "manual": {"contentType": "text/plain"},
            },
            got,
        )

    # NOTE (mristin):
    # Part 1 says that "SubmodelElements without a value are not serialized", but
    # does not say whether a collection without children is such an element. Its
    # attribute value is optional, and an empty array is the same as an omitted
    # attribute in the normal JSON serialization, so one can read it as having no
    # value. On the other hand, it is not a data element, and the client gives it
    # as {}, as the annex of Part 2 gives a collection whose children are cut off
    # by the modifier Level set to Core.
    #
    # The client keeps {}, as BaSyx Go does since v1.1.5 (up to v1.1.3, it left
    # out an empty collection with the modifier Level set to Deep).
    def test_value_only_of_an_empty_collection(self) -> None:
        submodel = aas_types.Submodel(
            id=live_tests_common.unique_identifier("sm"),
            submodel_elements=[
                _property("speed", "1"),
                aas_types.SubmodelElementCollection(id_short="empty"),
            ],
        )
        submodel_repository.post_submodel(self.server, submodel)
        self.addCleanup(
            submodel_repository.delete_submodel_by_id, self.server, submodel.id
        )

        got = submodel_repository.get_submodel_by_id_value_only(
            self.server, submodel.id
        )
        self.assertEqual(_value_only.serialize(submodel), got)


#: ID-short paths of all the elements of ``_submodel``
_PATHS: Final[Sequence[str]] = [
    "motor",
    "motor.gearbox",
    "motor.gearbox.ratio",
    "motor.temperature",
    "readings",
    "readings[0]",
    "readings[1]",
    "speed",
]


def _model_reference(
    submodel_identifier: str, *keys: aas_types.Key
) -> aas_types.Reference:
    return aas_types.Reference(
        type=aas_types.ReferenceTypes.MODEL_REFERENCE,
        keys=[
            aas_types.Key(type=aas_types.KeyTypes.SUBMODEL, value=submodel_identifier)
        ]
        + list(keys),
    )


class TestReferenceAndPath(unittest.TestCase):
    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE
        )

        self.submodel_identifier = live_tests_common.unique_identifier("sm")
        self.id_short = _unique_id_short()
        submodel_repository.post_submodel(
            self.server, _submodel(self.submodel_identifier, self.id_short)
        )
        self.addCleanup(
            submodel_repository.delete_submodel_by_id,
            self.server,
            self.submodel_identifier,
        )

    def test_get_all_submodel_elements_reference_in_pages(self) -> None:
        got = list(
            live_tests_common.iterate(
                lambda cursor: submodel_repository.get_all_submodel_elements_reference(
                    self.server, self.submodel_identifier, limit=2, cursor=cursor
                )
            )
        )
        self.assertEqual(
            sorted(
                [
                    ("SubmodelElementCollection", "motor"),
                    ("SubmodelElementList", "readings"),
                    ("Property", "speed"),
                ]
            ),
            sorted(
                (reference.keys[1].type.value, reference.keys[1].value)
                for reference in got
            ),
        )

    def test_get_submodel_element_by_path_reference(self) -> None:
        got = submodel_repository.get_submodel_element_by_path_reference(
            self.server, self.submodel_identifier, "motor.gearbox.ratio"
        )
        expected = _model_reference(
            self.submodel_identifier,
            aas_types.Key(
                type=aas_types.KeyTypes.SUBMODEL_ELEMENT_COLLECTION, value="motor"
            ),
            aas_types.Key(
                type=aas_types.KeyTypes.SUBMODEL_ELEMENT_COLLECTION, value="gearbox"
            ),
            aas_types.Key(type=aas_types.KeyTypes.PROPERTY, value="ratio"),
        )
        self.assertEqual(_jsonable(expected), _jsonable(got))

    def test_get_reference_to_an_item_of_a_list(self) -> None:
        # NOTE (mristin):
        # Part 1 gives the example "(SubmodelElementList)Documents,
        # (SubmodelElementCollection)0, ..." of a valid model reference.
        got = submodel_repository.get_submodel_element_by_path_reference(
            self.server, self.submodel_identifier, "readings[1]"
        )
        expected = _model_reference(
            self.submodel_identifier,
            aas_types.Key(
                type=aas_types.KeyTypes.SUBMODEL_ELEMENT_LIST, value="readings"
            ),
            aas_types.Key(type=aas_types.KeyTypes.PROPERTY, value="1"),
        )
        self.assertEqual(_jsonable(expected), _jsonable(got))

    def test_get_submodel_by_id_path(self) -> None:
        got = submodel_repository.get_submodel_by_id_path(
            self.server, self.submodel_identifier
        )
        self.assertEqual(_PATHS, sorted(got))

    def test_get_submodel_by_id_path_with_level_core(self) -> None:
        got = submodel_repository.get_submodel_by_id_path(
            self.server, self.submodel_identifier, level=aas_types.Level.CORE
        )
        self.assertEqual(["motor", "readings", "speed"], sorted(got))

    def test_get_all_submodels_path_with_id_short(self) -> None:
        page = submodel_repository.get_all_submodels_path(
            self.server, id_short=self.id_short
        )
        self.assertEqual(_PATHS, sorted(page.over_result_or_empty()))

    def test_get_all_submodel_elements_path_in_pages(self) -> None:
        got = list(
            live_tests_common.iterate(
                lambda cursor: submodel_repository.get_all_submodel_elements_path(
                    self.server, self.submodel_identifier, limit=3, cursor=cursor
                )
            )
        )
        self.assertEqual(_PATHS, sorted(got))

    def test_get_submodel_element_by_path_path(self) -> None:
        got = submodel_repository.get_submodel_element_by_path_path(
            self.server, self.submodel_identifier, "motor"
        )
        self.assertEqual(
            [path for path in _PATHS if path.startswith("motor")], sorted(got)
        )

    def test_get_submodel_element_by_path_path_with_level_core(self) -> None:
        # NOTE (mristin):
        # The annex "SerializationModifier Examples" of Part 2 gives
        # ["RotationSpeed", "RotationSpeed.MaxRotationSpeed"] for a collection.
        got = submodel_repository.get_submodel_element_by_path_path(
            self.server,
            self.submodel_identifier,
            "motor",
            level=aas_types.Level.CORE,
        )
        self.assertEqual(["motor", "motor.gearbox", "motor.temperature"], sorted(got))

    def test_missing_element_is_not_found(self) -> None:
        with self.assertRaises(errors.NotFound):
            submodel_repository.get_submodel_element_by_path_reference(
                self.server, self.submodel_identifier, "nothing"
            )

        with self.assertRaises(errors.NotFound):
            submodel_repository.get_submodel_element_by_path_path(
                self.server, self.submodel_identifier, "nothing"
            )


class TestFiles(unittest.TestCase):
    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE
        )

        self.submodel_identifier = live_tests_common.unique_identifier("sm")
        submodel_repository.post_submodel(
            self.server,
            aas_types.Submodel(
                id=self.submodel_identifier,
                submodel_elements=[
                    aas_types.File(id_short="manual", content_type="text/plain"),
                    _property("speed", "1"),
                ],
            ),
        )
        self.addCleanup(
            submodel_repository.delete_submodel_by_id,
            self.server,
            self.submodel_identifier,
        )

    def _download(self, id_short_path: str = "manual") -> bytes:
        with submodel_repository.get_file_by_path(
            self.server, self.submodel_identifier, id_short_path
        ) as download:
            return b"".join(download.iter_chunks())

    def test_upload_and_download_bytes(self) -> None:
        submodel_repository.put_file_by_path(
            self.server,
            self.submodel_identifier,
            "manual",
            b"%PDF-1.4 manual",
            file_name="manual.pdf",
            content_type="application/pdf",
        )

        with submodel_repository.get_file_by_path(
            self.server, self.submodel_identifier, "manual"
        ) as download:
            self.assertEqual("application/pdf", download.content_type)
            self.assertEqual("manual.pdf", download.file_name)
            destination = io.BytesIO()
            download.write_to(destination)

        self.assertEqual(b"%PDF-1.4 manual", destination.getvalue())

        element = submodel_repository.get_submodel_element_by_path(
            self.server, self.submodel_identifier, "manual"
        )
        assert isinstance(element, aas_types.File)
        self.assertIsNotNone(element.value)

    def test_upload_a_file_larger_than_a_chunk(self) -> None:
        content = bytes(range(256)) * (3 * 64 * 1024 // 256 + 7)
        with tempfile.TemporaryFile() as fid:
            fid.write(content)
            fid.seek(0)
            submodel_repository.put_file_by_path(
                self.server,
                self.submodel_identifier,
                "manual",
                fid,
                file_name="large.bin",
            )

        self.assertEqual(content, self._download())

    def test_copy_through_a_spooled_temporary_file(self) -> None:
        submodel_repository.put_file_by_path(
            self.server,
            self.submodel_identifier,
            "manual",
            b"original",
            file_name="original.txt",
        )

        with tempfile.SpooledTemporaryFile(max_size=4) as buffer:
            with submodel_repository.get_file_by_path(
                self.server, self.submodel_identifier, "manual"
            ) as download:
                download.write_to(buffer)

            buffer.seek(0)
            submodel_repository.put_file_by_path(
                self.server,
                self.submodel_identifier,
                "manual",
                buffer,
                file_name="copy.txt",
            )

        self.assertEqual(b"original", self._download())

    def test_file_name_with_non_ascii_characters(self) -> None:
        submodel_repository.put_file_by_path(
            self.server,
            self.submodel_identifier,
            "manual",
            b"content",
            file_name="résumé 1.txt",
            content_type="text/plain",
        )

        with submodel_repository.get_file_by_path(
            self.server, self.submodel_identifier, "manual"
        ) as download:
            self.assertEqual("résumé 1.txt", download.file_name)

    def test_upload_without_a_file_name(self) -> None:
        submodel_repository.put_file_by_path(
            self.server, self.submodel_identifier, "manual", b"content"
        )
        self.assertEqual(b"content", self._download())

    def test_delete_file_by_path(self) -> None:
        submodel_repository.put_file_by_path(
            self.server,
            self.submodel_identifier,
            "manual",
            b"content",
            file_name="content.txt",
        )
        submodel_repository.delete_file_by_path(
            self.server, self.submodel_identifier, "manual"
        )

        element = submodel_repository.get_submodel_element_by_path(
            self.server, self.submodel_identifier, "manual"
        )
        assert isinstance(element, aas_types.File)
        self.assertIsNone(element.value)

        with self.assertRaises(errors.NotFound):
            self._download()

    def test_element_which_is_not_a_file(self) -> None:
        with self.assertRaises(errors.MethodNotAllowed):
            self._download("speed")

        with self.assertRaises(errors.MethodNotAllowed):
            submodel_repository.put_file_by_path(
                self.server, self.submodel_identifier, "speed", b"content"
            )


#: Where the operations are delegated to; see ``docker/docker-compose.yml``
_OPERATION_DELEGATE_URL: Final[str] = "http://127.0.0.1:8081"


def _count(
    value: Optional[str] = None, id_short: str = "count"
) -> aas_types.OperationVariable:
    return aas_types.OperationVariable(
        value=aas_types.Property(
            id_short=id_short, value_type=aas_types.DataTypeDefXSD.INT, value=value
        )
    )


def _delegated_operation(behavior: str) -> aas_types.Operation:
    """
    Build an operation which the repository delegates to :paramref:`behavior`.

    See ``docker/operation_delegate.py`` for the behaviors.
    """
    return aas_types.Operation(
        id_short=behavior,
        qualifiers=[
            aas_types.Qualifier(
                type="invocationDelegation",
                value_type=aas_types.DataTypeDefXSD.STRING,
                value=f"{_OPERATION_DELEGATE_URL}/{behavior}",
            )
        ],
        input_variables=[_count()],
        # NOTE (mristin):
        # The delegate gives the argument "count" back as "countOut".
        output_variables=[_count(id_short="countOut")],
    )


class TestInvocation(unittest.TestCase):
    #: How long we wait at most for an asynchronous invocation to finish
    _DEADLINE_SECONDS = 15.0

    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE
        )

        self.submodel_identifier = live_tests_common.unique_identifier("sm")
        submodel_repository.post_submodel(
            self.server,
            aas_types.Submodel(
                id=self.submodel_identifier,
                submodel_elements=[
                    *(
                        _delegated_operation(behavior)
                        for behavior in ("echo", "slow", "failed", "broken")
                    ),
                    _property("speed", "1"),
                ],
            ),
        )
        self.addCleanup(
            submodel_repository.delete_submodel_by_id,
            self.server,
            self.submodel_identifier,
        )

    def _wait(
        self, id_short_path: str, handle_id: str
    ) -> aas_types.BaseOperationResult:
        """Poll the status of the invocation until it is finished."""
        deadline = time.monotonic() + self._DEADLINE_SECONDS
        while True:
            status = submodel_repository.get_operation_async_status(
                self.server, self.submodel_identifier, id_short_path, handle_id
            )
            if _checks.is_finished(status.execution_state):
                return status

            if time.monotonic() > deadline:
                self.fail(f"The invocation of {id_short_path} did not finish in time")
            time.sleep(0.2)

    def _output_values(self, result: aas_types.OperationResult) -> List[Optional[str]]:
        values = []  # type: List[Optional[str]]
        for variable in result.over_output_arguments_or_empty():
            assert isinstance(variable.value, aas_types.Property)
            values.append(variable.value.value)
        return values

    def test_invoke(self) -> None:
        result = submodel_repository.invoke_operation(
            self.server,
            self.submodel_identifier,
            "echo",
            aas_types.OperationRequest(
                input_arguments=[_count("5")], client_timeout_duration="PT10S"
            ),
        )
        self.assertEqual(aas_types.ExecutionState.COMPLETED, result.execution_state)
        self.assertTrue(result.success)
        self.assertEqual(["5"], self._output_values(result))

    def test_invoke_value_only(self) -> None:
        result = submodel_repository.invoke_operation_value_only(
            self.server,
            self.submodel_identifier,
            "echo",
            aas_types.OperationRequestValueOnly(input_arguments={"count": 5}),
        )
        self.assertEqual(aas_types.ExecutionState.COMPLETED, result.execution_state)
        self.assertEqual({"countOut": 5.0}, result.output_arguments)

    def test_invoke_an_operation_which_fails(self) -> None:
        result = submodel_repository.invoke_operation(
            self.server,
            self.submodel_identifier,
            "failed",
            aas_types.OperationRequest(input_arguments=[_count("5")]),
        )
        self.assertEqual(aas_types.ExecutionState.FAILED, result.execution_state)
        self.assertFalse(result.success)
        self.assertEqual(
            ["The operation failed."],
            [message.text for message in result.over_messages_or_empty()],
        )

    def test_invoke_an_element_which_is_not_an_operation(self) -> None:
        with self.assertRaises(errors.MethodNotAllowed):
            submodel_repository.invoke_operation(
                self.server,
                self.submodel_identifier,
                "speed",
                aas_types.OperationRequest(),
            )

    def test_invoke_async(self) -> None:
        handle = submodel_repository.invoke_operation_async(
            self.server,
            self.submodel_identifier,
            "slow",
            aas_types.OperationRequestAsync(
                client_timeout_duration="PT10S", input_arguments=[_count("5")]
            ),
        )

        # NOTE (mristin):
        # The delegate takes a while for "slow", so the invocation still runs.
        status = submodel_repository.get_operation_async_status(
            self.server, self.submodel_identifier, "slow", handle.handle_id
        )
        self.assertEqual(aas_types.ExecutionState.RUNNING, status.execution_state)

        status = self._wait("slow", handle.handle_id)
        self.assertEqual(aas_types.ExecutionState.COMPLETED, status.execution_state)

        result = submodel_repository.get_operation_async_result(
            self.server, self.submodel_identifier, "slow", handle.handle_id
        )
        self.assertEqual(aas_types.ExecutionState.COMPLETED, result.execution_state)
        self.assertEqual(["5"], self._output_values(result))

        result_value_only = submodel_repository.get_operation_async_result_value_only(
            self.server, self.submodel_identifier, "slow", handle.handle_id
        )
        self.assertEqual({"countOut": 5.0}, result_value_only.output_arguments)

    def test_invoke_async_value_only(self) -> None:
        handle = submodel_repository.invoke_operation_async_value_only(
            self.server,
            self.submodel_identifier,
            "echo",
            aas_types.OperationRequestAsyncValueOnly(
                client_timeout_duration="PT10S", input_arguments={"count": 7}
            ),
        )
        self._wait("echo", handle.handle_id)

        result = submodel_repository.get_operation_async_result_value_only(
            self.server, self.submodel_identifier, "echo", handle.handle_id
        )
        self.assertEqual(aas_types.ExecutionState.COMPLETED, result.execution_state)
        self.assertEqual({"countOut": 7.0}, result.output_arguments)

    def test_invoke_async_an_operation_which_fails(self) -> None:
        handle = submodel_repository.invoke_operation_async(
            self.server,
            self.submodel_identifier,
            "failed",
            aas_types.OperationRequestAsync(client_timeout_duration="PT10S"),
        )
        status = self._wait("failed", handle.handle_id)
        self.assertEqual(aas_types.ExecutionState.FAILED, status.execution_state)

        result = submodel_repository.get_operation_async_result(
            self.server, self.submodel_identifier, "failed", handle.handle_id
        )
        self.assertEqual(aas_types.ExecutionState.FAILED, result.execution_state)
        self.assertFalse(result.success)

    # NOTE (mristin):
    # Part 2 V3.2, section "Asynchronous Invocation of the SubmodelElement
    # Operation": if the server perceives an error during the processing, it "must
    # still provide the OperationResult object with status code 200" with
    # the execution state "Failed".
    def test_invoke_async_when_the_service_breaks(self) -> None:
        handle = submodel_repository.invoke_operation_async(
            self.server,
            self.submodel_identifier,
            "broken",
            aas_types.OperationRequestAsync(client_timeout_duration="PT10S"),
        )
        self._wait("broken", handle.handle_id)

        result = submodel_repository.get_operation_async_result(
            self.server, self.submodel_identifier, "broken", handle.handle_id
        )
        self.assertEqual(aas_types.ExecutionState.FAILED, result.execution_state)

    # NOTE (mristin):
    # Same as above, but for the timeout: the result has the execution state
    # "Timeout" or "Failed".
    def test_invoke_async_which_times_out(self) -> None:
        handle = submodel_repository.invoke_operation_async(
            self.server,
            self.submodel_identifier,
            "slow",
            aas_types.OperationRequestAsync(client_timeout_duration="PT0.5S"),
        )
        self._wait("slow", handle.handle_id)

        result = submodel_repository.get_operation_async_result(
            self.server, self.submodel_identifier, "slow", handle.handle_id
        )
        self.assertIn(
            result.execution_state,
            (aas_types.ExecutionState.TIMEOUT, aas_types.ExecutionState.FAILED),
        )

    def test_status_of_an_unknown_handle(self) -> None:
        with self.assertRaises(errors.NotFound):
            submodel_repository.get_operation_async_status(
                self.server, self.submodel_identifier, "echo", "unknown-handle"
            )


def _payload_of(jws: str) -> Any:
    """Decode the payload of :paramref:`jws` without verifying the signature."""
    segment = jws.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))


def _now_between_changes() -> datetime.datetime:
    """
    Give the current time, with a margin to the changes before and after it.

    NOTE (mristin):
    We compare the time of the test machine with the times which the server
    records, so the clocks must agree within the margin. That holds for the servers
    in Docker on the same machine.
    """
    time.sleep(0.5)
    now = datetime.datetime.now(tz=datetime.timezone.utc)
    time.sleep(0.5)
    return now


@live_tests_common.since_version(3, 2, "$history and $signed of the submodels")
class TestHistoryAndSigned(unittest.TestCase):
    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE
        )
        self.submodel_identifier = live_tests_common.unique_identifier("sm")

    def _submodel(self, speed: str) -> aas_types.Submodel:
        return aas_types.Submodel(
            id=self.submodel_identifier,
            id_short="motor",
            submodel_elements=[_property("speed", speed)],
        )

    def _post(self, speed: str) -> None:
        submodel_repository.post_submodel(self.server, self._submodel(speed))
        self.addCleanup(self._delete_if_exists)

    def _delete_if_exists(self) -> None:
        with contextlib.suppress(errors.NotFound):
            submodel_repository.delete_submodel_by_id(
                self.server, self.submodel_identifier
            )

    def _speed_at(self, date: Optional[datetime.datetime]) -> Optional[str]:
        version = submodel_repository.get_submodel_version_by_id_and_date(
            self.server, self.submodel_identifier, date=date
        )
        (speed,) = version.over_submodel_elements_or_empty()
        assert isinstance(speed, aas_types.Property)
        return speed.value

    def test_versions_by_date(self) -> None:
        self._post("1")
        first = _now_between_changes()

        submodel_repository.put_submodel_by_id(
            self.server, self.submodel_identifier, self._submodel("2")
        )
        second = _now_between_changes()

        self.assertEqual("1", self._speed_at(first))
        self.assertEqual("2", self._speed_at(second))

    def test_version_in_another_time_zone(self) -> None:
        self._post("1")
        first = _now_between_changes()

        self.assertEqual(
            "1",
            self._speed_at(
                first.astimezone(datetime.timezone(datetime.timedelta(hours=5)))
            ),
        )

    def test_version_before_the_creation(self) -> None:
        self._post("1")
        with self.assertRaises(errors.NotFound):
            self._speed_at(datetime.datetime(2000, 1, 1, tzinfo=datetime.timezone.utc))

    # NOTE (mristin):
    # Part 2 V3.2 says of GetSubmodelVersionByIdAndDate: "If no date is provided,
    # the latest version is returned", and the OpenAPI makes the parameter date
    # optional.
    def test_latest_version_without_a_date(self) -> None:
        self._post("1")
        submodel_repository.put_submodel_by_id(
            self.server, self.submodel_identifier, self._submodel("2")
        )
        self.assertEqual("2", self._speed_at(None))

    def test_signed(self) -> None:
        self._post("1")
        jws = submodel_repository.get_submodel_by_id_signed(
            self.server, self.submodel_identifier
        )

        # NOTE (mristin):
        # The testing client already checks the header and the payload; we check
        # in addition that the payload is exactly the stored submodel.
        self.assertEqual(
            aas_jsonization.to_jsonable(self._submodel("1")), _payload_of(jws)
        )

    def test_signed_of_an_unknown_submodel(self) -> None:
        with self.assertRaises(errors.NotFound):
            submodel_repository.get_submodel_by_id_signed(
                self.server, live_tests_common.unique_identifier("sm")
            )


_CREATED_AT: Final[str] = "2026-01-01T00:00:00Z"

_UPDATED_LATER_AT: Final[str] = "2026-06-01T00:00:00Z"


def _utc(year: int, month: int = 1) -> datetime.datetime:
    return datetime.datetime(year, month, 1, tzinfo=datetime.timezone.utc)


@live_tests_common.since_version(3, 2, "$recent-changes of the submodels")
class TestRecentChanges(unittest.TestCase):
    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE
        )
        self.id_short = _unique_id_short()

    # NOTE (mristin):
    # Part 1 defines createdAt and updatedAt of the administrative information as
    # data of the model, and Part 2 does not say whether a server records them
    # itself. According to the maintainers of BaSyx Go, the API task force decided
    # that they are the data of the users, which a generic server does not set
    # (see https://github.com/eclipse-basyx/basyx-go-components/issues/821).
    # The filters createdFrom and updatedFrom, and $recent-changes, therefore leave
    # out the identifiables without them. We set them to the dates in the past, so
    # that the clocks of the server and the tests need not agree.
    def _post(
        self,
        updated_at: str = _CREATED_AT,
        semantic_id: Optional[aas_types.Reference] = None,
    ) -> str:
        submodel_identifier = live_tests_common.unique_identifier("sm")
        submodel_repository.post_submodel(
            self.server,
            aas_types.Submodel(
                id=submodel_identifier,
                id_short=self.id_short,
                semantic_id=semantic_id,
                administration=aas_types.AdministrativeInformation(
                    created_at=_CREATED_AT, updated_at=updated_at
                ),
            ),
        )
        self.addCleanup(
            submodel_repository.delete_submodel_by_id, self.server, submodel_identifier
        )
        return submodel_identifier

    def _identifiers(
        self,
        created_from: Optional[datetime.datetime] = None,
        updated_from: Optional[datetime.datetime] = None,
    ) -> List[str]:
        page = submodel_repository.get_all_submodels_recent_changes(
            self.server,
            id_short=self.id_short,
            created_from=created_from,
            updated_from=updated_from,
        )
        return sorted(change.id for change in page.over_result_or_empty())

    def test_change_gives_the_times(self) -> None:
        submodel_identifier = self._post(updated_at=_UPDATED_LATER_AT)

        page = submodel_repository.get_all_submodels_recent_changes(
            self.server, id_short=self.id_short
        )
        (change,) = page.over_result_or_empty()
        self.assertEqual(submodel_identifier, change.id)
        self.assertEqual(
            _checks.parse_date_time_utc(_CREATED_AT),
            _checks.parse_date_time_utc(change.created_at),
        )
        self.assertEqual(
            _checks.parse_date_time_utc(_UPDATED_LATER_AT),
            _checks.parse_date_time_utc(change.updated_at),
        )

    def test_filter_by_dates(self) -> None:
        unchanged = self._post()
        updated = self._post(updated_at=_UPDATED_LATER_AT)

        self.assertEqual(
            sorted([unchanged, updated]), self._identifiers(created_from=_utc(2000))
        )
        self.assertEqual([], self._identifiers(created_from=_utc(2100)))
        self.assertEqual([updated], self._identifiers(updated_from=_utc(2026, 3)))

    def test_created_from_or_updated_from(self) -> None:
        self._post()
        updated = self._post(updated_at=_UPDATED_LATER_AT)

        # NOTE (mristin):
        # Nothing was created after 2100, but one was updated after March 2026.
        self.assertEqual(
            [updated],
            self._identifiers(created_from=_utc(2100), updated_from=_utc(2026, 3)),
        )

    def test_filter_by_semantic_id(self) -> None:
        semantic_id = _semantic_id(live_tests_common.unique_identifier("semantic"))
        with_semantic_id = self._post(semantic_id=semantic_id)
        self._post()

        page = submodel_repository.get_all_submodels_recent_changes(
            self.server, semantic_id=semantic_id
        )
        self.assertEqual(
            [with_semantic_id], [change.id for change in page.over_result_or_empty()]
        )

    def test_pagination(self) -> None:
        submodel_identifiers = sorted(self._post() for _ in range(3))

        got = [
            change.id
            for change in live_tests_common.iterate(
                lambda cursor: submodel_repository.get_all_submodels_recent_changes(
                    self.server, id_short=self.id_short, limit=1, cursor=cursor
                )
            )
        ]
        self.assertEqual(submodel_identifiers, sorted(got))


if __name__ == "__main__":
    unittest.main()


def _id_short_is(id_short: str) -> aas_types.EqualComparison:
    return aas_types.EqualComparison(
        eq=(
            aas_types.FieldOperand(field="$sm#idShort"),
            aas_types.StringLiteral(str_val=id_short),
        )
    )


class TestQuery(unittest.TestCase):
    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE
        )
        self.id_short = _unique_id_short()

    def _post(self, submodel: aas_types.Submodel) -> str:
        submodel_repository.post_submodel(self.server, submodel)
        self.addCleanup(
            submodel_repository.delete_submodel_by_id, self.server, submodel.id
        )
        return submodel.id

    def _post_with_elements(self, id_short: Optional[str] = None) -> str:
        return self._post(
            _submodel(
                live_tests_common.unique_identifier("sm"),
                id_short=id_short if id_short is not None else self.id_short,
            )
        )

    def _ids(self, condition: aas_types.LogicalExpression) -> List[str]:
        page = submodel_repository.query_submodel_ids(
            self.server,
            aas_types.Query(select=aas_types.QuerySelect.ID, condition=condition),
        )
        return sorted(page.over_result_or_empty())

    def test_query_by_id_short(self) -> None:
        submodel_identifier = live_tests_common.unique_identifier("sm")
        submodel = _submodel(submodel_identifier, id_short=self.id_short)
        self._post(submodel)
        self._post_with_elements(id_short=_unique_id_short())

        page = submodel_repository.query_submodels(
            self.server, aas_types.Query(condition=_id_short_is(self.id_short))
        )
        self.assertEqual(
            [_jsonable(submodel)],
            [_jsonable(got) for got in page.over_result_or_empty()],
        )

    def test_query_by_value(self) -> None:
        submodel_identifier = self._post_with_elements()

        def speed_is(value: int) -> aas_types.LogicalExpression:
            return aas_types.AndExpression(
                and_operands=[
                    _id_short_is(self.id_short),
                    aas_types.EqualComparison(
                        eq=(
                            aas_types.FieldOperand(field="$sme.speed#value"),
                            aas_types.NumberLiteral(num_val=value),
                        )
                    ),
                ]
            )

        self.assertEqual([submodel_identifier], self._ids(speed_is(1)))
        self.assertEqual([], self._ids(speed_is(2)))

    def test_query_ids(self) -> None:
        submodel_identifiers = sorted(self._post_with_elements() for _ in range(2))
        self.assertEqual(submodel_identifiers, self._ids(_id_short_is(self.id_short)))

    def test_pagination(self) -> None:
        submodel_identifiers = sorted(self._post_with_elements() for _ in range(3))

        query = aas_types.Query(condition=_id_short_is(self.id_short))
        got = sorted(
            submodel.id
            for submodel in live_tests_common.iterate(
                lambda cursor: submodel_repository.query_submodels(
                    self.server, query, limit=1, cursor=cursor
                )
            )
        )
        self.assertEqual(submodel_identifiers, got)

        ids_query = aas_types.Query(
            select=aas_types.QuerySelect.ID, condition=_id_short_is(self.id_short)
        )
        got_ids = sorted(
            live_tests_common.iterate(
                lambda cursor: submodel_repository.query_submodel_ids(
                    self.server, ids_query, limit=1, cursor=cursor
                )
            )
        )
        self.assertEqual(submodel_identifiers, got_ids)

    def test_filters(self) -> None:
        self._post_with_elements()

        page = submodel_repository.query_submodels(
            self.server,
            aas_types.Query(
                condition=_id_short_is(self.id_short),
                filters=[
                    aas_types.QueryFilter(
                        fragment="$sme.speed",
                        condition=aas_types.BooleanLiteral(boolean=False),
                    )
                ],
            ),
        )
        (submodel,) = page.over_result_or_empty()
        self.assertEqual(
            ["motor", "readings"],
            sorted(
                str(element.id_short)
                for element in submodel.over_submodel_elements_or_empty()
            ),
        )

    def test_query_submodel_without_elements(self) -> None:
        self._post(
            aas_types.Submodel(
                id=live_tests_common.unique_identifier("sm"), id_short=self.id_short
            )
        )
        submodel_repository.query_submodels(
            self.server, aas_types.Query(condition=_id_short_is(self.id_short))
        )

    def test_get_all_submodels_without_elements(self) -> None:
        self._post(
            aas_types.Submodel(
                id=live_tests_common.unique_identifier("sm"), id_short=self.id_short
            )
        )
        submodel_repository.get_all_submodels(self.server, id_short=self.id_short)


def _field(field: str) -> aas_types.FieldOperand:
    return aas_types.FieldOperand(field=field)


def _num(value: float) -> aas_types.NumberLiteral:
    return aas_types.NumberLiteral(num_val=value)


def _str(value: str) -> aas_types.StringLiteral:
    return aas_types.StringLiteral(str_val=value)


class TestQueryOperators(unittest.TestCase):
    """Check each operator of the query language on a submodel with known values."""

    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE
        )
        self.id_short = _unique_id_short()
        self.semantic_id_value = live_tests_common.unique_identifier("semantic")
        self.submodel_identifier = live_tests_common.unique_identifier("sm")
        submodel_repository.post_submodel(
            self.server,
            _submodel(
                self.submodel_identifier,
                id_short=self.id_short,
                semantic_id=_semantic_id(self.semantic_id_value),
            ),
        )
        self.addCleanup(
            submodel_repository.delete_submodel_by_id,
            self.server,
            self.submodel_identifier,
        )

    def _matches(self, condition: aas_types.LogicalExpression) -> bool:
        """Check whether our submodel matches :paramref:`condition`."""
        page = submodel_repository.query_submodel_ids(
            self.server,
            aas_types.Query(
                select=aas_types.QuerySelect.ID,
                condition=aas_types.AndExpression(
                    and_operands=[_id_short_is(self.id_short), condition]
                ),
            ),
        )
        got = list(page.over_result_or_empty())
        self.assertIn(got, ([], [self.submodel_identifier]))
        return len(got) == 1

    def _check(
        self,
        cases: Sequence[Tuple[str, aas_types.LogicalExpression, bool]],
    ) -> None:
        for name, condition, expected in cases:
            with self.subTest(case=name):
                self.assertEqual(expected, self._matches(condition))

    def test_comparisons_of_numbers(self) -> None:
        speed = _field("$sme.speed#value")
        self._check(
            [
                ("eq", aas_types.EqualComparison(eq=(speed, _num(1))), True),
                ("eq other", aas_types.EqualComparison(eq=(speed, _num(2))), False),
                ("ne", aas_types.NotEqualComparison(ne=(speed, _num(2))), True),
                ("ne same", aas_types.NotEqualComparison(ne=(speed, _num(1))), False),
                ("gt", aas_types.GreaterThanComparison(gt=(speed, _num(0))), True),
                (
                    "gt same",
                    aas_types.GreaterThanComparison(gt=(speed, _num(1))),
                    False,
                ),
                (
                    "ge same",
                    aas_types.GreaterThanOrEqualComparison(ge=(speed, _num(1))),
                    True,
                ),
                ("lt", aas_types.LessThanComparison(lt=(speed, _num(1.5))), True),
                (
                    "le below",
                    aas_types.LessThanOrEqualComparison(le=(speed, _num(0))),
                    False,
                ),
                (
                    "literal on the left",
                    aas_types.LessThanComparison(lt=(_num(0), speed)),
                    True,
                ),
                (
                    "nested element",
                    aas_types.EqualComparison(
                        eq=(_field("$sme.motor.temperature#value"), _num(20))
                    ),
                    True,
                ),
                (
                    "deeply nested element",
                    aas_types.EqualComparison(
                        eq=(_field("$sme.motor.gearbox.ratio#value"), _num(3))
                    ),
                    True,
                ),
                (
                    "missing element",
                    aas_types.EqualComparison(
                        eq=(_field("$sme.nonexisting#value"), _num(1))
                    ),
                    False,
                ),
            ]
        )

    def test_comparisons_of_strings(self) -> None:
        id_short = _field("$sm#idShort")
        prefix, suffix = self.id_short[:12], self.id_short[-8:]
        self._check(
            [
                (
                    "contains",
                    aas_types.ContainsComparison(contains=(id_short, _str(suffix[:4]))),
                    True,
                ),
                (
                    "contains not",
                    aas_types.ContainsComparison(contains=(id_short, _str("zzz"))),
                    False,
                ),
                (
                    "starts-with",
                    aas_types.StartsWithComparison(
                        starts_with=(id_short, _str(prefix))
                    ),
                    True,
                ),
                (
                    "starts-with the suffix",
                    aas_types.StartsWithComparison(
                        starts_with=(id_short, _str(suffix))
                    ),
                    False,
                ),
                (
                    "ends-with",
                    aas_types.EndsWithComparison(ends_with=(id_short, _str(suffix))),
                    True,
                ),
                (
                    "regex",
                    aas_types.RegexComparison(
                        regex=(id_short, _str("^submodel_[0-9a-f]+$"))
                    ),
                    True,
                ),
                (
                    "regex not",
                    aas_types.RegexComparison(regex=(id_short, _str("^[0-9]+$"))),
                    False,
                ),
                (
                    "identifier",
                    aas_types.EqualComparison(
                        eq=(_field("$sm#id"), _str(self.submodel_identifier))
                    ),
                    True,
                ),
                (
                    "keys of the semantic ID",
                    aas_types.EqualComparison(
                        eq=(
                            _field("$sm#semanticId.keys[].value"),
                            _str(self.semantic_id_value),
                        )
                    ),
                    True,
                ),
                (
                    "first key of the semantic ID",
                    aas_types.EqualComparison(
                        eq=(
                            _field("$sm#semanticId.keys[0].value"),
                            _str(self.semantic_id_value),
                        )
                    ),
                    True,
                ),
                (
                    "semantic ID as a whole",
                    aas_types.EqualComparison(
                        eq=(_field("$sm#semanticId"), _str(self.semantic_id_value))
                    ),
                    True,
                ),
            ]
        )

    def test_casts(self) -> None:
        speed = _field("$sme.speed#value")
        self._check(
            [
                (
                    "number cast of a string",
                    aas_types.EqualComparison(
                        eq=(speed, aas_types.NumberCast(num_cast=_str("1")))
                    ),
                    True,
                ),
                (
                    "string cast of the value",
                    aas_types.EqualComparison(
                        eq=(aas_types.StringCast(str_cast=speed), _str("1"))
                    ),
                    True,
                ),
                (
                    "failed cast excludes",
                    aas_types.EqualComparison(
                        eq=(speed, aas_types.NumberCast(num_cast=_str("abc")))
                    ),
                    False,
                ),
            ]
        )

    def test_logical_expressions(self) -> None:
        speed_is_1 = aas_types.EqualComparison(eq=(_field("$sme.speed#value"), _num(1)))
        speed_is_2 = aas_types.EqualComparison(eq=(_field("$sme.speed#value"), _num(2)))
        self._check(
            [
                ("true", aas_types.BooleanLiteral(boolean=True), True),
                ("false", aas_types.BooleanLiteral(boolean=False), False),
                (
                    "or",
                    aas_types.OrExpression(or_operands=[speed_is_2, speed_is_1]),
                    True,
                ),
                (
                    "or of false",
                    aas_types.OrExpression(or_operands=[speed_is_2, speed_is_2]),
                    False,
                ),
                (
                    "and",
                    aas_types.AndExpression(and_operands=[speed_is_1, speed_is_2]),
                    False,
                ),
                ("not", aas_types.NotExpression(not_operand=speed_is_2), True),
                (
                    "not of not",
                    aas_types.NotExpression(
                        not_operand=aas_types.NotExpression(not_operand=speed_is_1)
                    ),
                    True,
                ),
            ]
        )

    def test_match_over_lists(self) -> None:
        def reading_is(value: float) -> aas_types.EqualComparison:
            return aas_types.EqualComparison(
                eq=(_field("$sme.readings[]#value"), _num(value))
            )

        self._check(
            [
                ("any item", reading_is(11), True),
                ("no item", reading_is(12), False),
                (
                    "item by index",
                    aas_types.EqualComparison(
                        eq=(_field("$sme.readings[1]#value"), _num(11))
                    ),
                    True,
                ),
                (
                    "item by the wrong index",
                    aas_types.EqualComparison(
                        eq=(_field("$sme.readings[0]#value"), _num(11))
                    ),
                    False,
                ),
                (
                    "match of one item",
                    aas_types.MatchClause(match_operands=[reading_is(10)]),
                    True,
                ),
                (
                    "match needs the same item",
                    aas_types.MatchClause(
                        match_operands=[reading_is(10), reading_is(11)]
                    ),
                    False,
                ),
            ]
        )


class TestQueryFilters(unittest.TestCase):
    """Check the filters on a submodel with a list ``readings`` of 10 and 11."""

    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE
        )
        self.id_short = _unique_id_short()
        self.submodel_identifier = live_tests_common.unique_identifier("sm")
        submodel_repository.post_submodel(
            self.server, _submodel(self.submodel_identifier, id_short=self.id_short)
        )
        self.addCleanup(
            submodel_repository.delete_submodel_by_id,
            self.server,
            self.submodel_identifier,
        )

    def _filtered(
        self, fragment: str, condition: aas_types.LogicalExpression
    ) -> aas_types.Submodel:
        page = submodel_repository.query_submodels(
            self.server,
            aas_types.Query(
                condition=_id_short_is(self.id_short),
                filters=[aas_types.QueryFilter(fragment=fragment, condition=condition)],
            ),
        )
        (submodel,) = page.over_result_or_empty()
        return submodel

    @staticmethod
    def _reading_is(value: float) -> aas_types.EqualComparison:
        return aas_types.EqualComparison(
            eq=(_field("$sme.readings[]#value"), _num(value))
        )

    def _readings(self, submodel: aas_types.Submodel) -> Optional[List[str]]:
        for element in submodel.over_submodel_elements_or_empty():
            if element.id_short == "readings":
                assert isinstance(element, aas_types.SubmodelElementList)
                return [
                    str(item.value)
                    for item in element.over_value_or_empty()
                    if isinstance(item, aas_types.Property)
                ]
        return None

    def test_whole_list_is_kept_if_an_item_matches(self) -> None:
        submodel = self._filtered("$sme.readings", self._reading_is(11))
        self.assertEqual(["10", "11"], self._readings(submodel))

    def test_whole_list_is_removed_if_no_item_matches(self) -> None:
        submodel = self._filtered("$sme.readings", self._reading_is(12))
        self.assertIsNone(self._readings(submodel))

    def test_value_of_a_property(self) -> None:
        submodel = self._filtered(
            "$sme.speed#value", aas_types.BooleanLiteral(boolean=False)
        )
        (speed,) = [
            element
            for element in submodel.over_submodel_elements_or_empty()
            if element.id_short == "speed"
        ]
        assert isinstance(speed, aas_types.Property)
        self.assertIsNone(speed.value)

    # NOTE (mristin):
    # Part 2 V3.2 (section "Query Filter") says that a fragment ending with []
    # filters the items of the list row by row, keeping only the items for which
    # the condition holds. This section is a known defect of the specification:
    # the condition can not tell whether it should be evaluated on each item or on
    # the enclosing object, and both are useful. The fix proposed in
    # https://github.com/admin-shell-io/aas-specs-api/issues/700 makes the choice
    # explicit with a new property "$match" of the filter.
    #
    # We follow Eclipse BaSyx Go components (since v1.1.3), which already implement this
    # proposal (see
    # https://github.com/eclipse-basyx/basyx-go-components/issues/824). Without
    # "$match", the condition is evaluated on the enclosing object, so the items
    # are either all kept or all removed. Only with "$match": true are the items
    # filtered row by row. The class QueryFilter of aas-core3.2 has no "$match",
    # since Part 2 V3.2 does not define it, so we test only the behavior without
    # it. Revisit the tests once the specification is fixed.
    def test_row_wise_filter_keeps_all_the_items_if_one_matches(self) -> None:
        submodel = self._filtered("$sme.readings[]", self._reading_is(11))
        self.assertEqual(["10", "11"], self._readings(submodel))

    # NOTE (mristin):
    # See the NOTE of test_row_wise_filter_keeps_all_the_items_if_one_matches.
    def test_row_wise_filter_removes_all_the_items_if_none_matches(self) -> None:
        submodel = self._filtered("$sme.readings[]", self._reading_is(12))
        self.assertEqual([], self._readings(submodel))

    # NOTE (mristin):
    # Filtering out the ID-short of the submodel must not touch the ID-shorts of
    # the submodel elements, which are mandatory (Constraint AASd-117).
    def test_filtering_the_id_short_of_the_submodel(self) -> None:
        submodel = self._filtered(
            "$sm#idShort", aas_types.BooleanLiteral(boolean=False)
        )
        self.assertIsNone(submodel.id_short)
        self.assertTrue(
            all(
                element.id_short is not None
                for element in submodel.over_submodel_elements_or_empty()
            )
        )

    # NOTE (mristin):
    # Part 2 V3.2 (section "Query Filter") prohibits filtering out mandatory
    # elements, but does not say how the server should react to such a filter.
    # We accept both the rejection of the query with 400 (as BaSyx Go v1.1.3
    # does), and a result which keeps the mandatory ID-short. Only a result
    # without the ID-short, an invalid submodel, is wrong.
    def test_filtering_the_mandatory_id_short_of_an_element(self) -> None:
        try:
            submodel = self._filtered(
                "$sme.speed#idShort", aas_types.BooleanLiteral(boolean=False)
            )
        except errors.BadRequest:
            return

        self.assertIn(
            "speed",
            [
                element.id_short
                for element in submodel.over_submodel_elements_or_empty()
            ],
        )
