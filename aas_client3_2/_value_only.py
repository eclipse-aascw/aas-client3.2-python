# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Serialize the submodels and submodel elements in the ValueOnly format over HTTP.

The ValueOnly format (Part 1, "Format 'Value' (Value-Only Serialization) in JSON")
keeps only the values of the submodel elements, and drops everything else such
as the model types, the semantic IDs and the value types. For example, a property
``speed`` of type ``xs:int`` with the value ``"5"`` becomes ``5``, and a collection
``motor`` with that property becomes ``{"speed": 5}``. This module is internal to
the client.

**Why the client returns JSON.**
The ValueOnly format can not be parsed without knowing the structure behind it:
a range ``{"min": 1, "max": 5}`` looks exactly like a collection with
the properties ``min`` and ``max``, and a file like a blob. Part 1 says so itself:
the receiver needs to take the type of the target resource into account.
Hence the operations which get the values return them as plain JSON
(:py:data:`aas_core3_2.types.JsonValue`), exactly as the paged results of
aas-core3.2 do (:py:class:`aas_core3_2.types.GetSubmodelElementsValueResult`).
The users who know the structure can parse the parts further, for example, with
:py:func:`aas_core3_2.jsonization.range_value_from_jsonable`.

**Why the numbers come as floats.**
JSON knows a single numeric type: ``5`` and ``5.0`` are the same number.
aas-core3.2 therefore parses every JSON number as a :py:class:`float`, accepts
only the integers which a float represents exactly (the safe integers up to
2^53 - 1, the same limit as Part 1 sets for ValueOnly), and so do the SDKs of
aas-core in the other languages. The client parses the values with aas-core3.2
(:py:func:`aas_core3_2.jsonization.json_value_from_jsonable`), so that the values
of a single element and those in the pages come out the same. Hence the users
decide which numbers are integers, from the value types of the elements.

**Why the client accepts the normal instances.**
The other direction is always determined: the ValueOnly serialization of a submodel
or a submodel element follows from the instance itself, as :py:func:`serialize`
implements it. Hence the operations which patch the values accept the instances of
:py:mod:`aas_core3_2.types`, as all the other operations do, and the client
serializes them here. This spares the users writing ValueOnly JSON by hand, which
is easy to get wrong (*e.g.*, ``"5"`` instead of ``5`` for an ``xs:int``). The same
function also gives the testing client the expected values to compare against.

**The rules.**
We follow Part 1 (the prose, the table mapping the XSD types to JSON, and
the examples), and the OpenAPI of Part 2. Where they are silent, we follow
Eclipse BaSyx Go components:

* Every submodel element is serialized as a value of a JSON object keyed by its
  ID-short. The submodel and a single submodel element requested by its path
  are serialized on their own, without the ID-short (*e.g.*, ``5`` and not
  ``{"speed": 5}``).
* The submodel elements without a value are not serialized (*e.g.*, a property
  without a value). In a submodel element list, they are serialized as ``null``
  so that the indices stay the same as in the normal serialization (Part 1:
  "all elements within a SubmodelElementList shall be displayed even if they
  are empty"). A single submodel element without a value is serialized as
  ``null``, too.
* A collection without children is ``{}``, and a list without items is ``[]``,
  as Part 2 gives for the modifier ``Level`` set to ``Core``.
* The value of a property, and the bounds of a range, are converted to JSON
  according to their value type: ``xs:boolean`` to a boolean (also from ``"1"`` and
  ``"0"``), the numeric types to numbers, and everything else to strings.
* A multi-language property is an array of single-entry objects
  ``[{"en": "..."}, ...]``.
* A reference element, the ``first`` and ``second`` of a relationship and
  the ``observed`` of a basic event element are the references in their normal
  serialization.
* The annotations of an annotated relationship element and the statements of
  an entity are JSON objects keyed by the ID-shorts, as in the OpenAPI (the annex
  example of Part 1 renders the annotations as an array instead).
* The specific asset IDs of an entity are in their normal serialization, as
  the prose of Part 1 says (the OpenAPI types them as single-entry objects
  ``{name: value}`` instead).
* Operations and capabilities are not serialized.
"""

import base64
import decimal
import math
import re
from typing import Dict, Final, FrozenSet, Optional, Sequence, Union

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types
import aas_core3_2.verification as aas_verification

from aas_client3_2 import _json
from aas_client3_2 import http


class _NoValue:
    """Mark a submodel element without a value."""


#: Marker of a submodel element without a value
_NO_VALUE: Final[_NoValue] = _NoValue()

#: Value types which are serialized as JSON numbers, but are integers
_INTEGER_TYPES: Final[FrozenSet[aas_types.DataTypeDefXSD]] = frozenset(
    [
        aas_types.DataTypeDefXSD.INTEGER,
        aas_types.DataTypeDefXSD.LONG,
        aas_types.DataTypeDefXSD.INT,
        aas_types.DataTypeDefXSD.SHORT,
        aas_types.DataTypeDefXSD.BYTE,
        aas_types.DataTypeDefXSD.NON_NEGATIVE_INTEGER,
        aas_types.DataTypeDefXSD.POSITIVE_INTEGER,
        aas_types.DataTypeDefXSD.UNSIGNED_LONG,
        aas_types.DataTypeDefXSD.UNSIGNED_INT,
        aas_types.DataTypeDefXSD.UNSIGNED_SHORT,
        aas_types.DataTypeDefXSD.UNSIGNED_BYTE,
        aas_types.DataTypeDefXSD.NON_POSITIVE_INTEGER,
        aas_types.DataTypeDefXSD.NEGATIVE_INTEGER,
    ]
)

#: Value types which are serialized as JSON numbers, and may have fractions
_FRACTIONAL_TYPES: Final[FrozenSet[aas_types.DataTypeDefXSD]] = frozenset(
    [
        aas_types.DataTypeDefXSD.DECIMAL,
        aas_types.DataTypeDefXSD.DOUBLE,
        aas_types.DataTypeDefXSD.FLOAT,
    ]
)

#: Lexical form of an ``xs:decimal`` without a fraction, such as ``"-12"``
_INTEGRAL_DECIMAL_RE: Final[re.Pattern[str]] = re.compile(r"^[+-]?[0-9]+$")


def _primitive(value: str, value_type: aas_types.DataTypeDefXSD) -> aas_types.JsonValue:
    """
    Convert the :paramref:`value` of a property or a range bound to JSON.

    :raises: :py:class:`ValueError` if :paramref:`value` is not a valid
        :paramref:`value_type`, or can not be represented in JSON
    """
    # NOTE (mristin):
    # Python reads more numbers than XSD allows, such as ``"1_000"`` as an integer
    # or ``"1e3"`` as a decimal, so we check their lexical form first, as the Go
    # client does. The other values are sent as they are: the patterns of
    # aas-core3.2 are stricter than XSD for some types, such as an xs:anyURI with
    # an ``ä``.
    if (
        value_type in _INTEGER_TYPES or value_type in _FRACTIONAL_TYPES
    ) and not aas_verification.value_consistent_with_xsd_type(value, value_type):
        raise ValueError(f"Expected a valid {value_type.value}, but got: {value!r}")

    if value_type == aas_types.DataTypeDefXSD.BOOLEAN:
        if value in ("true", "1"):
            return True
        if value in ("false", "0"):
            return False
        raise ValueError(f"Expected a valid xs:boolean, but got: {value!r}")

    if value_type in _INTEGER_TYPES:
        return int(value)

    if value_type in _FRACTIONAL_TYPES:
        # NOTE (mristin):
        # JSON does not distinguish ``5`` from ``5.0``. We nevertheless write
        # the integral decimals without a fraction, as the integers above, so that
        # also the servers which read the numbers by their lexical form accept them.
        if (
            value_type == aas_types.DataTypeDefXSD.DECIMAL
            and _INTEGRAL_DECIMAL_RE.match(value)
        ):
            return int(value)

        # NOTE (mristin):
        # An ``INF`` or a ``NaN`` passes here, and is rejected by aas-core3.2 in
        # :py:func:`serialize`, as JSON can not represent it.
        number = float(value)

        # NOTE (mristin):
        # An xs:decimal has an arbitrary precision. We refuse it if the number
        # written to JSON would have another value, as we refuse the integers
        # beyond the safe range, instead of rounding it silently.
        if (
            value_type == aas_types.DataTypeDefXSD.DECIMAL
            and math.isfinite(number)
            and decimal.Decimal(value) != decimal.Decimal(repr(number))
        ):
            raise ValueError(
                f"Expected an xs:decimal which a JSON number represents exactly, "
                f"but got: {value!r}"
            )

        return number

    return value


def _id_short(element: aas_types.SubmodelElement) -> str:
    """
    Give the ID-short of :paramref:`element`, which keys it in a JSON object.

    :raises: :py:class:`ValueError` if the ID-short is not set
    """
    if element.id_short is None:
        raise ValueError(
            f"Expected an ID-short of a {type(element).__name__} which is not in "
            f"a submodel element list, but got none"
        )
    return element.id_short


def _object_of(
    elements: Optional[Sequence[aas_types.SubmodelElement]],
) -> Dict[str, aas_types.JsonValue]:
    """Serialize :paramref:`elements` as a JSON object keyed by their ID-shorts."""
    result: Dict[str, aas_types.JsonValue] = {}
    for element in elements if elements is not None else []:
        value = _value_of(element)
        if not isinstance(value, _NoValue):
            result[_id_short(element)] = value
    return result


def _reference(reference: aas_types.Reference) -> aas_types.JsonValue:
    """Serialize :paramref:`reference` in its normal serialization."""
    return aas_jsonization.to_jsonable(reference)


def _value_of(
    element: aas_types.SubmodelElement,
) -> Union[aas_types.JsonValue, _NoValue]:
    """
    Serialize the value of :paramref:`element` without its ID-short.

    :returns: the value, or :py:data:`_NO_VALUE` if the element has none
    """
    if isinstance(element, aas_types.Property):
        if element.value is None:
            return _NO_VALUE
        return _primitive(element.value, element.value_type)

    if isinstance(element, aas_types.MultiLanguageProperty):
        if element.value is None:
            return _NO_VALUE
        return [
            {lang_string.language: lang_string.text} for lang_string in element.value
        ]

    if isinstance(element, aas_types.ReferenceElement):
        if element.value is None:
            return _NO_VALUE
        return _reference(element.value)

    if isinstance(element, aas_types.SubmodelElementCollection):
        return _object_of(element.value)

    if isinstance(element, aas_types.SubmodelElementList):
        return [
            None if isinstance(value, _NoValue) else value
            for value in (_value_of(item) for item in element.over_value_or_empty())
        ]

    if isinstance(element, (aas_types.Operation, aas_types.Capability)):
        return _NO_VALUE

    # NOTE (mristin):
    # The remaining elements are serialized as JSON objects. We collect their
    # fields which are set, and treat an empty object as no value at all.
    fields = _fields_of(element)
    if len(fields) == 0:
        return _NO_VALUE

    return fields


def _fields_of(element: aas_types.SubmodelElement) -> Dict[str, aas_types.JsonValue]:
    """Collect the set fields of :paramref:`element` serialized as a JSON object."""
    fields: Dict[str, aas_types.JsonValue] = {}

    if isinstance(element, aas_types.Range):
        if element.min is not None:
            fields["min"] = _primitive(element.min, element.value_type)
        if element.max is not None:
            fields["max"] = _primitive(element.max, element.value_type)

    elif isinstance(element, aas_types.Blob):
        if element.content_type is not None:
            fields["contentType"] = element.content_type
        if element.value is not None:
            fields["value"] = base64.b64encode(element.value).decode("ascii")

    elif isinstance(element, aas_types.File):
        if element.content_type is not None:
            fields["contentType"] = element.content_type
        if element.value is not None:
            fields["value"] = element.value

    elif isinstance(element, aas_types.RelationshipElement):
        # NOTE (mristin):
        # This also covers the annotated relationship elements, which are
        # a subclass of the relationship elements.
        if element.first is not None:
            fields["first"] = _reference(element.first)
        if element.second is not None:
            fields["second"] = _reference(element.second)

        if (
            isinstance(element, aas_types.AnnotatedRelationshipElement)
            and element.annotations is not None
        ):
            fields["annotations"] = _object_of(element.annotations)

    elif isinstance(element, aas_types.Entity):
        if element.statements is not None:
            fields["statements"] = _object_of(element.statements)
        if element.entity_type is not None:
            fields["entityType"] = element.entity_type.value
        if element.global_asset_id is not None:
            fields["globalAssetId"] = element.global_asset_id
        if element.specific_asset_ids is not None:
            fields["specificAssetIds"] = [
                aas_jsonization.to_jsonable(specific_asset_id)
                for specific_asset_id in element.specific_asset_ids
            ]

    elif isinstance(element, aas_types.BasicEventElement):
        fields["observed"] = _reference(element.observed)

    else:
        raise TypeError(f"Unexpected submodel element: {type(element)}")

    return fields


def serialize(
    instance: Union[aas_types.Submodel, aas_types.SubmodelElement],
) -> aas_types.JsonValue:
    """
    Serialize :paramref:`instance` in the ValueOnly format.

    A submodel is serialized as a JSON object keyed by the ID-shorts of its
    elements. A submodel element is serialized on its own, without its ID-short,
    and as ``null`` if it has no value.

    :param instance: submodel or submodel element to be serialized
    :returns: the ValueOnly serialization
    :raises:
        :py:class:`ValueError` if :paramref:`instance` is an operation or
        a capability, which have no ValueOnly serialization, or if its content can
        not be serialized, such as a property ``xs:int`` with the value ``"abc"``
    """
    value: aas_types.JsonValue
    if isinstance(instance, aas_types.Submodel):
        value = _object_of(instance.submodel_elements)

    elif isinstance(instance, (aas_types.Operation, aas_types.Capability)):
        # NOTE (mristin):
        # We raise a ValueError, and not a TypeError, so that the users catch
        # a single exception for everything which can not be serialized.
        raise ValueError(  # noqa: TRY004
            f"Part 1 excludes the {type(instance).__name__} from the ValueOnly "
            f"serialization"
        )

    else:
        element_value = _value_of(instance)
        value = None if isinstance(element_value, _NoValue) else element_value

    # NOTE (mristin):
    # aas-core3.2 rejects the numbers which JSON can not represent, at any depth:
    # the integers out of the safe range [-(2^53 - 1), 2^53 - 1], which is also
    # the limit of Part 1 for ValueOnly, and the infinities and not-a-numbers.
    try:
        return aas_jsonization.json_value_to_jsonable(value)
    except aas_jsonization.SerializationException as exception:
        raise ValueError(
            f"The ValueOnly serialization can not be represented in JSON: "
            f"{exception}"
        ) from exception


def build_request(
    method: str,
    url: str,
    body: Union[aas_types.Submodel, aas_types.SubmodelElement],
) -> http.Request:
    """Build a request which sends :paramref:`body` in the ValueOnly format."""
    return _json.build_raw_request(method, url, _json.dump(serialize(body)))
