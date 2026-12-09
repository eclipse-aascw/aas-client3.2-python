# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the queries in the AAS Query Language and the parsing of their results.

aas-core3.2 formalizes the query language differently from the schema ``Query``
of the OpenAPI: for example, it gives the items of a comparison as a tuple of two
operands of a single union, where the schema lists the arrays of two items per kind
of operand (strings, numbers, hexadecimals, booleans, date-times and times). Hence
we check that the two agree, so that the client sends exactly the queries which
the specification allows:

* the examples of the specification validate against the schema, are accepted by
  aas-core3.2, and are sent unchanged by the client,
* for every comparison and every pair of operands, aas-core3.2 accepts the query
  if and only if the schema does, and
* the examples together cover every class of the query language in aas-core3.2.

The parsing of the results is checked against a table of well-formed and malformed
pages, since the client has to cope with whatever the server sends.
"""

import collections.abc
import functools
import inspect
import json
import pathlib
import unittest
from typing import (
    Callable,
    Final,
    Iterator,
    List,
    Mapping,
    Optional,
    Sequence,
    Set,
    Tuple,
    Union,
)

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types
import aas_core3_2.verification as aas_verification
import jsonschema
import yaml

import dev_scripts.common as dev_scripts_common
import tests.common as tests_common
from aas_client3_2 import aas_repository
from aas_client3_2 import errors
from aas_client3_2 import http
from aas_client3_2 import pagination
from aas_client3_2 import query_results
from aas_client3_2 import submodel_repository

#: Directory with the queries copied from the specification
_EXAMPLES_DIR: Final[pathlib.Path] = tests_common.TEST_DATA_DIR / "query_language"


@functools.cache
def _validator() -> jsonschema.Draft7Validator:
    """Load the validator of the schema ``Query`` of the pinned OpenAPI."""
    path = dev_scripts_common.PART2_API_SCHEMAS_PATH
    with path.open(encoding="utf-8") as fid:
        spec = yaml.safe_load(fid)

    return jsonschema.Draft7Validator(
        {"$ref": "#/components/schemas/Query", "components": spec["components"]}
    )


def _schema_errors(jsonable: aas_jsonization.Jsonable) -> List[str]:
    return [error.message for error in _validator().iter_errors(jsonable)]


def _core_errors(query: aas_types.Query) -> List[str]:
    return [f"{error.path}: {error.cause}" for error in aas_verification.verify(query)]


def _sent_body(query: aas_types.Query) -> aas_jsonization.Jsonable:
    """Send :paramref:`query` with the client, and give the JSON body of the request."""
    transport = tests_common.FakeTransport(
        [tests_common.raw_json_response({"paging_metadata": {}, "result": []})]
    )
    server = http.Server(transport=transport, base_url=tests_common.BASE_URL)

    if query.select is aas_types.QuerySelect.ID:
        submodel_repository.query_submodel_ids(server, query)
    else:
        submodel_repository.query_submodels(server, query)

    (request,) = transport.requests
    assert isinstance(request.body, bytes)
    result: aas_jsonization.Jsonable = json.loads(request.body)
    return result


def _query_classes() -> Set[str]:
    """
    Give the names of all the classes of the query language in aas-core3.2.

    The classes are generated in a single block, from the attributes up to
    the query itself, so we take all the classes defined in between. The namespace
    of a module keeps the order of the definitions.
    """
    names = [
        name
        for name, cls in vars(aas_types).items()
        if inspect.isclass(cls)
        and issubclass(cls, aas_types.Class)
        and cls is not aas_types.Class
    ]
    first = min(
        names.index(cls.__name__)
        for cls in (
            aas_types.ClaimAttribute,
            aas_types.GlobalAttribute,
            aas_types.ReferenceAttribute,
            aas_types.DateTimeAttributeItem,
            aas_types.FieldOperand,
        )
    )
    last = names.index(aas_types.Query.__name__)

    return set(names[first : last + 1])


def _classes_in(query: aas_types.Query) -> Iterator[str]:
    yield type(query).__name__
    for instance in query.descend():
        yield type(instance).__name__


def _examples() -> List[Tuple[str, aas_jsonization.Jsonable]]:
    paths = sorted(_EXAMPLES_DIR.glob("*.json"))
    assert len(paths) > 0, f"No examples found in {_EXAMPLES_DIR}"
    return [(path.name, json.loads(path.read_text(encoding="utf-8"))) for path in paths]


# region Operands and comparisons

_DATE_TIME: Final[aas_types.DateTimeLiteral] = aas_types.DateTimeLiteral(
    date_time_val="2026-01-01T00:00:00Z"
)

#: One string value of every kind, by a short name
_STRING_OPERANDS: Final[Mapping[str, aas_types.StringValue]] = {
    "field": aas_types.FieldOperand(field="$sme.speed#value"),
    "str": aas_types.StringLiteral(str_val="x"),
    "strCast": aas_types.StringCast(str_cast=aas_types.NumberLiteral(num_val=1)),
    "attributeClaim": aas_types.AttributeOperand(
        attribute=aas_types.ClaimAttribute(claim="bpn")
    ),
    "attributeGlobal": aas_types.AttributeOperand(
        attribute=aas_types.GlobalAttribute(kind=aas_types.GlobalAttributeKind.UTC_NOW)
    ),
    "attributeReference": aas_types.AttributeOperand(
        attribute=aas_types.ReferenceAttribute(
            reference='$sm("urn:example:submodel:1")#idShort'
        )
    ),
}

#: One operand of every kind, by a short name
_OPERANDS: Final[Mapping[str, aas_types.Value]] = {
    **_STRING_OPERANDS,
    "num": aas_types.NumberLiteral(num_val=42.5),
    "numCast": aas_types.NumberCast(
        num_cast=aas_types.FieldOperand(field="$sme.speed#value")
    ),
    "dayOfWeek": aas_types.DayOfWeek(day_of_week=_DATE_TIME),
    "dayOfMonth": aas_types.DayOfMonth(
        day_of_month=aas_types.DateTimeCast(
            date_time_cast=aas_types.FieldOperand(field="$sme.time#value")
        )
    ),
    "month": aas_types.Month(
        month=aas_types.DateTimeAttributeOperand(
            attribute=aas_types.DateTimeAttributeItem(
                kind=aas_types.DateTimeGlobalAttributeKind.UTC_NOW
            )
        )
    ),
    "year": aas_types.Year(year=_DATE_TIME),
    "hex": aas_types.HexLiteral(hex_val="16#FF"),
    "hexCast": aas_types.HexCast(
        hex_cast=aas_types.FieldOperand(field="$sme.mask#value")
    ),
    "bool": aas_types.BooleanLiteral(boolean=True),
    "boolCast": aas_types.BooleanCast(
        bool_cast=aas_types.StringLiteral(str_val="true")
    ),
    "dateTime": _DATE_TIME,
    "dateTimeCast": aas_types.DateTimeCast(
        date_time_cast=aas_types.StringCast(
            str_cast=aas_types.FieldOperand(field="$sme.time#value")
        )
    ),
    "time": aas_types.TimeLiteral(time_val="12:34:56Z"),
    "timeCast": aas_types.TimeCast(time_cast=_DATE_TIME),
}

#: Comparisons over any values
_VALUE_COMPARISONS: Final[
    Sequence[
        Tuple[
            str,
            Callable[[aas_types.Value, aas_types.Value], aas_types.LogicalExpression],
        ]
    ]
] = (
    ("eq", lambda left, right: aas_types.EqualComparison(eq=(left, right))),
    ("ne", lambda left, right: aas_types.NotEqualComparison(ne=(left, right))),
    ("gt", lambda left, right: aas_types.GreaterThanComparison(gt=(left, right))),
    (
        "ge",
        lambda left, right: aas_types.GreaterThanOrEqualComparison(ge=(left, right)),
    ),
    ("lt", lambda left, right: aas_types.LessThanComparison(lt=(left, right))),
    (
        "le",
        lambda left, right: aas_types.LessThanOrEqualComparison(le=(left, right)),
    ),
)

#: Comparisons over string values
_STRING_COMPARISONS: Final[
    Sequence[
        Tuple[
            str,
            Callable[
                [aas_types.StringValue, aas_types.StringValue],
                aas_types.LogicalExpression,
            ],
        ]
    ]
] = (
    (
        "contains",
        lambda left, right: aas_types.ContainsComparison(contains=(left, right)),
    ),
    (
        "starts-with",
        lambda left, right: aas_types.StartsWithComparison(starts_with=(left, right)),
    ),
    (
        "ends-with",
        lambda left, right: aas_types.EndsWithComparison(ends_with=(left, right)),
    ),
    ("regex", lambda left, right: aas_types.RegexComparison(regex=(left, right))),
)


def _comparison_queries() -> Iterator[Tuple[str, aas_types.Query]]:
    """Give a query for every comparison and every pair of well-typed operands."""
    for name, value_comparison in _VALUE_COMPARISONS:
        for left, left_operand in _OPERANDS.items():
            for right, right_operand in _OPERANDS.items():
                yield (
                    f"{name}({left}, {right})",
                    aas_types.Query(
                        condition=value_comparison(left_operand, right_operand)
                    ),
                )

    for name, string_comparison in _STRING_COMPARISONS:
        for left, left_string in _STRING_OPERANDS.items():
            for right, right_string in _STRING_OPERANDS.items():
                yield (
                    f"{name}({left}, {right})",
                    aas_types.Query(
                        condition=string_comparison(left_string, right_string)
                    ),
                )


# endregion


def _structural_queries() -> Iterator[Tuple[str, aas_types.Query]]:
    """Give the queries which exercise the logical expressions and the filters."""
    equal = aas_types.EqualComparison(
        eq=(
            aas_types.FieldOperand(field="$sm#idShort"),
            aas_types.StringLiteral(str_val="Nameplate"),
        )
    )

    yield "boolean", aas_types.Query(condition=aas_types.BooleanLiteral(boolean=False))
    yield "select id", aas_types.Query(select=aas_types.QuerySelect.ID, condition=equal)
    yield "and", aas_types.Query(
        condition=aas_types.AndExpression(and_operands=[equal, equal, equal])
    )
    yield "or", aas_types.Query(
        condition=aas_types.OrExpression(or_operands=[equal, equal])
    )
    yield "not of not", aas_types.Query(
        condition=aas_types.NotExpression(
            not_operand=aas_types.NotExpression(not_operand=equal)
        )
    )
    yield "match", aas_types.Query(
        condition=aas_types.MatchClause(
            match_operands=[
                aas_types.EqualComparison(
                    eq=(
                        aas_types.FieldOperand(
                            field="$sme.Documents[].DocumentId#value"
                        ),
                        aas_types.StringLiteral(str_val="1"),
                    )
                ),
                aas_types.MatchClause(match_operands=[equal]),
            ]
        )
    )
    yield "filters", aas_types.Query(
        condition=equal,
        filters=[
            aas_types.QueryFilter(fragment="$sme.secret", condition=equal),
            aas_types.QueryFilter(
                fragment="$sm#semanticId.keys[]",
                condition=aas_types.BooleanLiteral(boolean=True),
            ),
        ],
    )


class TestExamplesOfTheSpecification(unittest.TestCase):
    def test_examples(self) -> None:
        for name, jsonable in _examples():
            with self.subTest(example=name):
                self.assertEqual([], _schema_errors(jsonable))

                query = aas_jsonization.query_from_jsonable(jsonable)
                self.assertEqual([], _core_errors(query))

                self.assertEqual(jsonable, _sent_body(query))


class TestAgreementWithTheSchema(unittest.TestCase):
    def assert_agree(self, query: aas_types.Query) -> None:
        jsonable = aas_jsonization.to_jsonable(query)
        core_errors = _core_errors(query)

        # NOTE (mristin):
        # We collect the messages of the schema only on a disagreement, since
        # collecting them over all the branches of the schema is slow.
        if (len(core_errors) == 0) != _validator().is_valid(jsonable):
            self.fail(
                f"aas-core3.2: {core_errors}, schema: {_schema_errors(jsonable)}, "
                f"query: {json.dumps(jsonable)}"
            )

        if len(core_errors) == 0:
            # NOTE (mristin):
            # A query which both accept has to survive the round trip through
            # aas-core3.2 and the client unchanged.
            self.assertEqual(
                jsonable,
                aas_jsonization.to_jsonable(
                    aas_jsonization.query_from_jsonable(jsonable)
                ),
            )
            self.assertEqual(jsonable, _sent_body(query))

    def test_comparisons(self) -> None:
        accepted = 0
        for name, query in _comparison_queries():
            with self.subTest(comparison=name):
                self.assert_agree(query)
                accepted += len(_core_errors(query)) == 0

        # NOTE (mristin):
        # We make sure that the agreement is not vacuous: a good part of the pairs
        # has to be accepted, and a good part refused.
        total = len(list(_comparison_queries()))
        self.assertGreater(accepted, total // 5)
        self.assertLess(accepted, total)

    def test_structures(self) -> None:
        for name, query in _structural_queries():
            with self.subTest(structure=name):
                self.assertEqual([], _core_errors(query))
                self.assert_agree(query)

    def test_too_few_operands(self) -> None:
        equal = aas_types.EqualComparison(
            eq=(
                aas_types.FieldOperand(field="$sm#idShort"),
                aas_types.StringLiteral(str_val="x"),
            )
        )
        cases: List[Tuple[str, aas_types.LogicalExpression]] = [
            ("and", aas_types.AndExpression(and_operands=[equal])),
            ("or", aas_types.OrExpression(or_operands=[equal])),
            ("match", aas_types.MatchClause(match_operands=[])),
        ]
        for name, condition in cases:
            with self.subTest(expression=name):
                query = aas_types.Query(condition=condition)
                self.assertNotEqual([], _core_errors(query))
                self.assert_agree(query)

    def test_invalid_literals_and_identifiers(self) -> None:
        cases: List[Tuple[str, aas_types.LogicalExpression]] = [
            (
                "field with an unknown attribute",
                aas_types.EqualComparison(
                    eq=(
                        aas_types.FieldOperand(field="$sm#nonsense"),
                        aas_types.StringLiteral(str_val="x"),
                    )
                ),
            ),
            (
                "hexadecimal in lower case",
                aas_types.EqualComparison(
                    eq=(
                        aas_types.FieldOperand(field="$sme.mask#value"),
                        aas_types.HexLiteral(hex_val="16#ff"),
                    )
                ),
            ),
            (
                "date-time on the 30th of February",
                aas_types.EqualComparison(
                    eq=(
                        aas_types.FieldOperand(field="$sme.time#value"),
                        aas_types.DateTimeLiteral(date_time_val="2026-02-30T00:00"),
                    )
                ),
            ),
            (
                "time with the 60th minute",
                aas_types.EqualComparison(
                    eq=(
                        aas_types.FieldOperand(field="$sme.time#value"),
                        aas_types.TimeLiteral(time_val="12:60"),
                    )
                ),
            ),
            (
                "empty string literal",
                aas_types.EqualComparison(
                    eq=(
                        aas_types.FieldOperand(field="$sm#idShort"),
                        aas_types.StringLiteral(str_val=""),
                    )
                ),
            ),
        ]
        for name, condition in cases:
            with self.subTest(case=name):
                query = aas_types.Query(condition=condition)
                self.assertNotEqual([], _core_errors(query))
                self.assert_agree(query)

    def test_invalid_fragment(self) -> None:
        query = aas_types.Query(
            condition=aas_types.BooleanLiteral(boolean=True),
            filters=[
                aas_types.QueryFilter(
                    fragment="$sm#id", condition=aas_types.BooleanLiteral(boolean=True)
                )
            ],
        )
        self.assertNotEqual([], _core_errors(query))
        self.assert_agree(query)

    def test_empty_filters(self) -> None:
        # NOTE (mristin):
        # Part 2 allows an empty array of filters: the grammar gives
        # ``"$filters" <QueryFilter>*``, the table of the grammar "Optional list of
        # filter blocks", and neither the JSON schema of Part 2 nor the OpenAPI
        # sets ``minItems``. A query with no filters leaves the data unfiltered.
        # Hence aas-core3.2 has to accept it, too.
        query = aas_types.Query(
            condition=aas_types.BooleanLiteral(boolean=True), filters=[]
        )
        self.assertEqual([], _core_errors(query))
        self.assertEqual([], _schema_errors(aas_jsonization.to_jsonable(query)))
        self.assert_agree(query)


class TestCoverage(unittest.TestCase):
    def test_all_the_classes_of_the_query_language_are_covered(self) -> None:
        covered: Set[str] = set()
        for _, jsonable in _examples():
            covered.update(_classes_in(aas_jsonization.query_from_jsonable(jsonable)))
        for _, query in _comparison_queries():
            covered.update(_classes_in(query))
        for _, query in _structural_queries():
            covered.update(_classes_in(query))

        expected = _query_classes()
        self.assertGreater(len(expected), 30)
        self.assertEqual(set(), expected - covered)


class TestNumbers(unittest.TestCase):
    def _query(self, value: float) -> aas_types.Query:
        return aas_types.Query(
            condition=aas_types.EqualComparison(
                eq=(
                    aas_types.FieldOperand(field="$sme.speed#value"),
                    aas_types.NumberLiteral(num_val=value),
                )
            )
        )

    def test_non_finite_numbers_are_refused_before_sending(self) -> None:
        for value in (float("nan"), float("inf"), float("-inf")):
            for name, query_function in [
                ("query_submodels", submodel_repository.query_submodels),
                (
                    "query_asset_administration_shells",
                    aas_repository.query_asset_administration_shells,
                ),
            ]:
                with self.subTest(value=value, function=name):
                    transport = tests_common.FakeTransport([])
                    with self.assertRaises(ValueError):
                        query_function(
                            http.Server(
                                transport=transport, base_url=tests_common.BASE_URL
                            ),
                            self._query(value),
                        )
                    self.assertEqual([], transport.requests)

    def test_numbers_are_sent_as_they_are(self) -> None:
        for value in (0, 5, -5, 42.5, 1e-7, 1e300):
            with self.subTest(value=value):
                body = _sent_body(self._query(value))
                assert isinstance(body, collections.abc.Mapping)
                self.assertEqual(value, body["$condition"]["$eq"][1]["$numVal"])


# region Results

#: A function which sends a query, and parses the page
_QueryFunction = Callable[
    [http.Server, aas_types.Query],
    Union[
        aas_types.GetSubmodelsResult,
        aas_types.GetAssetAdministrationShellsResult,
        query_results.IdsResult,
    ],
]


class _Kind:
    """Describe what a query function expects in the result."""

    def __init__(
        self,
        name: str,
        query_function: _QueryFunction,
        select: Optional[aas_types.QuerySelect],
        result_type: str,
        item: aas_jsonization.Jsonable,
        wrong_items: Sequence[aas_jsonization.Jsonable],
        paging_metadata_required: bool,
    ) -> None:
        self.name = name
        self.query_function = query_function
        self.select = select
        self.result_type = result_type
        self.item = item
        self.wrong_items = wrong_items
        self.paging_metadata_required = paging_metadata_required


def _submodel_jsonable() -> aas_jsonization.Jsonable:
    return aas_jsonization.to_jsonable(
        aas_types.Submodel(id="urn:example:submodel:1", id_short="Nameplate")
    )


def _shell_jsonable() -> aas_jsonization.Jsonable:
    return aas_jsonization.to_jsonable(
        aas_types.AssetAdministrationShell(
            id="urn:example:aas:1",
            asset_information=aas_types.AssetInformation(
                asset_kind=aas_types.AssetKind.INSTANCE,
                global_asset_id="urn:example:asset:1",
            ),
        )
    )


_KINDS: Final[Tuple[_Kind, ...]] = (
    _Kind(
        name="query_submodels",
        query_function=submodel_repository.query_submodels,
        select=None,
        result_type="Submodel",
        item=_submodel_jsonable(),
        wrong_items=["urn:example:submodel:1", 1, None, {}, [], _shell_jsonable()],
        paging_metadata_required=True,
    ),
    _Kind(
        name="query_submodel_ids",
        query_function=submodel_repository.query_submodel_ids,
        select=aas_types.QuerySelect.ID,
        result_type="Identifier",
        item="urn:example:submodel:1",
        wrong_items=[1, True, None, {}, [], _submodel_jsonable()],
        paging_metadata_required=True,
    ),
    _Kind(
        name="query_asset_administration_shells",
        query_function=aas_repository.query_asset_administration_shells,
        select=None,
        result_type="AssetAdministrationShell",
        item=_shell_jsonable(),
        wrong_items=["urn:example:aas:1", 1, None, {}, [], _submodel_jsonable()],
        paging_metadata_required=False,
    ),
    _Kind(
        name="query_asset_administration_shell_ids",
        query_function=aas_repository.query_asset_administration_shell_ids,
        select=aas_types.QuerySelect.ID,
        result_type="Identifier",
        item="urn:example:aas:1",
        wrong_items=[1, True, None, {}, [], _shell_jsonable()],
        paging_metadata_required=False,
    ),
)


def _call(
    kind: _Kind,
    response: http.Response,
) -> Union[
    aas_types.GetSubmodelsResult,
    aas_types.GetAssetAdministrationShellsResult,
    query_results.IdsResult,
]:
    return kind.query_function(
        http.Server(
            transport=tests_common.FakeTransport([response]),
            base_url=tests_common.BASE_URL,
        ),
        aas_types.Query(
            select=kind.select, condition=aas_types.BooleanLiteral(boolean=True)
        ),
    )


def _items(
    page: Union[
        aas_types.GetSubmodelsResult,
        aas_types.GetAssetAdministrationShellsResult,
        query_results.IdsResult,
    ],
) -> List[aas_jsonization.Jsonable]:
    return [
        item if isinstance(item, str) else aas_jsonization.to_jsonable(item)
        for item in page.over_result_or_empty()
    ]


def _other_result_types(kind: _Kind) -> List[aas_jsonization.Jsonable]:
    return [
        other
        for other in (
            "Submodel",
            "AssetAdministrationShell",
            "Identifier",
            "ConceptDescription",
            kind.result_type.lower(),
            "",
            1,
            None,
            [kind.result_type],
        )
        if other != kind.result_type
    ]


class TestResults(unittest.TestCase):
    def test_well_formed(self) -> None:
        for kind in _KINDS:
            cases: List[Tuple[str, aas_jsonization.Jsonable, Optional[str], int]] = [
                ("one item", {"paging_metadata": {}, "result": [kind.item]}, None, 1),
                (
                    "two items and a cursor",
                    {
                        "paging_metadata": {"cursor": "next"},
                        "result": [kind.item, kind.item],
                    },
                    "next",
                    2,
                ),
                (
                    "the result type",
                    {
                        "paging_metadata": {"resultType": kind.result_type},
                        "result": [kind.item],
                    },
                    None,
                    1,
                ),
                (
                    "the result type and a cursor",
                    {
                        "paging_metadata": {
                            "resultType": kind.result_type,
                            "cursor": "next",
                        },
                        "result": [kind.item],
                    },
                    "next",
                    1,
                ),
                ("an empty result", {"paging_metadata": {}, "result": []}, None, 0),
                # NOTE (mristin):
                # Part 2 allows the servers to add properties of their own.
                (
                    "properties of the server",
                    {
                        "paging_metadata": {
                            "cursor": "c1",
                            "totalCount": 42,
                            "resultType": kind.result_type,
                        },
                        "result": [kind.item],
                        "resultType": kind.result_type,
                        "total": 1,
                    },
                    "c1",
                    1,
                ),
                ("no result", {"paging_metadata": {}}, None, 0),
            ]
            if not kind.paging_metadata_required:
                cases.append(("no paging metadata", {"result": [kind.item]}, None, 1))

            for name, jsonable, cursor, count in cases:
                with self.subTest(function=kind.name, case=name):
                    page = _call(kind, tests_common.raw_json_response(jsonable))
                    self.assertEqual(cursor, page.paging_metadata.cursor)
                    self.assertEqual([kind.item] * count, _items(page))

    def test_content_type_with_parameters(self) -> None:
        for kind in _KINDS:
            with self.subTest(function=kind.name):
                page = _call(
                    kind,
                    http.Response(
                        status_code=200,
                        headers={"Content-Type": "application/json; charset=UTF-8"},
                        body=json.dumps(
                            {"paging_metadata": {}, "result": [kind.item]}
                        ).encode("utf-8"),
                    ),
                )
                self.assertEqual([kind.item], _items(page))

    def test_malformed(self) -> None:
        for kind in _KINDS:
            bodies: List[Tuple[str, bytes]] = [
                ("empty body", b""),
                ("not JSON", b"not json"),
                ("truncated JSON", b'{"paging_metadata": {}, "result": ['),
                ("not UTF-8", b'{"paging_metadata": {}, "result": ["\xff"]}'),
                ("NaN as an item", b'{"paging_metadata": {}, "result": [NaN]}'),
            ]

            def dumped(jsonable: aas_jsonization.Jsonable) -> bytes:
                return json.dumps(jsonable).encode("utf-8")

            jsonables: List[Tuple[str, aas_jsonization.Jsonable]] = [
                ("null", None),
                ("an array", [kind.item]),
                ("a string", "page"),
                ("a number", 1),
                ("paging metadata null", {"paging_metadata": None, "result": []}),
                ("paging metadata an array", {"paging_metadata": [], "result": []}),
                ("paging metadata a string", {"paging_metadata": "x", "result": []}),
                (
                    "cursor a number",
                    {"paging_metadata": {"cursor": 1}, "result": []},
                ),
                (
                    "cursor null",
                    {"paging_metadata": {"cursor": None}, "result": []},
                ),
                ("result null", {"paging_metadata": {}, "result": None}),
                ("result an object", {"paging_metadata": {}, "result": {}}),
                ("result a string", {"paging_metadata": {}, "result": "x"}),
                ("result a number", {"paging_metadata": {}, "result": 1}),
            ]
            if kind.paging_metadata_required:
                jsonables.append(("no paging metadata", {"result": [kind.item]}))

            jsonables.extend(
                (
                    f"result type {other!r}",
                    {"paging_metadata": {"resultType": other}, "result": []},
                )
                for other in _other_result_types(kind)
            )

            jsonables.extend(
                (
                    f"item {json.dumps(wrong_item)[:40]}",
                    {"paging_metadata": {}, "result": [kind.item, wrong_item]},
                )
                for wrong_item in kind.wrong_items
            )

            bodies.extend((name, dumped(jsonable)) for name, jsonable in jsonables)

            for name, body in bodies:
                with (
                    self.subTest(function=kind.name, case=name),
                    self.assertRaises(errors.UnexpectedResponse),
                ):
                    _call(kind, tests_common.json_response(200, body))

    def test_content_type_other_than_json(self) -> None:
        body = json.dumps({"paging_metadata": {}, "result": []}).encode("utf-8")
        for kind in _KINDS:
            for headers in (
                {"Content-Type": "text/plain"},
                {"Content-Type": "application/problem+json"},
                {},
            ):
                with (
                    self.subTest(function=kind.name, headers=headers),
                    self.assertRaises(errors.UnexpectedResponse),
                ):
                    _call(
                        kind,
                        http.Response(status_code=200, headers=headers, body=body),
                    )

    def test_status_codes(self) -> None:
        body = json.dumps({"paging_metadata": {}, "result": []}).encode("utf-8")
        for kind in _KINDS:
            for status_code, exception in [
                (400, errors.BadRequest),
                (401, errors.Unauthorized),
                (403, errors.Forbidden),
                (404, errors.NotFound),
                (201, errors.HttpError),
                (204, errors.HttpError),
                (500, errors.HttpError),
            ]:
                with (
                    self.subTest(function=kind.name, status_code=status_code),
                    self.assertRaises(exception),
                ):
                    _call(kind, tests_common.json_response(status_code, body))

    def test_identifiers_are_parsed_as_given(self) -> None:
        identifiers = ["urn:a", "https://example.com/ids/ü?x=1", " spaced ", "x" * 3000]
        for kind in _KINDS:
            if kind.select is None:
                continue

            with self.subTest(function=kind.name):
                page = _call(
                    kind,
                    tests_common.raw_json_response(
                        {"paging_metadata": {}, "result": identifiers}
                    ),
                )
                # NOTE (mristin):
                # The client does not verify the identifiers; that is the job of
                # the testing client.
                self.assertEqual(identifiers, list(page.over_result_or_empty()))

    def test_pages_of_ids_are_followed(self) -> None:
        transport = tests_common.FakeTransport(
            [
                tests_common.raw_json_response(
                    {
                        "paging_metadata": {"cursor": "2", "resultType": "Identifier"},
                        "result": ["urn:a"],
                    }
                ),
                tests_common.raw_json_response(
                    {
                        "paging_metadata": {"resultType": "Identifier"},
                        "result": ["urn:b"],
                    }
                ),
            ]
        )
        server = http.Server(transport=transport, base_url=tests_common.BASE_URL)
        query = aas_types.Query(
            select=aas_types.QuerySelect.ID,
            condition=aas_types.BooleanLiteral(boolean=True),
        )

        got = list(
            pagination.iterate(
                lambda cursor: submodel_repository.query_submodel_ids(
                    server, query, limit=1, cursor=cursor
                )
            )
        )
        self.assertEqual(["urn:a", "urn:b"], got)
        self.assertEqual(
            [
                f"{tests_common.BASE_URL}/query/submodels?limit=1",
                f"{tests_common.BASE_URL}/query/submodels?limit=1&cursor=2",
            ],
            [request.url for request in transport.requests],
        )

    def test_repeated_cursor_of_ids(self) -> None:
        page = {"paging_metadata": {"cursor": "same"}, "result": ["urn:a"]}
        transport = tests_common.FakeTransport(
            [tests_common.raw_json_response(page), tests_common.raw_json_response(page)]
        )
        server = http.Server(transport=transport, base_url=tests_common.BASE_URL)
        query = aas_types.Query(
            select=aas_types.QuerySelect.ID,
            condition=aas_types.BooleanLiteral(boolean=True),
        )

        with self.assertRaises(pagination.RepeatedCursor):
            list(
                pagination.iterate(
                    lambda cursor: aas_repository.query_asset_administration_shell_ids(
                        server, query, cursor=cursor
                    )
                )
            )


# endregion


if __name__ == "__main__":
    unittest.main()
