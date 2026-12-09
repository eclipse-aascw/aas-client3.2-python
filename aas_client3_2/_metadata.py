# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Serialize and parse the metadata of the submodels and submodel elements over HTTP.

This module bridges a deliberate difference between aas-core3.2 and the HTTP API
of Part 2 in how the metadata is labeled. It is internal to the client.

**Why the model types differ.**
The metadata is what Part 1 calls the format "Metadata": the normal serialization
of a submodel or a submodel element with some fields left out, such as
``submodelElements`` of a submodel, or ``value`` and ``valueId`` of a property.
aas-core3.2 formalizes it as separate classes (``SubmodelMetadata``,
``PropertyMetadata``, ...), and gives them model types of their own:
``"modelType": "PropertyMetadata"`` in JSON and ``<propertyMetadata>`` in XML.
A file has no other context, so the reader needs these model types to tell
the metadata of a property from a property which merely has no value -- otherwise
the two are indistinguishable.

Over HTTP, the context is given by the path suffix ``$metadata``. Part 2 therefore
sends the metadata with the model types of the normal classes, such as
``"modelType": "Property"`` (see the annex "SerializationModifier Examples" of
Part 2), and the servers, such as Eclipse BaSyx Go components, send and expect
exactly that. Hence the client renames the model types on the way: it removes
the suffix ``Metadata`` before sending, and adds it after receiving, right before
the de-serialization with aas-core3.2.

**Why here, and not in aas-core3.2.**
We considered two alternatives, and rejected both:

* Changing the meta-model (and thus aas-core3.2) to serialize the metadata with
  the model types of the normal classes would make the metadata files ambiguous,
  as explained above.
* Dropping the model type altogether is not possible, since aas-core3.2 needs it
  to dispatch on the concrete class of a submodel element.

The difference is specific to the HTTP API, so the client is the right place to
handle it.

**Why renaming only the top level is enough.**
The metadata leaves out exactly the fields which hold the children
(``submodelElements``, ``value`` of collections and lists, ``statements`` and
``annotations``), so a metadata instance never nests another one. Hence only
the model type at the top level of each instance, or of each item of a page,
needs renaming. The nested instances, such as references and qualifiers, have
no metadata counterpart and stay untouched.

**Why in place.**
The JSON is always freshly parsed from the response or freshly produced by
:py:func:`aas_core3_2.jsonization.to_jsonable`, so nobody else holds it, and we
rename it in place to avoid copying large pages.

A server which sends the model types of aas-core3.2, such as
``"modelType": "PropertyMetadata"``, is not conformant: the renaming gives
``PropertyMetadataMetadata``, which aas-core3.2 rejects, and the client raises
an :py:class:`~aas_client3_2.errors.UnexpectedResponse`.
"""

import collections.abc
from typing import Callable, Final, TypeVar

import aas_core3_2.common as aas_common
import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

from aas_client3_2 import _json
from aas_client3_2 import http

#: Suffix of the model types of the metadata classes in aas-core3.2
_SUFFIX: Final[str] = "Metadata"

T = TypeVar("T")


def strip_metadata_suffix_from_model_type_in_situ(
    jsonable: aas_jsonization.MutableJsonable,
) -> None:
    """
    Rename the model type of the metadata :paramref:`jsonable` as sent over HTTP.

    For example, ``PropertyMetadata`` becomes ``Property``. The :paramref:`jsonable`
    is renamed in place, so that we do not copy it.
    """
    if not isinstance(jsonable, collections.abc.MutableMapping):
        return

    model_type = jsonable.get("modelType", None)
    if isinstance(model_type, str) and model_type.endswith(_SUFFIX):
        jsonable["modelType"] = model_type[: -len(_SUFFIX)]


def append_metadata_suffix_to_model_type_in_situ(
    jsonable: aas_jsonization.MutableJsonable,
) -> None:
    """
    Rename the model type of the metadata :paramref:`jsonable` received over HTTP.

    For example, ``Property`` becomes ``PropertyMetadata``. This is the inverse of
    :py:func:`strip_metadata_suffix_from_model_type_in_situ`, and also works in place.
    """
    if not isinstance(jsonable, collections.abc.MutableMapping):
        return

    model_type = jsonable.get("modelType", None)
    if isinstance(model_type, str):
        jsonable["modelType"] = model_type + _SUFFIX


def _append_metadata_suffix_to_model_types_of_items_in_situ(
    jsonable: aas_jsonization.MutableJsonable,
) -> None:
    """
    Apply :py:func:`append_metadata_suffix_to_model_type_in_situ` in place on
    every item of a paged result, after :py:func:`_json.adapt_page`.
    """
    if not isinstance(jsonable, collections.abc.Mapping):
        return

    _json.adapt_page(jsonable)

    result = aas_common.try_to_cast_to_array_like(jsonable.get("result", None))
    if result is not None:
        for item in result:
            append_metadata_suffix_to_model_type_in_situ(item)


def serialize(instance: aas_types.Class) -> bytes:
    """Serialize the metadata :paramref:`instance` to JSON as sent over HTTP."""
    jsonable = aas_jsonization.to_jsonable(instance)
    strip_metadata_suffix_from_model_type_in_situ(jsonable)
    return _json.dump(jsonable)


def build_request(method: str, url: str, body: aas_types.Class) -> http.Request:
    """Build a request which sends the metadata :paramref:`body` as JSON."""
    return _json.build_raw_request(method, url, serialize(body))


def parse(
    response: http.Response, from_jsonable: Callable[[aas_jsonization.Jsonable], T]
) -> T:
    """
    Parse the metadata in the body of :paramref:`response` (see :py:func:`_json.parse`).
    """
    return _json.parse(
        response, from_jsonable, append_metadata_suffix_to_model_type_in_situ
    )


def parse_page(
    response: http.Response, from_jsonable: Callable[[aas_jsonization.Jsonable], T]
) -> T:
    """Parse the page of metadata in the body of :paramref:`response`."""
    return _json.parse(
        response, from_jsonable, _append_metadata_suffix_to_model_types_of_items_in_situ
    )
