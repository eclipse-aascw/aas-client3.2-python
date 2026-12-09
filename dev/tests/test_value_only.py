# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the ValueOnly serialization of the submodels and submodel elements."""

import unittest
from typing import Final, Mapping, Optional

import aas_core3_2.types as aas_types

from aas_client3_2 import _value_only


def _reference(value: str) -> aas_types.Reference:
    return aas_types.Reference(
        type=aas_types.ReferenceTypes.EXTERNAL_REFERENCE,
        keys=[aas_types.Key(type=aas_types.KeyTypes.GLOBAL_REFERENCE, value=value)],
    )


_REFERENCE_JSON: Final[Mapping[str, object]] = {
    "type": "ExternalReference",
    "keys": [{"type": "GlobalReference", "value": "urn:a"}],
}


def _property(
    value: Optional[str],
    value_type: aas_types.DataTypeDefXSD = aas_types.DataTypeDefXSD.INT,
    id_short: Optional[str] = "p",
) -> aas_types.Property:
    return aas_types.Property(id_short=id_short, value_type=value_type, value=value)


class TestProperty(unittest.TestCase):
    def test_types(self) -> None:
        for value_type, value, expected in [
            (aas_types.DataTypeDefXSD.INT, "5", 5),
            (aas_types.DataTypeDefXSD.LONG, "-0042", -42),
            (aas_types.DataTypeDefXSD.UNSIGNED_BYTE, "255", 255),
            (aas_types.DataTypeDefXSD.DECIMAL, "10", 10),
            (aas_types.DataTypeDefXSD.DECIMAL, "1.50", 1.5),
            (aas_types.DataTypeDefXSD.DOUBLE, "1e3", 1000.0),
            (aas_types.DataTypeDefXSD.FLOAT, "1.5", 1.5),
            (aas_types.DataTypeDefXSD.BOOLEAN, "true", True),
            (aas_types.DataTypeDefXSD.BOOLEAN, "1", True),
            (aas_types.DataTypeDefXSD.BOOLEAN, "0", False),
            (aas_types.DataTypeDefXSD.STRING, "x", "x"),
            (
                aas_types.DataTypeDefXSD.DATE_TIME,
                "2026-01-01T00:00:00Z",
                "2026-01-01T00:00:00Z",
            ),
        ]:
            with self.subTest(value_type=value_type, value=value):
                got = _value_only.serialize(_property(value, value_type))
                self.assertEqual(expected, got)
                self.assertIs(type(expected), type(got))

    def test_without_value_on_its_own(self) -> None:
        self.assertIsNone(_value_only.serialize(_property(None)))

    def test_unsafe_integer(self) -> None:
        with self.assertRaises(ValueError):
            _value_only.serialize(
                _property("9007199254740992", aas_types.DataTypeDefXSD.LONG)
            )

        self.assertEqual(
            9007199254740991,
            _value_only.serialize(
                _property("9007199254740991", aas_types.DataTypeDefXSD.LONG)
            ),
        )

    def test_invalid_lexical_form(self) -> None:
        # NOTE (mristin):
        # Python reads all of these, but XSD does not allow them.
        for value, value_type in [
            ("1e3", aas_types.DataTypeDefXSD.DECIMAL),
            ("1e-99999999999999999999", aas_types.DataTypeDefXSD.DECIMAL),
            ("1000", aas_types.DataTypeDefXSD.BYTE),
            ("1_000", aas_types.DataTypeDefXSD.INT),
            ("-1", aas_types.DataTypeDefXSD.UNSIGNED_BYTE),
        ]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                _value_only.serialize(_property(value, value_type))

        self.assertEqual(
            1000.0,
            _value_only.serialize(_property("1e3", aas_types.DataTypeDefXSD.DOUBLE)),
        )

    def test_other_values_are_sent_as_they_are(self) -> None:
        # NOTE (mristin):
        # The patterns of aas-core3.2 refuse these, but XSD allows them, and the
        # Go client sends them.
        for value, value_type in [
            ("http://example.com/ä", aas_types.DataTypeDefXSD.ANY_URI),
            ("0000-01-01", aas_types.DataTypeDefXSD.DATE),
        ]:
            with self.subTest(value=value):
                self.assertEqual(
                    value, _value_only.serialize(_property(value, value_type))
                )

    def test_inexact_decimal(self) -> None:
        # NOTE (mristin):
        # A float would round these, so they are refused, as the integers beyond
        # the safe range are.
        for value in ["12345678901234567.89", "0.30000000000000001"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                _value_only.serialize(
                    _property(value, aas_types.DataTypeDefXSD.DECIMAL)
                )

        for value, expected in [
            ("0.1", 0.1),
            ("-1.250", -1.25),
            ("123456.789", 123456.789),
        ]:
            with self.subTest(value=value):
                self.assertEqual(
                    expected,
                    _value_only.serialize(
                        _property(value, aas_types.DataTypeDefXSD.DECIMAL)
                    ),
                )

        # NOTE (mristin):
        # xs:double and xs:float are binary, so rounding them is expected.
        self.assertEqual(
            0.3,
            _value_only.serialize(
                _property("0.30000000000000001", aas_types.DataTypeDefXSD.DOUBLE)
            ),
        )

    def test_infinity(self) -> None:
        with self.assertRaises(ValueError):
            _value_only.serialize(_property("INF", aas_types.DataTypeDefXSD.DOUBLE))


class TestSubmodel(unittest.TestCase):
    def test_all_kinds(self) -> None:
        submodel = aas_types.Submodel(
            id="urn:sm",
            submodel_elements=[
                _property("1", id_short="speed"),
                _property(None, id_short="novalue"),
                aas_types.MultiLanguageProperty(
                    id_short="mlp",
                    value=[
                        aas_types.LangStringTextType(language="en", text="hi"),
                        aas_types.LangStringTextType(language="de", text="hallo"),
                    ],
                ),
                aas_types.Range(
                    id_short="range",
                    value_type=aas_types.DataTypeDefXSD.INT,
                    min="1",
                    max="5",
                ),
                aas_types.Range(
                    id_short="rangeMin",
                    value_type=aas_types.DataTypeDefXSD.INT,
                    min="1",
                ),
                aas_types.Blob(id_short="blob", content_type="text/plain", value=b"hi"),
                aas_types.Blob(id_short="blobWithoutValue", content_type="text/plain"),
                aas_types.File(id_short="file", content_type="text/plain"),
                aas_types.ReferenceElement(
                    id_short="reference", value=_reference("urn:a")
                ),
                aas_types.ReferenceElement(id_short="noReference"),
                aas_types.RelationshipElement(
                    id_short="relationship",
                    first=_reference("urn:a"),
                    second=_reference("urn:a"),
                ),
                aas_types.AnnotatedRelationshipElement(
                    id_short="annotated",
                    first=_reference("urn:a"),
                    second=_reference("urn:a"),
                    annotations=[_property("7", id_short="note")],
                ),
                aas_types.Entity(
                    id_short="entity",
                    entity_type=aas_types.EntityType.SELF_MANAGED_ENTITY,
                    global_asset_id="urn:asset",
                    specific_asset_ids=[
                        aas_types.SpecificAssetID(name="serial", value="42")
                    ],
                    statements=[_property("7", id_short="statement")],
                ),
                aas_types.BasicEventElement(
                    id_short="event",
                    observed=_reference("urn:a"),
                    direction=aas_types.Direction.OUTPUT,
                    state=aas_types.StateOfEvent.ON,
                ),
                aas_types.Operation(id_short="operation"),
                aas_types.Capability(id_short="capability"),
                aas_types.SubmodelElementCollection(
                    id_short="motor",
                    value=[
                        _property("20", id_short="temperature"),
                        aas_types.SubmodelElementCollection(id_short="empty"),
                    ],
                ),
                aas_types.SubmodelElementList(
                    id_short="readings",
                    type_value_list_element=aas_types.AASSubmodelElements.PROPERTY,
                    value_type_list_element=aas_types.DataTypeDefXSD.INT,
                    value=[
                        _property("10", id_short=None),
                        _property(None, id_short=None),
                    ],
                ),
                aas_types.SubmodelElementList(
                    id_short="emptyList",
                    type_value_list_element=aas_types.AASSubmodelElements.PROPERTY,
                ),
            ],
        )

        self.assertEqual(
            {
                "speed": 1,
                "mlp": [{"en": "hi"}, {"de": "hallo"}],
                "range": {"min": 1, "max": 5},
                "rangeMin": {"min": 1},
                "blob": {"contentType": "text/plain", "value": "aGk="},
                "blobWithoutValue": {"contentType": "text/plain"},
                "file": {"contentType": "text/plain"},
                "reference": _REFERENCE_JSON,
                "relationship": {"first": _REFERENCE_JSON, "second": _REFERENCE_JSON},
                "annotated": {
                    "first": _REFERENCE_JSON,
                    "second": _REFERENCE_JSON,
                    "annotations": {"note": 7},
                },
                "entity": {
                    "statements": {"statement": 7},
                    "entityType": "SelfManagedEntity",
                    "globalAssetId": "urn:asset",
                    "specificAssetIds": [{"name": "serial", "value": "42"}],
                },
                "event": {"observed": _REFERENCE_JSON},
                "motor": {"temperature": 20, "empty": {}},
                "readings": [10, None],
                "emptyList": [],
            },
            _value_only.serialize(submodel),
        )


class TestRefused(unittest.TestCase):
    def test_operation_on_its_own(self) -> None:
        with self.assertRaises(ValueError):
            _value_only.serialize(aas_types.Operation(id_short="operation"))

    def test_capability_on_its_own(self) -> None:
        with self.assertRaises(ValueError):
            _value_only.serialize(aas_types.Capability(id_short="capability"))


if __name__ == "__main__":
    unittest.main()
