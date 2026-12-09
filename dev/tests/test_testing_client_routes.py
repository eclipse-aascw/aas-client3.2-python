# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the comparison of the routes to a submodel with fake routes."""

import copy
import unittest
from typing import Any, Callable, Dict, Final, Optional

import aas_core3_2.types as aas_types

import tests.common as tests_common
from aas_client3_2 import _value_only
from aas_client3_2 import errors
from aas_testing_client3_2 import routes

_SUBMODEL_ID: Final[str] = "urn:example:submodel:1"


def _submodel() -> aas_types.Submodel:
    return aas_types.Submodel(
        id=_SUBMODEL_ID,
        id_short="motor",
        submodel_elements=[
            aas_types.Property(
                id_short="speed", value_type=aas_types.DataTypeDefXSD.INT, value="5"
            ),
            aas_types.SubmodelElementCollection(
                id_short="gearbox",
                value=[
                    aas_types.Property(
                        id_short="ratio",
                        value_type=aas_types.DataTypeDefXSD.INT,
                        value="3",
                    )
                ],
            ),
        ],
    )


def _element(submodel: aas_types.Submodel, id_short_path: str) -> aas_types.Class:
    instance: aas_types.Class = submodel
    for segment in id_short_path.split("."):
        if isinstance(instance, aas_types.Submodel):
            children = list(instance.over_submodel_elements_or_empty())
        else:
            assert isinstance(instance, aas_types.SubmodelElementCollection)
            children = list(instance.over_value_or_empty())

        for child in children:
            if child.id_short == segment:
                instance = child
    return instance


def _reference(id_short_path: Optional[str]) -> aas_types.Reference:
    keys = [aas_types.Key(type=aas_types.KeyTypes.SUBMODEL, value=_SUBMODEL_ID)]
    if id_short_path is not None:
        keys.extend(
            aas_types.Key(type=aas_types.KeyTypes.SUBMODEL_ELEMENT, value=segment)
            for segment in id_short_path.split(".")
        )
    return aas_types.Reference(type=aas_types.ReferenceTypes.MODEL_REFERENCE, keys=keys)


def _paths(id_short_path: Optional[str]) -> Any:
    all_paths = ["speed", "gearbox", "gearbox.ratio"]
    if id_short_path is None:
        return all_paths
    return [path for path in all_paths if path.startswith(id_short_path)]


def _metadata(instance: aas_types.Class) -> aas_types.Class:
    if isinstance(instance, aas_types.Submodel):
        return aas_types.SubmodelMetadata(id=instance.id, id_short=instance.id_short)
    if isinstance(instance, aas_types.Property):
        return aas_types.PropertyMetadata(
            id_short=instance.id_short, value_type=instance.value_type
        )
    assert isinstance(instance, aas_types.SubmodelElementCollection)
    return aas_types.SubmodelElementCollectionMetadata(id_short=instance.id_short)


def _faithful(submodel: aas_types.Submodel) -> routes.Reader:
    """Give a reader which serves the views of :paramref:`submodel` correctly."""

    def read(view: routes.View, id_short_path: Optional[str]) -> Any:
        instance = (
            submodel if id_short_path is None else _element(submodel, id_short_path)
        )
        if view is routes.View.NORMAL:
            return copy.deepcopy(instance)
        if view is routes.View.METADATA:
            return _metadata(instance)
        if view is routes.View.VALUE:
            return _value_only.serialize(instance)  # type: ignore[arg-type]
        if view is routes.View.REFERENCE:
            return _reference(id_short_path)
        return _paths(id_short_path)

    return read


def _breaking(
    reader: routes.Reader,
    broken_view: routes.View,
    broken_path: Optional[str],
    replacement: Callable[[], Any],
) -> routes.Reader:
    def read(view: routes.View, id_short_path: Optional[str]) -> Any:
        if view is broken_view and id_short_path == broken_path:
            return replacement()
        return reader(view, id_short_path)

    return read


def _forbidden() -> Any:
    raise errors.Forbidden(tests_common.json_response(403, b'{"messages": []}'), None)


class TestDisagreements(unittest.TestCase):
    def test_faithful_routes_agree(self) -> None:
        all_routes = [
            routes.Route(name="first", read=_faithful(_submodel())),
            routes.Route(name="second", read=_faithful(_submodel())),
        ]
        self.assertEqual([], routes.disagreements(all_routes))

    def test_values_which_the_client_does_not_serialize(self) -> None:
        # NOTE (mristin):
        # The client refuses this xs:decimal, since a JSON number would round it,
        # but a server may give it rounded.
        submodel = aas_types.Submodel(
            id=_SUBMODEL_ID,
            submodel_elements=[
                aas_types.Property(
                    id_short="pi",
                    value_type=aas_types.DataTypeDefXSD.DECIMAL,
                    value="3.14159265358979323846",
                )
            ],
        )

        def read(view: routes.View, id_short_path: Optional[str]) -> Any:
            instance = (
                submodel
                if id_short_path is None
                else submodel.submodel_elements[0]  # type: ignore[index]
            )
            if view is routes.View.NORMAL:
                return copy.deepcopy(instance)
            if view is routes.View.METADATA:
                return _metadata(instance)
            if view is routes.View.VALUE:
                return (
                    {"pi": 3.141592653589793}
                    if id_short_path is None
                    else 3.141592653589793
                )
            if view is routes.View.REFERENCE:
                return _reference(id_short_path)
            return ["pi"]

        all_routes = [
            routes.Route(name="first", read=read),
            routes.Route(name="second", read=read),
        ]
        self.assertEqual([], routes.disagreements(all_routes))

    def test_a_denied_route(self) -> None:
        all_routes = [
            routes.Route(name="first", read=_faithful(_submodel())),
            routes.Route(
                name="superpath",
                read=_breaking(
                    _faithful(_submodel()),
                    routes.View.NORMAL,
                    "gearbox.ratio",
                    _forbidden,
                ),
            ),
        ]
        got = routes.disagreements(all_routes)
        self.assertEqual(1, len(got), got)
        self.assertIn("superpath gives 403", got[0])

    def test_a_route_with_another_content(self) -> None:
        changed = _submodel()
        speed = _element(changed, "speed")
        assert isinstance(speed, aas_types.Property)
        speed.value = "6"

        all_routes = [
            routes.Route(name="first", read=_faithful(_submodel())),
            routes.Route(name="second", read=_faithful(changed)),
        ]
        got = routes.disagreements(all_routes)
        views: Dict[str, int] = {}
        for disagreement in got:
            view = disagreement.split(" ", 1)[0]
            views[view] = views.get(view, 0) + 1
        self.assertEqual({"normal": 2, "$value": 2}, views, got)

    def test_values_which_do_not_follow_from_the_normal_view(self) -> None:
        all_routes = [
            routes.Route(
                name="first",
                read=_breaking(
                    _faithful(_submodel()),
                    routes.View.VALUE,
                    "speed",
                    lambda: 7,
                ),
            ),
        ]
        got = routes.disagreements(all_routes)
        self.assertEqual(1, len(got), got)
        self.assertIn("does not follow from its normal view", got[0])

    def test_reference_through_the_shell_may_start_with_the_shell(self) -> None:
        def through_the_shell() -> aas_types.Reference:
            reference = _reference("speed")
            reference.keys.insert(
                0,
                aas_types.Key(
                    type=aas_types.KeyTypes.ASSET_ADMINISTRATION_SHELL,
                    value="urn:example:aas:1",
                ),
            )
            return reference

        all_routes = [
            routes.Route(name="first", read=_faithful(_submodel())),
            routes.Route(
                name="second",
                read=_breaking(
                    _faithful(_submodel()),
                    routes.View.REFERENCE,
                    "speed",
                    through_the_shell,
                ),
            ),
        ]
        self.assertEqual([], routes.disagreements(all_routes))


if __name__ == "__main__":
    unittest.main()
