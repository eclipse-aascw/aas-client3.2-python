# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Read the same submodel through every route which reaches it, and compare the answers.

A submodel can be read through several APIs: from the Submodel Repository by its
identifier, through the superpath of a shell in the AAS Repository, through the AAS
API at the endpoint of the shell, and through the Submodel API at the endpoint of
the submodel. Each of them gives the same views of the submodel and of its elements:
the normal one, the metadata, the values, the reference and the paths.

All the routes read the same stored submodel, so they must agree. Moreover, all
the views are serializations of the same submodel, so the metadata, the values,
the reference and the paths follow from the normal view. A bug which only shows in
one route, or in one view, under some condition, such as an access rule which
breaks only the superpath, makes the routes disagree, while every single answer
might look fine on its own.

The functions read through the testing client, so the contracts of each single call
are checked as well; a server error raises :py:class:`icontract.ViolationError`.
A rejection, such as ``403`` or ``404``, is recorded as the outcome of the route.
"""

import collections.abc
import contextlib
import dataclasses
import enum
import json
from typing import Any, Callable, Dict, List, Optional

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

from aas_client3_2 import _value_only
from aas_client3_2 import errors
from aas_client3_2 import http

from aas_testing_client3_2 import _checks
from aas_testing_client3_2 import aas
from aas_testing_client3_2 import aas_repository
from aas_testing_client3_2 import submodel
from aas_testing_client3_2 import submodel_repository


class View(enum.Enum):
    """List the views which every route gives of a submodel and of its elements."""

    NORMAL = "normal"
    METADATA = "$metadata"
    VALUE = "$value"
    REFERENCE = "$reference"
    PATH = "$path"


#: Read a view of the submodel, or of the element at the ID-short path if given
Reader = Callable[[View, Optional[str]], Any]


@dataclasses.dataclass(frozen=True)
class Route:
    """Represent a way to read the submodel."""

    #: Name of the route in the reports
    name: str

    #: Function which reads a view
    read: Reader


@dataclasses.dataclass(frozen=True)
class Outcome:
    """Represent the answer of a route, as it compares with the answers of others."""

    #: Status code; 200 for any successful read
    status_code: int

    #: Content of a successful read, serialized so that it compares by meaning
    content: Optional[str]


def _endpoint(server: http.Server, collection: str, identifier: str) -> http.Server:
    """
    Give the server at the endpoint of :paramref:`identifier` below :paramref:`server`.
    """
    return http.Server(
        transport=server.transport,
        base_url=(
            f"{server.base_url}/{collection}/{http.encode_base64url(identifier)}"
        ),
    )


def _repository_reader(server: http.Server, submodel_identifier: str) -> Reader:
    def read(view: View, id_short_path: Optional[str]) -> Any:
        if id_short_path is None:
            if view is View.NORMAL:
                return submodel_repository.get_submodel_by_id(
                    server, submodel_identifier
                )
            if view is View.METADATA:
                return submodel_repository.get_submodel_by_id_metadata(
                    server, submodel_identifier
                )
            if view is View.VALUE:
                return submodel_repository.get_submodel_by_id_value_only(
                    server, submodel_identifier
                )
            if view is View.REFERENCE:
                return submodel_repository.get_submodel_by_id_reference(
                    server, submodel_identifier
                )
            return submodel_repository.get_submodel_by_id_path(
                server, submodel_identifier
            )

        if view is View.NORMAL:
            return submodel_repository.get_submodel_element_by_path(
                server, submodel_identifier, id_short_path
            )
        if view is View.METADATA:
            return submodel_repository.get_submodel_element_by_path_metadata(
                server, submodel_identifier, id_short_path
            )
        if view is View.VALUE:
            return submodel_repository.get_submodel_element_by_path_value_only(
                server, submodel_identifier, id_short_path
            )
        if view is View.REFERENCE:
            return submodel_repository.get_submodel_element_by_path_reference(
                server, submodel_identifier, id_short_path
            )
        return submodel_repository.get_submodel_element_by_path_path(
            server, submodel_identifier, id_short_path
        )

    return read


def _superpath_reader(
    server: http.Server, aas_identifier: str, submodel_identifier: str
) -> Reader:
    def read(view: View, id_short_path: Optional[str]) -> Any:
        if id_short_path is None:
            if view is View.NORMAL:
                return aas_repository.get_submodel_by_id(
                    server, aas_identifier, submodel_identifier
                )
            if view is View.METADATA:
                return aas_repository.get_submodel_by_id_metadata(
                    server, aas_identifier, submodel_identifier
                )
            if view is View.VALUE:
                return aas_repository.get_submodel_by_id_value_only(
                    server, aas_identifier, submodel_identifier
                )
            if view is View.REFERENCE:
                return aas_repository.get_submodel_by_id_reference(
                    server, aas_identifier, submodel_identifier
                )
            return aas_repository.get_submodel_by_id_path(
                server, aas_identifier, submodel_identifier
            )

        if view is View.NORMAL:
            return aas_repository.get_submodel_element_by_path(
                server, aas_identifier, submodel_identifier, id_short_path
            )
        if view is View.METADATA:
            return aas_repository.get_submodel_element_by_path_metadata(
                server, aas_identifier, submodel_identifier, id_short_path
            )
        if view is View.VALUE:
            return aas_repository.get_submodel_element_by_path_value_only(
                server, aas_identifier, submodel_identifier, id_short_path
            )
        if view is View.REFERENCE:
            return aas_repository.get_submodel_element_by_path_reference(
                server, aas_identifier, submodel_identifier, id_short_path
            )
        return aas_repository.get_submodel_element_by_path_path(
            server, aas_identifier, submodel_identifier, id_short_path
        )

    return read


def _aas_api_reader(endpoint: http.Server, submodel_identifier: str) -> Reader:
    def read(view: View, id_short_path: Optional[str]) -> Any:
        if id_short_path is None:
            if view is View.NORMAL:
                return aas.get_submodel_by_id(endpoint, submodel_identifier)
            if view is View.METADATA:
                return aas.get_submodel_by_id_metadata(endpoint, submodel_identifier)
            if view is View.VALUE:
                return aas.get_submodel_by_id_value_only(endpoint, submodel_identifier)
            if view is View.REFERENCE:
                return aas.get_submodel_by_id_reference(endpoint, submodel_identifier)
            return aas.get_submodel_by_id_path(endpoint, submodel_identifier)

        if view is View.NORMAL:
            return aas.get_submodel_element_by_path(
                endpoint, submodel_identifier, id_short_path
            )
        if view is View.METADATA:
            return aas.get_submodel_element_by_path_metadata(
                endpoint, submodel_identifier, id_short_path
            )
        if view is View.VALUE:
            return aas.get_submodel_element_by_path_value_only(
                endpoint, submodel_identifier, id_short_path
            )
        if view is View.REFERENCE:
            return aas.get_submodel_element_by_path_reference(
                endpoint, submodel_identifier, id_short_path
            )
        return aas.get_submodel_element_by_path_path(
            endpoint, submodel_identifier, id_short_path
        )

    return read


def _submodel_api_reader(endpoint: http.Server) -> Reader:
    def read(view: View, id_short_path: Optional[str]) -> Any:
        if id_short_path is None:
            if view is View.NORMAL:
                return submodel.get_submodel(endpoint)
            if view is View.METADATA:
                return submodel.get_submodel_metadata(endpoint)
            if view is View.VALUE:
                return submodel.get_submodel_value_only(endpoint)
            if view is View.REFERENCE:
                return submodel.get_submodel_reference(endpoint)
            return submodel.get_submodel_path(endpoint)

        if view is View.NORMAL:
            return submodel.get_submodel_element_by_path(endpoint, id_short_path)
        if view is View.METADATA:
            return submodel.get_submodel_element_by_path_metadata(
                endpoint, id_short_path
            )
        if view is View.VALUE:
            return submodel.get_submodel_element_by_path_value_only(
                endpoint, id_short_path
            )
        if view is View.REFERENCE:
            return submodel.get_submodel_element_by_path_reference(
                endpoint, id_short_path
            )
        return submodel.get_submodel_element_by_path_path(endpoint, id_short_path)

    return read


def routes_to_submodel(
    submodel_repository_server: http.Server,
    submodel_identifier: str,
    aas_repository_server: Optional[http.Server] = None,
    aas_identifier: Optional[str] = None,
) -> List[Route]:
    """
    List the routes which reach the submodel.

    The endpoints of the AAS API and of the Submodel API are derived from the base
    URLs of the repositories, as BaSyx and the other servers give them in their
    descriptors: ``/shells/{aasIdentifier}`` and ``/submodels/{submodelIdentifier}``,
    each identifier base64url-encoded.

    :param submodel_repository_server: the Submodel Repository which stores the submodel
    :param submodel_identifier: identifier of the submodel
    :param aas_repository_server:
        if set, the AAS Repository with the shell which refers to the submodel
    :param aas_identifier: identifier of that shell
    :returns: the routes
    """
    result = [
        Route(
            name="Submodel Repository",
            read=_repository_reader(submodel_repository_server, submodel_identifier),
        ),
        Route(
            name="Submodel API in the Submodel Repository",
            read=_submodel_api_reader(
                _endpoint(submodel_repository_server, "submodels", submodel_identifier)
            ),
        ),
    ]

    if aas_repository_server is not None and aas_identifier is not None:
        shell_endpoint = _endpoint(aas_repository_server, "shells", aas_identifier)
        result.extend(
            [
                Route(
                    name="superpath of the AAS Repository",
                    read=_superpath_reader(
                        aas_repository_server, aas_identifier, submodel_identifier
                    ),
                ),
                Route(
                    name="AAS API in the AAS Repository",
                    read=_aas_api_reader(shell_endpoint, submodel_identifier),
                ),
                Route(
                    name="Submodel API through the superpath",
                    read=_submodel_api_reader(
                        _endpoint(shell_endpoint, "submodels", submodel_identifier)
                    ),
                ),
            ]
        )

    return result


# region Comparison


def _floats(jsonable: Any) -> Any:
    """
    Convert the numbers of :paramref:`jsonable` to floats.

    The client gives every number of a value-only serialization as a float, while
    it serializes the integral numbers without a fraction.
    """
    if isinstance(jsonable, bool):
        return jsonable

    if isinstance(jsonable, (int, float)):
        return float(jsonable)

    if isinstance(jsonable, collections.abc.Mapping):
        return {key: _floats(value) for key, value in jsonable.items()}

    if isinstance(jsonable, collections.abc.Sequence) and not isinstance(jsonable, str):
        return [_floats(item) for item in jsonable]

    return jsonable


def _submodel_metadata(jsonable: Any) -> Any:
    """
    Keep the attributes of a serialized submodel which its metadata give.

    The metadata of a submodel are the submodel without its elements. The model
    type and the default kind are left out, since the views give them differently.
    """
    assert isinstance(jsonable, collections.abc.Mapping)
    result = {
        key: value
        for key, value in jsonable.items()
        if key not in ("modelType", "submodelElements")
    }
    if result.get("kind") == "Instance":
        del result["kind"]
    return result


def _reference_keys(reference: aas_types.Reference) -> Any:
    """
    Give the keys of :paramref:`reference` from the submodel on.

    Part 2 does not say whether a reference read through a shell starts with
    the key of the shell, so we compare the keys from the submodel on.
    """
    keys = [aas_jsonization.to_jsonable(key) for key in reference.keys]
    if len(keys) > 0 and reference.keys[0].type == (
        aas_types.KeyTypes.ASSET_ADMINISTRATION_SHELL
    ):
        keys = keys[1:]
    return {"type": reference.type.value, "keys": keys}


def _content(view: View, value: Any) -> Any:
    """
    Serialize :paramref:`value` of :paramref:`view`, so that it compares by meaning.
    """
    if view is View.NORMAL:
        return _checks.canonical(value)
    if view is View.METADATA:
        return _checks.canonical(value)
    if view is View.VALUE:
        return _floats(value)
    if view is View.REFERENCE:
        return _reference_keys(value)
    return sorted(value)


def _outcome(route: Route, view: View, id_short_path: Optional[str]) -> Outcome:
    try:
        value = route.read(view, id_short_path)
    except errors.HttpError as exception:
        return Outcome(status_code=exception.response.status_code, content=None)

    return Outcome(
        status_code=200, content=json.dumps(_content(view, value), sort_keys=True)
    )


def _paths_below(instance: aas_types.Class, prefix: Optional[str]) -> List[str]:
    """
    List the ID-short paths of the children of :paramref:`instance`, at all depths.
    """
    result: List[str] = []
    children = _checks._children(instance)
    if children is None:
        return result

    for index, child in enumerate(children):
        if isinstance(instance, aas_types.SubmodelElementList):
            assert prefix is not None
            path = f"{prefix}[{index}]"
        else:
            assert isinstance(child, aas_types.Referable)
            assert child.id_short is not None
            path = child.id_short if prefix is None else f"{prefix}.{child.id_short}"

        result.append(path)
        result.extend(_paths_below(child, path))

    return result


def _derived(
    instance: aas_types.Class, id_short_path: Optional[str]
) -> Dict[View, str]:
    """
    Derive the views of :paramref:`instance` which follow from its normal view.

    The values follow from the ValueOnly format of Part 1, and the paths are
    the ones of the instance (for an element) and of all its descendants. The
    metadata are derived only for the submodel itself; the metadata of the elements
    are compared among the routes.
    """
    result: Dict[View, str] = {}

    # NOTE (mristin):
    # Operations and capabilities have no ValueOnly serialization.
    if isinstance(
        instance, (aas_types.Submodel, aas_types.SubmodelElement)
    ) and not isinstance(instance, (aas_types.Operation, aas_types.Capability)):
        # NOTE (mristin):
        # The client refuses some valid values, such as an xs:decimal which
        # a JSON number does not represent exactly, so we can not derive them.
        with contextlib.suppress(ValueError):
            result[View.VALUE] = json.dumps(
                _floats(_value_only.serialize(instance)), sort_keys=True
            )

    paths = _paths_below(instance, id_short_path)
    if id_short_path is not None:
        paths.append(id_short_path)
    result[View.PATH] = json.dumps(sorted(paths), sort_keys=True)

    return result


def _find(stored: aas_types.Submodel, id_short_path: str) -> Optional[aas_types.Class]:
    instance: aas_types.Class = stored
    for segment in _checks.segments(id_short_path):
        children = _checks._children(instance)
        if children is None:
            return None

        if segment.isdigit():
            index = int(segment)
            if index >= len(children):
                return None
            instance = children[index]
            continue

        found: Optional[aas_types.Class] = None
        for child in children:
            if isinstance(child, aas_types.Referable) and child.id_short == segment:
                found = child
        if found is None:
            return None
        instance = found

    return instance


def disagreements(routes: List[Route]) -> List[str]:
    """
    Read every view through every route, and report where they do not agree.

    The first route is the reference. Its normal view gives the elements to read,
    and the views which follow from it. Every other route must give the same
    outcome as the first one for every view of the submodel and of every element:
    the same status code, and, if the read succeeded, the same content.

    :param routes: the routes to the same submodel, as :py:func:`routes_to_submodel`
        gives
    :returns: the disagreements, empty if all the routes agree
    """
    assert len(routes) > 0
    first = routes[0]
    stored = first.read(View.NORMAL, None)
    assert isinstance(stored, aas_types.Submodel)

    result: List[str] = []

    paths: List[Optional[str]] = [None]
    paths.extend(_paths_below(stored, None))

    for id_short_path in paths:
        where = "the submodel" if id_short_path is None else repr(id_short_path)

        instance: Optional[aas_types.Class] = stored
        if id_short_path is not None:
            instance = _find(stored, id_short_path)
        assert instance is not None

        derived = _derived(instance, id_short_path)

        for view in View:
            expected = _outcome(first, view, id_short_path)

            if expected.status_code != 200:
                result.append(
                    f"{view.value} of {where} through the {first.name}: "
                    f"{expected.status_code}, although its normal view is given"
                )
            elif view in derived and expected.content != derived[view]:
                result.append(
                    f"{view.value} of {where} through the {first.name} does not "
                    f"follow from its normal view: {expected.content} instead of "
                    f"{derived[view]}"
                )

            if (
                id_short_path is None
                and view is View.METADATA
                and expected.content is not None
            ):
                got = _submodel_metadata(json.loads(expected.content))
                want = _submodel_metadata(_checks.canonical(stored))
                if got != want:
                    result.append(
                        f"{view.value} of the submodel through the {first.name} "
                        f"does not follow from its normal view: {got} instead "
                        f"of {want}"
                    )

            for route in routes[1:]:
                got_outcome = _outcome(route, view, id_short_path)
                if got_outcome != expected:
                    result.append(
                        f"{view.value} of {where}: the {route.name} gives "
                        f"{got_outcome.status_code} {got_outcome.content}, but "
                        f"the {first.name} gives {expected.status_code} "
                        f"{expected.content}"
                    )

    return result


# endregion
