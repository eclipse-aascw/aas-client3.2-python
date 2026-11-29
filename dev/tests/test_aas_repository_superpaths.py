# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations on the submodels through the Asset Administration Shell Repository.

The operations on a submodel at
``/shells/{aasIdentifier}/submodels/{submodelIdentifier}`` mirror those of the Submodel
Repository at ``/submodels/{submodelIdentifier}``, and share their implementation in
:py:mod:`aas_client3_2._submodel_operations`; only the thin public functions differ,
each named after its own operation ID. Hence we check every variant against its
counterpart: with the same arguments, both build the same request, except for the prefix
of the path, and both parse the same response to the same result. The requests of the
variants are also recorded as golden files.
"""

import inspect
import io
import re
import unittest
import unittest.mock
from typing import Any, Callable, Dict, Final, List, Mapping, Optional, Tuple

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

import tests.common as tests_common
from aas_client3_2 import _files
from aas_client3_2 import aas_repository
from aas_client3_2 import http
from aas_client3_2 import submodel_repository

#: Identifier of the example shell
_AAS_ID: Final[str] = "urn:example:aas:1"

#: Identifier of the example submodel; it contains characters which need encoding
_SUBMODEL_ID: Final[str] = "https://example.com/ids/sm/1?x=ü"

#: Pairs of the functions of the Submodel Repository and their variants in
#: the Asset Administration Shell Repository
_VARIANTS: Final[Tuple[Tuple[str, str], ...]] = (
    ("get_submodel_by_id", "get_submodel_by_id"),
    ("put_submodel_by_id", "put_submodel_by_id"),
    ("patch_submodel_by_id", "patch_submodel"),
    ("delete_submodel_by_id", "delete_submodel_by_id"),
    ("get_submodel_by_id_metadata", "get_submodel_by_id_metadata"),
    ("patch_submodel_by_id_metadata", "patch_submodel_by_id_metadata"),
    ("get_submodel_by_id_value_only", "get_submodel_by_id_value_only"),
    ("patch_submodel_by_id_value_only", "patch_submodel_by_id_value_only"),
    ("get_submodel_by_id_reference", "get_submodel_by_id_reference"),
    ("get_submodel_by_id_path", "get_submodel_by_id_path"),
    ("get_all_submodel_elements", "get_all_submodel_elements"),
    ("post_submodel_element", "post_submodel_element"),
    ("get_all_submodel_elements_metadata", "get_all_submodel_elements_metadata"),
    ("get_all_submodel_elements_value_only", "get_all_submodel_elements_value_only"),
    ("get_all_submodel_elements_reference", "get_all_submodel_elements_reference"),
    ("get_all_submodel_elements_path", "get_all_submodel_elements_path"),
    ("get_submodel_element_by_path", "get_submodel_element_by_path"),
    ("post_submodel_element_by_path", "post_submodel_element_by_path"),
    ("put_submodel_element_by_path", "put_submodel_element_by_path"),
    ("patch_submodel_element_by_path", "patch_submodel_element_value_by_path"),
    ("delete_submodel_element_by_path", "delete_submodel_element_by_path"),
    (
        "get_submodel_element_by_path_metadata",
        "get_submodel_element_by_path_metadata",
    ),
    (
        "patch_submodel_element_by_path_metadata",
        "patch_submodel_element_value_by_path_metadata",
    ),
    (
        "get_submodel_element_by_path_value_only",
        "get_submodel_element_by_path_value_only",
    ),
    (
        "patch_submodel_element_by_path_value_only",
        "patch_submodel_element_value_by_path_value_only",
    ),
    (
        "get_submodel_element_by_path_reference",
        "get_submodel_element_by_path_reference",
    ),
    ("get_submodel_element_by_path_path", "get_submodel_element_by_path_path"),
    ("get_file_by_path", "get_file_by_path"),
    ("put_file_by_path", "put_file_by_path"),
    ("delete_file_by_path", "delete_file_by_path"),
    ("invoke_operation", "invoke_operation"),
    ("invoke_operation_value_only", "invoke_operation_value_only"),
    ("invoke_operation_async", "invoke_operation_async"),
    ("invoke_operation_async_value_only", "invoke_operation_async_value_only"),
    ("get_operation_async_status", "get_operation_async_status"),
    ("get_operation_async_result", "get_operation_async_result"),
    (
        "get_operation_async_result_value_only",
        "get_operation_async_result_value_only",
    ),
)


def _property() -> aas_types.Property:
    return aas_types.Property(
        id_short="speed", value_type=aas_types.DataTypeDefXSD.INT, value="5"
    )


def _arguments() -> Mapping[str, Callable[[str], Any]]:
    """Give the example argument, by the name of the parameter and its annotation."""
    return {
        "submodel_identifier": lambda _: _SUBMODEL_ID,
        "id_short_path": lambda _: "motor.list[0]",
        "handle_id": lambda _: "handle/1",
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
        "content": lambda _: b"some content",
        "file_name": lambda _: "manual.pdf",
        "content_type": lambda _: "application/pdf",
        "limit": lambda _: 7,
        "cursor": lambda _: "abc",
        "level": lambda _: aas_types.Level.CORE,
        "extent": lambda _: aas_types.Extent.WITH_BLOB_VALUE,
    }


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


def _call_arguments(
    function: Callable[..., Any], keyword_names: Optional[List[str]] = None
) -> Tuple[List[Any], Dict[str, Any]]:
    """
    Give the example arguments of :paramref:`function` after the base URL.

    If :paramref:`keyword_names` is set, only those keyword-only parameters are set.
    """
    arguments = _arguments()
    positional: List[Any] = []
    keywords: Dict[str, Any] = {}
    for parameter in list(inspect.signature(function).parameters.values())[1:]:
        if parameter.name == "aas_identifier":
            continue

        value = arguments[parameter.name](str(parameter.annotation))
        if parameter.kind is inspect.Parameter.KEYWORD_ONLY:
            if keyword_names is None or parameter.name in keyword_names:
                keywords[parameter.name] = value
        else:
            positional.append(value)
    return positional, keywords


def _keyword_names(function: Callable[..., Any]) -> List[str]:
    return [
        parameter.name
        for parameter in inspect.signature(function).parameters.values()
        if parameter.kind is inspect.Parameter.KEYWORD_ONLY
    ]


def _body(request: http.Request) -> Optional[bytes]:
    if request.body is None or isinstance(request.body, bytes):
        return request.body
    return b"".join(request.body)


class TestSuperpaths(unittest.TestCase):
    def _requests(
        self, submodel_name: str, aas_name: str
    ) -> Tuple[http.Request, http.Request]:
        submodel_build = getattr(submodel_repository, f"_build_{submodel_name}")
        aas_build = getattr(aas_repository, f"_build_{aas_name}")

        # NOTE (mristin):
        # We set only the query parameters which both variants have. The query
        # parameters of only one of them are tested separately below.
        shared = sorted(
            set(_keyword_names(submodel_build)) & set(_keyword_names(aas_build))
        )
        positional, keywords = _call_arguments(submodel_build, shared)

        submodel_request = submodel_build(
            tests_common.BASE_URL, *positional, **keywords
        )
        aas_request = aas_build(tests_common.BASE_URL, _AAS_ID, *positional, **keywords)
        return submodel_request, aas_request

    def test_same_requests_except_for_the_path(self) -> None:
        # NOTE (mristin):
        # We fix the boundary of the multipart bodies, so that the requests of
        # the uploads are comparable and the golden files stable.
        with unittest.mock.patch.object(
            _files, "new_boundary", return_value="boundary"
        ):
            self._check_same_requests_except_for_the_path()

    def _check_same_requests_except_for_the_path(self) -> None:
        prefix_of_the_shell = (
            f"{tests_common.BASE_URL}/shells/{http.encode_base64url(_AAS_ID)}"
        )
        for submodel_name, aas_name in _VARIANTS:
            with self.subTest(function=aas_name):
                submodel_request, aas_request = self._requests(submodel_name, aas_name)

                self.assertEqual(submodel_request.method, aas_request.method)
                self.assertEqual(submodel_request.headers, aas_request.headers)
                self.assertEqual(_body(submodel_request), _body(aas_request))

                self.assertTrue(aas_request.url.startswith(prefix_of_the_shell))
                self.assertEqual(
                    submodel_request.url,
                    tests_common.BASE_URL + aas_request.url[len(prefix_of_the_shell) :],
                )

                tests_common.assert_golden(
                    self,
                    tests_common.dump_request(aas_request),
                    tests_common.TEST_DATA_DIR
                    / "aas_repository"
                    / "superpaths"
                    / aas_name
                    / "request.txt",
                )

    def test_query_parameters_only_of_the_aas_repository(self) -> None:
        cases: List[Tuple[str, Mapping[str, Any], str]] = [
            (
                "patch_submodel_element_value_by_path",
                {"level": aas_types.Level.CORE},
                "?level=core",
            ),
            (
                "patch_submodel_element_value_by_path_value_only",
                {"level": aas_types.Level.DEEP},
                "?level=deep",
            ),
            (
                "get_all_submodel_elements_path",
                {"extent": aas_types.Extent.WITH_BLOB_VALUE},
                "?extent=withBlobValue",
            ),
        ]
        for aas_name, keywords, expected_query in cases:
            with self.subTest(function=aas_name):
                build = getattr(aas_repository, f"_build_{aas_name}")
                positional, _ = _call_arguments(build, [])
                request = build(tests_common.BASE_URL, _AAS_ID, *positional, **keywords)
                self.assertTrue(request.url.endswith(expected_query), request.url)

    def test_extent_is_not_a_parameter_of_the_value_only_listing(self) -> None:
        self.assertNotIn(
            "extent",
            _keyword_names(aas_repository.get_all_submodel_elements_value_only),
        )
        self.assertIn(
            "extent",
            _keyword_names(submodel_repository.get_all_submodel_elements_value_only),
        )

    def test_public_functions_send_through_the_shell(self) -> None:
        # NOTE (mristin):
        # The public functions only chain building, sending and parsing, so one
        # round trip per kind of the result suffices.
        submodel = aas_types.Submodel(id=_SUBMODEL_ID, submodel_elements=[_property()])

        transport = tests_common.FakeTransport(
            [
                tests_common.respond(submodel),
                tests_common.respond(_property(), status_code=201),
                tests_common.json_response(200, b"5"),
                tests_common.no_content(),
            ]
        )
        server = http.Server(transport=transport, base_url=tests_common.BASE_URL)

        got_submodel = aas_repository.get_submodel_by_id(server, _AAS_ID, _SUBMODEL_ID)
        self.assertEqual(
            aas_jsonization.to_jsonable(submodel),
            aas_jsonization.to_jsonable(got_submodel),
        )

        got_element = aas_repository.post_submodel_element(
            server, _AAS_ID, _SUBMODEL_ID, _property()
        )
        self.assertEqual(
            aas_jsonization.to_jsonable(_property()),
            aas_jsonization.to_jsonable(got_element),
        )

        self.assertEqual(
            5.0,
            aas_repository.get_submodel_element_by_path_value_only(
                server, _AAS_ID, _SUBMODEL_ID, "speed"
            ),
        )

        aas_repository.delete_submodel_by_id(server, _AAS_ID, _SUBMODEL_ID)

        shell_path = f"/shells/{http.encode_base64url(_AAS_ID)}/submodels/"
        for request in transport.requests:
            self.assertIn(shell_path, request.url)

    def test_download_through_the_shell(self) -> None:
        transport = tests_common.FakeTransport(
            [
                http.Response(
                    status_code=200,
                    headers={"Content-Type": "application/pdf"},
                    body=b"%PDF",
                )
            ]
        )
        server = http.Server(transport=transport, base_url=tests_common.BASE_URL)

        with aas_repository.get_file_by_path(
            server, _AAS_ID, _SUBMODEL_ID, "manual"
        ) as download:
            destination = io.BytesIO()
            download.write_to(destination)

        self.assertEqual(b"%PDF", destination.getvalue())
        (request,) = transport.requests
        self.assertTrue(
            request.url.endswith("/submodel-elements/manual/attachment"), request.url
        )

    def test_all_the_variants_are_covered(self) -> None:
        superpath_functions = {
            name
            for name, function in inspect.getmembers(aas_repository, inspect.isfunction)
            if not name.startswith("_")
            and re.search(
                r"^:implements [^:]+: ``[A-Z]+ "
                r"/shells/\{aasIdentifier\}/submodels/\{submodelIdentifier\}",
                inspect.getdoc(function) or "",
                re.MULTILINE,
            )
        }
        self.assertEqual(superpath_functions, {aas for _, aas in _VARIANTS})
        self.assertEqual(37, len(_VARIANTS))


if __name__ == "__main__":
    unittest.main()
