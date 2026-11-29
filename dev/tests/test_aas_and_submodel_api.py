# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the Asset Administration Shell API and the Submodel API.

Their paths are relative to the endpoint of the shell or the submodel, without the
prefixes ``/aas`` and ``/submodel``, since a registry lists that endpoint as the
address of the resource itself, and the users take it as the base URL. Repositories
serve the same operations under ``/shells/{aasIdentifier}`` and
``/submodels/{submodelIdentifier}``. Hence we check every function against its
counterpart in the repository: with the endpoint as the base URL, both build
the very same request. The counterparts are paired through the paths of their
operations in the OpenAPI, so no function is left out.
"""

import inspect
import unittest
import unittest.mock
from typing import Any, Callable, Dict, Final, List, Mapping, Optional, Tuple

import aas_core3_2.types as aas_types

import dev_scripts.openapi_conformance as conformance
import tests.common as tests_common
from aas_client3_2 import _files
from aas_client3_2 import aas
from aas_client3_2 import aas_repository
from aas_client3_2 import errors
from aas_client3_2 import http
from aas_client3_2 import submodel
from aas_client3_2 import submodel_repository

#: Identifier of the example shell; it contains characters which need encoding
_AAS_ID: Final[str] = "https://example.com/ids/aas/1?x=ü"

#: Identifier of the example submodel; it contains characters which need encoding
_SUBMODEL_ID: Final[str] = "https://example.com/ids/sm/1?x=ü"

_AAS_ENDPOINT: Final[str] = (
    f"{tests_common.BASE_URL}/shells/{http.encode_base64url(_AAS_ID)}"
)

_SUBMODEL_ENDPOINT: Final[str] = (
    f"{tests_common.BASE_URL}/submodels/{http.encode_base64url(_SUBMODEL_ID)}"
)


def _property() -> aas_types.Property:
    return aas_types.Property(
        id_short="speed", value_type=aas_types.DataTypeDefXSD.INT, value="5"
    )


def _operation_request(annotation: str) -> Any:
    if "AsyncValueOnly" in annotation:
        return aas_types.OperationRequestAsyncValueOnly(
            client_timeout_duration="PT1S", input_arguments={"count": 5}
        )
    if "ValueOnly" in annotation:
        return aas_types.OperationRequestValueOnly(input_arguments={"count": 5})
    if "Async" in annotation:
        return aas_types.OperationRequestAsync(
            client_timeout_duration="PT1S",
            input_arguments=[aas_types.OperationVariable(value=_property())],
        )
    return aas_types.OperationRequest(
        input_arguments=[aas_types.OperationVariable(value=_property())]
    )


def _arguments() -> Mapping[str, Callable[[str], Any]]:
    """Give the example argument, by the name of the parameter and its annotation."""
    return {
        "aas_identifier": lambda _: _AAS_ID,
        "submodel_identifier": lambda _: _SUBMODEL_ID,
        "id_short_path": lambda _: "motor.list[0]",
        "handle_id": lambda _: "handle/1",
        "asset_administration_shell": lambda _: aas_types.AssetAdministrationShell(
            id=_AAS_ID,
            asset_information=aas_types.AssetInformation(
                asset_kind=aas_types.AssetKind.INSTANCE,
                global_asset_id="urn:example:asset:1",
            ),
        ),
        "asset_information": lambda _: aas_types.AssetInformation(
            asset_kind=aas_types.AssetKind.TYPE, global_asset_id="urn:example:asset:1"
        ),
        "submodel_reference": lambda _: aas_types.Reference(
            type=aas_types.ReferenceTypes.MODEL_REFERENCE,
            keys=[aas_types.Key(type=aas_types.KeyTypes.SUBMODEL, value=_SUBMODEL_ID)],
        ),
        "submodel": lambda _: aas_types.Submodel(
            id=_SUBMODEL_ID, id_short="motor", submodel_elements=[_property()]
        ),
        "submodel_element": lambda _: _property(),
        "submodel_metadata": lambda _: aas_types.SubmodelMetadata(
            id=_SUBMODEL_ID, id_short="motor"
        ),
        "submodel_element_metadata": lambda _: aas_types.PropertyMetadata(
            id_short="speed", value_type=aas_types.DataTypeDefXSD.INT
        ),
        "operation_request": _operation_request,
        "file": lambda _: b"some content",
        "content": lambda _: b"some content",
        "file_name": lambda _: "manual.pdf",
        "content_type": lambda _: "application/pdf",
        "limit": lambda _: 7,
        "cursor": lambda _: "abc",
        "level": lambda _: aas_types.Level.CORE,
        "extent": lambda _: aas_types.Extent.WITH_BLOB_VALUE,
    }


def _keyword_names(function: Callable[..., Any]) -> List[str]:
    return [
        parameter.name
        for parameter in inspect.signature(function).parameters.values()
        if parameter.kind is inspect.Parameter.KEYWORD_ONLY
    ]


def _call_arguments(
    function: Callable[..., Any], keyword_names: List[str]
) -> Tuple[List[Any], Dict[str, Any]]:
    """Give the example arguments of :paramref:`function` after the base URL."""
    arguments = _arguments()
    positional: List[Any] = []
    keywords: Dict[str, Any] = {}
    for parameter in list(inspect.signature(function).parameters.values())[1:]:
        value = arguments[parameter.name](str(parameter.annotation))
        if parameter.kind is inspect.Parameter.KEYWORD_ONLY:
            if parameter.name in keyword_names:
                keywords[parameter.name] = value
        else:
            positional.append(value)
    return positional, keywords


def _body(request: http.Request) -> Optional[bytes]:
    if request.body is None or isinstance(request.body, bytes):
        return request.body
    return b"".join(request.body)


def _counterparts(
    api_prefix: str, repository_prefix: str, api_module: str, repository_module: str
) -> List[Tuple[str, str]]:
    """Pair the functions of the API with those of the repository by their paths."""
    by_operation = {
        (recording.implementation.module, recording.implementation.operation_id): (
            recording.implementation.name
        )
        for recording in conformance.record_all()
    }
    operations = conformance.load_operations()
    by_method_path = {
        (operation.method, operation.path): operation
        for operation in operations.values()
    }

    pairs: List[Tuple[str, str]] = []
    for (module, operation_id), name in sorted(by_operation.items()):
        if module != api_module:
            continue

        operation = operations[operation_id]
        counterpart = by_method_path[
            (operation.method, repository_prefix + operation.path[len(api_prefix) :])
        ]
        pairs.append(
            (name, by_operation[(repository_module, counterpart.operation_id)])
        )

    return pairs


class _Case(unittest.TestCase):
    def check_same_requests(
        self,
        api: Any,
        repository: Any,
        endpoint: str,
        identifier: str,
        pairs: List[Tuple[str, str]],
    ) -> None:
        # NOTE (mristin):
        # We fix the boundary of the multipart bodies, so that the requests of
        # the uploads are comparable.
        with unittest.mock.patch.object(
            _files, "new_boundary", return_value="boundary"
        ):
            for api_name, repository_name in pairs:
                with self.subTest(function=api_name):
                    api_build = getattr(api, f"_build_{api_name}")
                    repository_build = getattr(repository, f"_build_{repository_name}")

                    # NOTE (mristin):
                    # We set only the query parameters which both have. Those of
                    # only one of them are tested separately.
                    shared = sorted(
                        set(_keyword_names(api_build))
                        & set(_keyword_names(repository_build))
                    )
                    positional, keywords = _call_arguments(api_build, shared)

                    api_request = api_build(endpoint, *positional, **keywords)
                    repository_request = repository_build(
                        tests_common.BASE_URL, identifier, *positional, **keywords
                    )

                    self.assertEqual(repository_request.method, api_request.method)
                    self.assertEqual(repository_request.url, api_request.url)
                    self.assertEqual(repository_request.headers, api_request.headers)
                    self.assertEqual(_body(repository_request), _body(api_request))


class TestAssetAdministrationShellAPI(_Case):
    def test_same_requests_as_the_repository(self) -> None:
        pairs = _counterparts(
            "/aas", "/shells/{aasIdentifier}", "aas", "aas_repository"
        )
        self.assertEqual(48, len(pairs))
        self.check_same_requests(aas, aas_repository, _AAS_ENDPOINT, _AAS_ID, pairs)

    def test_query_parameters_which_the_repository_does_not_have(self) -> None:
        request = aas._build_get_all_submodel_elements_value_only(
            _AAS_ENDPOINT, _SUBMODEL_ID, extent=aas_types.Extent.WITH_BLOB_VALUE
        )
        self.assertTrue(request.url.endswith("/$value?extent=withBlobValue"))

        request = aas._build_patch_submodel_element_value_by_path_metadata(
            _AAS_ENDPOINT,
            _SUBMODEL_ID,
            "speed",
            aas_types.PropertyMetadata(
                id_short="speed", value_type=aas_types.DataTypeDefXSD.INT
            ),
            level=aas_types.Level.CORE,
        )
        self.assertTrue(request.url.endswith("/speed/$metadata?level=core"))

    def test_query_parameters_which_only_the_repository_has(self) -> None:
        self.assertNotIn("extent", _keyword_names(aas.get_all_submodel_elements_path))
        self.assertNotIn(
            "extent", _keyword_names(aas.get_submodel_element_by_path_value_only)
        )

    def test_the_endpoint_is_the_shell(self) -> None:
        transport = tests_common.FakeTransport(
            [
                tests_common.respond(
                    aas_types.AssetAdministrationShell(
                        id=_AAS_ID,
                        asset_information=aas_types.AssetInformation(
                            asset_kind=aas_types.AssetKind.INSTANCE,
                            global_asset_id="urn:example:asset:1",
                        ),
                    )
                )
            ]
        )
        got = aas.get_asset_administration_shell(
            http.Server(transport=transport, base_url=_AAS_ENDPOINT + "/")
        )
        self.assertEqual(_AAS_ID, got.id)
        self.assertEqual([_AAS_ENDPOINT], [r.url for r in transport.requests])

    def test_put_submodel_by_id_only_replaces(self) -> None:
        aas._parse_put_submodel_by_id(tests_common.no_content())
        with self.assertRaises(errors.HttpError):
            aas._parse_put_submodel_by_id(
                tests_common.respond(aas_types.Submodel(id=_SUBMODEL_ID), 201)
            )


class TestSubmodelAPI(_Case):
    def test_same_requests_as_the_repository(self) -> None:
        pairs = _counterparts(
            "/submodel",
            "/submodels/{submodelIdentifier}",
            "submodel",
            "submodel_repository",
        )
        self.assertEqual(36, len(pairs))
        self.check_same_requests(
            submodel, submodel_repository, _SUBMODEL_ENDPOINT, _SUBMODEL_ID, pairs
        )

    def test_the_endpoint_is_the_submodel(self) -> None:
        transport = tests_common.FakeTransport(
            [tests_common.respond(aas_types.Submodel(id=_SUBMODEL_ID))]
        )
        got = submodel.get_submodel(
            http.Server(transport=transport, base_url=_SUBMODEL_ENDPOINT),
            level=aas_types.Level.CORE,
        )
        self.assertEqual(_SUBMODEL_ID, got.id)
        self.assertEqual(
            [_SUBMODEL_ENDPOINT + "?level=core"], [r.url for r in transport.requests]
        )

    def test_put_submodel_only_replaces(self) -> None:
        submodel._parse_put_submodel(tests_common.no_content())
        with self.assertRaises(errors.HttpError):
            submodel._parse_put_submodel(
                tests_common.respond(aas_types.Submodel(id=_SUBMODEL_ID), 201)
            )


if __name__ == "__main__":
    unittest.main()
