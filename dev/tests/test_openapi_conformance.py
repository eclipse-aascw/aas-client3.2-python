# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Check the client against the pinned OpenAPI.

The checks come in two parts. The static part is here, and the dynamic part lives in
:py:mod:`dev_scripts.openapi_conformance`, which also loads the operations of
the OpenAPI for both.

The static part inspects the signatures and the docstrings of the public functions
of the client and of the testing client, without calling them. Every public
function of an API module states the operation it implements in its docstring, and
we check that

* the operation exists, with the same method and path,
* the name of the function is derived from the operation ID, or is a variant next
  to the function named so,
* the positional parameters after the server are the path parameters, in order,
* the keyword-only parameters are exactly the query parameters, except those which
  allow only a single value (such as the deprecated ``level`` of
  ``GetAllSubmodels-Reference``), which the client omits, and the fields of
  a multipart body with the attributes of its part, and
* the testing client mirrors the client, by the names and the parameters of
  the functions.

The dynamic part calls every public function of the client on a recording
transport, and checks the recorded requests against the OpenAPI. We also give it
functions which break the conventions on purpose, each in one way, to be sure that
it reports them.

The API modules are discovered, not listed, and the check that the operations are
in the right modules is done by the dynamic part, on the API groups (the tags) of
the OpenAPI.
"""

import importlib
import inspect
import re
import types
import unittest
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

import aas_core3_2.types as aas_types
import aas_testing_client3_2

import dev_scripts.openapi_conformance as conformance
from aas_client3_2 import async_bulk
from aas_client3_2 import http

_Operations = Dict[str, conformance.Operation]

# region Static


def _query_parameters(operation: conformance.Operation) -> Set[str]:
    """List the query parameters which the client takes as keyword arguments."""
    return {
        parameter.name
        for parameter in operation.parameters.values()
        if parameter.location == "query" and not _is_single_value(parameter)
    }


def _single_value_parameters(operation: conformance.Operation) -> Set[str]:
    """List the query parameters which allow only a single value."""
    return {
        parameter.name
        for parameter in operation.parameters.values()
        if parameter.location == "query" and _is_single_value(parameter)
    }


def _is_single_value(parameter: conformance.Parameter) -> bool:
    return len(parameter.schema.get("enum", [None, None])) == 1


def _modules() -> List[types.ModuleType]:
    """
    List the API modules of the client and the corresponding modules of the testing
    client.

    The API modules are the modules whose public functions implement operations.
    The testing client mirrors them by name, which ``test_testing_client_mirrors``
    checks.
    """
    client_modules = conformance.api_modules()
    testing_modules = [
        importlib.import_module(
            f"{aas_testing_client3_2.__name__}.{module.__name__.split('.')[-1]}"
        )
        for module in client_modules
    ]
    return client_modules + testing_modules


def _is_variant_name(name: str, canonical: str) -> bool:
    """
    Check that :paramref:`name` is a variant of the function named
    :paramref:`canonical`.

    A few functions implement an operation in a variant, besides the function named
    after the operation: the identifiers of the query results, such as
    ``query_submodel_ids`` of ``query_submodels``, and the description with all
    the profiles as strings, ``get_self_description_profiles`` of
    ``get_self_description``. A variant extends the name of the function in
    the singular by a suffix, so that it reads next to it.
    """
    stem = canonical.removesuffix("s")
    return name != canonical and name.startswith(stem + "_")


def _snake_case(operation_id: str) -> str:
    """
    Derive the name of the function from the operation ID.

    The suffix of the API after the underscore, such as ``_AasRepository``, is
    dropped, since the module tells the API.
    """
    without_suffix = re.sub(r"_[A-Za-z]+$", "", operation_id)
    words: List[str] = []
    for part in without_suffix.split("-"):
        words.extend(
            re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|[0-9]+", part)
        )
    return "_".join(word.lower() for word in words)


def _camel_case(name: str) -> str:
    head, *tail = name.split("_")
    return head + "".join(word.capitalize() for word in tail)


def _parameters(function: Any) -> List[Tuple[str, str, str]]:
    """Describe the parameters of :paramref:`function` by name, kind and default."""
    return [
        (parameter.name, str(parameter.kind), repr(parameter.default))
        for parameter in inspect.signature(function).parameters.values()
    ]


def _public_functions(
    module: types.ModuleType,
) -> List[Tuple[str, Any]]:
    return [
        (name, function)
        for name, function in inspect.getmembers(module, inspect.isfunction)
        if not name.startswith("_") and function.__module__ == module.__name__
    ]


class TestStaticConformance(unittest.TestCase):
    """Inspect the signatures and the docstrings, without calling the functions."""

    operations: _Operations

    @classmethod
    def setUpClass(cls) -> None:
        cls.operations = conformance.load_operations()

    def test_public_functions(self) -> None:
        for module in _modules():
            functions = _public_functions(module)
            names = {name for name, _ in functions}
            for name, function in functions:
                with self.subTest(module=module.__name__, function=name):
                    self.check(name, function, names)

    def test_testing_client_mirrors_the_client(self) -> None:
        for module in conformance.api_modules():
            short_name = module.__name__.split(".")[-1]
            testing_module = importlib.import_module(
                f"{aas_testing_client3_2.__name__}.{short_name}"
            )
            client_functions = dict(_public_functions(module))
            testing_functions = dict(_public_functions(testing_module))

            with self.subTest(module=short_name):
                self.assertEqual(sorted(client_functions), sorted(testing_functions))

            for name in sorted(set(client_functions) & set(testing_functions)):
                with self.subTest(module=short_name, function=name):
                    self.assertEqual(
                        _parameters(client_functions[name]),
                        _parameters(testing_functions[name]),
                    )

    def test_sequential_testing_client_mirrors_the_client(self) -> None:
        self.check_mirror("sequential")

    def test_concurrent_testing_client_mirrors_the_client(self) -> None:
        self.check_mirror("concurrent")

    def check_mirror(self, subpackage: str) -> None:
        for module in conformance.api_modules():
            short_name = module.__name__.split(".")[-1]
            base_name = f"{aas_testing_client3_2.__name__}.{short_name}"
            mirror_name = f"{aas_testing_client3_2.__name__}.{subpackage}.{short_name}"

            with self.subTest(module=short_name):
                mirror_module = importlib.import_module(mirror_name)

                # NOTE (mristin):
                # The operations which the subpackage does not change are
                # re-exported from the testing client as they are, so they count
                # as well.
                mirror_functions = {
                    name: function
                    for name, function in inspect.getmembers(
                        mirror_module, inspect.isfunction
                    )
                    if not name.startswith("_")
                    and function.__module__ in (base_name, mirror_name)
                }
                client_functions = dict(_public_functions(module))

                self.assertEqual(sorted(client_functions), sorted(mirror_functions))

                for name in sorted(set(client_functions) & set(mirror_functions)):
                    with self.subTest(module=short_name, function=name):
                        self.assertEqual(
                            _parameters(client_functions[name]),
                            _parameters(mirror_functions[name]),
                        )

    def check(self, name: str, function: Any, names_in_module: Set[str]) -> None:
        matches = list(
            conformance.IMPLEMENTS_RE.finditer(inspect.getdoc(function) or "")
        )
        self.assertEqual(1, len(matches), "Expected exactly one :implements: field")
        (match,) = matches

        operation_id = match.group("operation_id")
        self.assertIn(operation_id, self.operations)
        operation = self.operations[operation_id]

        self.assertEqual(operation.method, match.group("method"))
        self.assertEqual(operation.path, match.group("path"))

        canonical = _snake_case(operation_id)
        if name != canonical:
            self.assertTrue(
                _is_variant_name(name, canonical) and canonical in names_in_module,
                f"Expected the name {canonical}, or the name of a variant next to it",
            )

        signature = inspect.signature(function)
        parameters = list(signature.parameters.values())
        self.assertEqual("server", parameters[0].name)

        path_parameters = [
            _snake_case_parameter(segment)
            for segment in re.findall(r"\{([^}]+)\}", operation.path)
        ]
        positional = [
            parameter.name
            for parameter in parameters[1:]
            if parameter.kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
        ]
        self.assertEqual(path_parameters, positional[: len(path_parameters)])

        keyword_only = {
            _camel_case(parameter.name)
            for parameter in parameters
            if parameter.kind is inspect.Parameter.KEYWORD_ONLY
        }
        # NOTE (mristin):
        # The format of the serialization is an input of the operation in Part 2
        # (``serializationFormat``), but the HTTP API maps it to the header Accept,
        # not to a query parameter.
        keyword_only -= {"serializationFormat"}

        if len(operation.multipart_fields) > 0:
            # NOTE (mristin):
            # The file name and the content type of an upload are not fields of
            # the multipart body, but attributes of its part ``file``: the
            # ``filename`` of its ``Content-Disposition``, and its ``Content-Type``.
            keyword_only -= {"fileName", "contentType"}

        self.assertEqual(
            _query_parameters(operation),
            keyword_only - operation.multipart_fields,
            f"omitted single-value parameters: {sorted(_single_value_parameters(operation))}",
        )


def _snake_case_parameter(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


# endregion

# region Dynamic


def _send(
    server: http.Server,
    method: str,
    path: str,
    query: Optional[List[Tuple[str, str]]] = None,
    body: Optional[bytes] = None,
    accept: str = "application/json",
) -> None:
    headers = {"Accept": accept}
    if body is not None:
        headers["Content-Type"] = "application/json"
    http.send(
        server.transport,
        http.Request(
            method=method,
            url=http.build_url(server.base_url, path, query or []),
            headers=headers,
            body=body,
        ),
    )


def _encoded(text: str) -> str:
    return http.encode_base64url(text)


# NOTE (mristin):
# The following functions break the conventions on purpose, each in one way, so
# that we see that the cross-check reports it. The correct counterparts are
# in ``aas_client3_2.submodel_repository`` and ``aas_client3_2.serialization``.


def get_submodel_by_id_with_a_wrong_path(
    server: http.Server, submodel_identifier: str
) -> aas_types.Submodel:
    """
    Get the submodel.

    :implements GetSubmodelById: ``GET /submodels/{submodelIdentifier}``
    """
    _send(server, "GET", "/submodel/" + _encoded(submodel_identifier))
    raise AssertionError("Unreachable")


def get_submodel_by_id_with_a_wrong_method(
    server: http.Server, submodel_identifier: str
) -> aas_types.Submodel:
    """
    Get the submodel.

    :implements GetSubmodelById: ``GET /submodels/{submodelIdentifier}``
    """
    _send(server, "POST", "/submodels/" + _encoded(submodel_identifier))
    raise AssertionError("Unreachable")


def get_submodel_by_id_without_encoding(
    server: http.Server, submodel_identifier: str
) -> aas_types.Submodel:
    """
    Get the submodel.

    :implements GetSubmodelById: ``GET /submodels/{submodelIdentifier}``
    """
    _send(server, "GET", "/submodels/" + submodel_identifier)
    raise AssertionError("Unreachable")


def get_submodel_by_id_with_an_unknown_query_parameter(
    server: http.Server, submodel_identifier: str, *, depth: Optional[str] = None
) -> aas_types.Submodel:
    """
    Get the submodel.

    :implements GetSubmodelById: ``GET /submodels/{submodelIdentifier}``
    """
    _send(
        server,
        "GET",
        "/submodels/" + _encoded(submodel_identifier),
        [("depth", depth or "")],
    )
    raise AssertionError("Unreachable")


def get_submodel_by_id_with_an_invalid_level(
    server: http.Server, submodel_identifier: str
) -> aas_types.Submodel:
    """
    Get the submodel.

    :implements GetSubmodelById: ``GET /submodels/{submodelIdentifier}``
    """
    _send(
        server,
        "GET",
        "/submodels/" + _encoded(submodel_identifier),
        [("level", "Deep")],
    )
    raise AssertionError("Unreachable")


def generate_serialization_by_ids_without_encoding(
    server: http.Server, *, aas_ids: Optional[List[str]] = None
) -> aas_types.Environment:
    """
    Serialize.

    :implements GenerateSerializationByIds: ``GET /serialization``
    """
    _send(
        server,
        "GET",
        "/serialization",
        [("aasIds", aas_id) for aas_id in aas_ids or []],
        accept="application/xml",
    )
    raise AssertionError("Unreachable")


def generate_serialization_by_ids_with_an_unknown_media_type(
    server: http.Server,
) -> aas_types.Environment:
    """
    Serialize.

    :implements GenerateSerializationByIds: ``GET /serialization``
    """
    _send(server, "GET", "/serialization", accept="application/aasx+xml")
    raise AssertionError("Unreachable")


def post_submodel_without_a_body(
    server: http.Server, submodel: aas_types.Submodel
) -> aas_types.Submodel:
    """
    Create the submodel.

    :implements PostSubmodel: ``POST /submodels``
    """
    _send(server, "POST", "/submodels")
    raise AssertionError("Unreachable")


def delete_submodel_by_id_with_a_body(
    server: http.Server, submodel_identifier: str
) -> None:
    """
    Delete the submodel.

    :implements DeleteSubmodelById: ``DELETE /submodels/{submodelIdentifier}``
    """
    _send(server, "DELETE", "/submodels/" + _encoded(submodel_identifier), body=b"{}")


def get_submodel_by_id_with_a_wrong_return_type(
    server: http.Server, submodel_identifier: str
) -> aas_types.AssetAdministrationShell:
    """
    Get the submodel.

    :implements GetSubmodelById: ``GET /submodels/{submodelIdentifier}``
    """
    _send(server, "GET", "/submodels/" + _encoded(submodel_identifier))
    raise AssertionError("Unreachable")


def get_submodel_by_id_which_fails_before_sending(
    server: http.Server, submodel_identifier: str
) -> aas_types.Submodel:
    """
    Get the submodel.

    :implements GetSubmodelById: ``GET /submodels/{submodelIdentifier}``
    """
    raise ValueError("Failed before sending")


def get_submodel_by_id_of_an_unknown_operation(
    server: http.Server, submodel_identifier: str
) -> aas_types.Submodel:
    """
    Get the submodel.

    :implements GetSubmodelByIdentifier: ``GET /submodels/{submodelIdentifier}``
    """
    _send(server, "GET", "/submodels/" + _encoded(submodel_identifier))
    raise AssertionError("Unreachable")


def get_asset_information_without_the_shell(
    server: http.Server, aas_identifier: str
) -> aas_types.AssetInformation:
    """
    Get the asset information, but forget the shell in the path.

    The recorded path is a suffix of the declared one, so it must not be taken
    for a path relative to an endpoint.

    :implements GetAssetInformation_AasRepository: ``GET /shells/{aasIdentifier}/asset-information``
    """
    _send(server, "GET", "/asset-information")
    raise AssertionError("Unreachable")


def get_asset_information_relative_to_the_endpoint(
    server: http.Server,
) -> aas_types.AssetInformation:
    """
    Get the asset information relative to the endpoint of the shell.

    :implements GetAssetInformation: ``GET /aas/asset-information``
    """
    _send(server, "GET", "/asset-information")
    raise AssertionError("Unreachable")


def get_operation_async_status_with_the_bulk_status(
    server: http.Server, submodel_identifier: str, id_short_path: str, handle_id: str
) -> async_bulk.BulkStatus:
    """
    Get the status, but give it as the status of a bulk operation.

    The bulk status deviates on purpose only for ``BulkGetAsyncStatus``.

    :implements GetOperationAsyncStatus_SubmodelRepository: ``GET /submodels/{submodelIdentifier}/submodel-elements/{idShortPath}/operation-status/{handleId}``
    """
    _send(
        server,
        "GET",
        f"/submodels/{_encoded(submodel_identifier)}/submodel-elements/"
        f"{id_short_path}/operation-status/{handle_id}",
    )
    raise AssertionError("Unreachable")


def _implementation(
    function: Callable[..., object],
) -> conformance.Implementation:
    match = conformance.IMPLEMENTS_RE.search(inspect.getdoc(function) or "")
    assert match is not None
    return conformance.Implementation(
        module="broken",
        name=function.__name__,
        function=function,
        operation_id=match.group("operation_id"),
        method=match.group("method"),
        path=match.group("path"),
    )


class TestDynamicConformance(unittest.TestCase):
    """Call the functions, and check the requests which they send."""

    operations: _Operations
    recordings: List[conformance.Recording]

    @classmethod
    def setUpClass(cls) -> None:
        cls.operations = conformance.load_operations()
        cls.recordings = conformance.record_all()

    def test_all_functions_agree_with_the_openapi(self) -> None:
        self.assertEqual([], conformance.check_all(self.recordings, self.operations))

    def test_every_api_module_is_recorded(self) -> None:
        self.assertEqual(
            {
                "aas",
                "aas_registry",
                "aas_repository",
                "aasx_file_server",
                "async_bulk",
                "concept_description_repository",
                "description",
                "discovery",
                "serialization",
                "submodel",
                "submodel_registry",
                "submodel_repository",
            },
            {recording.implementation.module for recording in self.recordings},
        )

    def test_every_operation_is_implemented(self) -> None:
        self.assertEqual(
            [],
            [
                operation.operation_id
                for operation in conformance.missing_operations(
                    self.recordings, self.operations
                )
            ],
        )

    def assert_reported(
        self, function: Callable[..., object], expected_error: str
    ) -> None:
        errors = conformance.check(
            conformance.record(_implementation(function)), self.operations
        )
        self.assertTrue(
            any(expected_error in error for error in errors),
            f"Expected an error with {expected_error!r}, but got: {errors}",
        )

    def test_reports_a_wrong_path(self) -> None:
        self.assert_reported(
            get_submodel_by_id_with_a_wrong_path,
            "Expected the path /submodels/{submodelIdentifier}, "
            "but got /submodel/{submodelIdentifier}",
        )

    def test_reports_a_wrong_method(self) -> None:
        self.assert_reported(
            get_submodel_by_id_with_a_wrong_method,
            "Expected the method GET, but got POST",
        )

    def test_reports_a_path_parameter_without_encoding(self) -> None:
        self.assert_reported(
            get_submodel_by_id_without_encoding,
            "Expected the path parameter submodelIdentifier base64url-encoded, "
            "but got it as it is",
        )

    def test_reports_an_unknown_query_parameter(self) -> None:
        self.assert_reported(
            get_submodel_by_id_with_an_unknown_query_parameter,
            "The query parameter depth is not in the OpenAPI",
        )

    def test_reports_a_value_outside_of_the_enumeration(self) -> None:
        self.assert_reported(
            get_submodel_by_id_with_an_invalid_level,
            "Query parameter level: expected one of ['deep', 'core'], "
            "but got 'Deep'",
        )

    def test_reports_a_query_parameter_without_encoding(self) -> None:
        self.assert_reported(
            generate_serialization_by_ids_without_encoding,
            "Query parameter aasIds: expected",
        )

    def test_reports_an_unknown_media_type_in_accept(self) -> None:
        self.assert_reported(
            generate_serialization_by_ids_with_an_unknown_media_type,
            "Accept gives application/aasx+xml, which is not among the media types",
        )

    def test_reports_a_missing_body(self) -> None:
        self.assert_reported(
            post_submodel_without_a_body,
            "The OpenAPI defines a request body, but we sent none",
        )

    def test_reports_an_unexpected_body(self) -> None:
        self.assert_reported(
            delete_submodel_by_id_with_a_body,
            "The OpenAPI defines no request body, but we sent one",
        )

    def test_reports_a_wrong_return_type(self) -> None:
        self.assert_reported(
            get_submodel_by_id_with_a_wrong_return_type,
            "but got AssetAdministrationShell",
        )

    def test_reports_a_failure_before_sending(self) -> None:
        self.assert_reported(
            get_submodel_by_id_which_fails_before_sending,
            "The function failed before sending: ValueError('Failed before sending')",
        )

    def test_reports_a_path_without_its_prefix(self) -> None:
        self.assert_reported(
            get_asset_information_without_the_shell,
            "Expected the path /shells/{aasIdentifier}/asset-information, "
            "but got /asset-information",
        )

    def test_infers_the_prefix_of_an_endpoint(self) -> None:
        recording = conformance.record(
            _implementation(get_asset_information_relative_to_the_endpoint)
        )
        self.assertEqual("/aas", recording.endpoint_prefix)
        self.assertEqual([], conformance.check(recording, self.operations))

    def test_reports_a_module_relative_to_different_endpoints(self) -> None:
        recordings = [
            conformance.record(
                _implementation(get_asset_information_relative_to_the_endpoint)
            ),
            conformance.record(_implementation(get_submodel_by_id_with_a_wrong_path)),
        ]
        errors = conformance.check_all(recordings, self.operations)
        self.assertIn(
            "The functions of the module broken are relative to different "
            "endpoints: ['', '/aas']",
            errors,
        )

    def test_reports_an_api_split_over_modules(self) -> None:
        moved = conformance.record(
            _implementation(get_asset_information_without_the_shell)
        )
        errors = conformance.check_all([*self.recordings, moved], self.operations)
        self.assertIn(
            "The operations of the API 'Asset Administration Shell Repository API' "
            "are implemented in more than one module: ['aas_repository', 'broken']",
            errors,
        )

    def test_reports_a_deviation_of_another_operation(self) -> None:
        self.assert_reported(
            get_operation_async_status_with_the_bulk_status,
            "but got BulkStatus",
        )

    def test_reports_an_unknown_operation(self) -> None:
        self.assert_reported(
            get_submodel_by_id_of_an_unknown_operation,
            "The operation GetSubmodelByIdentifier is not in the OpenAPI",
        )


# endregion


if __name__ == "__main__":
    unittest.main()
