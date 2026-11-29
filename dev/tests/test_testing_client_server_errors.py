# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test that the testing client checks the errors and the shared headers of every answer.
"""

import ast
import importlib
import inspect
import json
import unittest
from typing import Final, List

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types
import icontract

import dev_scripts.openapi_conformance as conformance
import tests.common as tests_common
from aas_client3_2 import errors
from aas_client3_2 import http
from aas_testing_client3_2 import submodel_repository
from aas_testing_client3_2.sequential import (
    submodel_repository as sequential_submodel_repository,
)

_SUBMODEL_ID: Final[str] = "urn:example:submodel:1"

_SUBMODEL_REPOSITORY_PROFILE: Final[str] = (
    "https://admin-shell.io/aas/API/3/2/SubmodelRepositoryServiceSpecification/SSP-001"
)

_DISCOVERY_PROFILE: Final[str] = (
    "https://admin-shell.io/aas/API/3/2/DiscoveryServiceSpecification/SSP-001"
)


def _server(status_code: int) -> http.Server:
    return http.Server(
        transport=tests_common.FakeTransport(
            [tests_common.json_response(status_code, b'{"messages": []}')]
        ),
        base_url=tests_common.BASE_URL,
    )


def _server_with_profiles(status_code: int, profiles: List[str]) -> http.Server:
    """
    Prepare a server which answers with the status code, and then describes itself.
    """
    return http.Server(
        transport=tests_common.FakeTransport(
            [
                http.Response(status_code=status_code, headers={}, body=b""),
                tests_common.json_response(
                    200, json.dumps({"profiles": profiles}).encode()
                ),
            ]
        ),
        base_url=tests_common.BASE_URL,
    )


class TestServerErrors(unittest.TestCase):
    def test_internal_error_is_a_violation(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_submodel_by_id(_server(500), _SUBMODEL_ID)
        self.assertIn("failed internally", str(context.exception))
        self.assertIsInstance(context.exception.__cause__, errors.HttpError)

    def test_gateway_error_is_a_violation(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            submodel_repository.delete_submodel_by_id(_server(503), _SUBMODEL_ID)

    def test_not_implemented_is_an_answer(self) -> None:
        # NOTE (mristin):
        # Part 2 intends 501 for the operations beyond the service profiles of
        # the server, so a test may expect it.
        with self.assertRaises(errors.NotImplementedByServer):
            submodel_repository.get_submodel_by_id(
                _server_with_profiles(501, [_DISCOVERY_PROFILE]), _SUBMODEL_ID
            )

    def test_not_implemented_within_a_declared_profile_is_a_violation(
        self,
    ) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_submodel_by_id(
                _server_with_profiles(501, [_SUBMODEL_REPOSITORY_PROFILE]),
                _SUBMODEL_ID,
            )
        self.assertIn("declares a service profile", str(context.exception))

    def test_not_implemented_without_a_description(self) -> None:
        server = http.Server(
            transport=tests_common.FakeTransport(
                [
                    http.Response(status_code=501, headers={}, body=b""),
                    http.Response(status_code=501, headers={}, body=b""),
                ]
            ),
            base_url=tests_common.BASE_URL,
        )
        with self.assertRaises(errors.NotImplementedByServer):
            submodel_repository.get_submodel_by_id(server, _SUBMODEL_ID)

    def test_rejection_without_a_result_is_a_violation(self) -> None:
        server = http.Server(
            transport=tests_common.FakeTransport(
                [
                    http.Response(
                        status_code=404,
                        headers={"Content-Type": "text/html"},
                        body=b"<html>Not Found</html>",
                    )
                ]
            ),
            base_url=tests_common.BASE_URL,
        )
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_submodel_by_id(server, _SUBMODEL_ID)
        self.assertIn("not a valid Result", str(context.exception))

    def test_created_without_a_location_is_a_violation(self) -> None:
        submodel = aas_types.Submodel(id=_SUBMODEL_ID)
        server = http.Server(
            transport=tests_common.FakeTransport(
                [
                    tests_common.json_response(
                        201,
                        json.dumps(aas_jsonization.to_jsonable(submodel)).encode(),
                    )
                ]
            ),
            base_url=tests_common.BASE_URL,
        )
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.post_submodel(server, submodel)
        self.assertIn("Location", str(context.exception))

    def test_rejection_is_still_an_http_error(self) -> None:
        with self.assertRaises(errors.NotFound):
            submodel_repository.get_submodel_by_id(_server(404), _SUBMODEL_ID)

    def test_download_with_an_internal_error(self) -> None:
        def download() -> None:
            with submodel_repository.get_file_by_path(
                _server(500), _SUBMODEL_ID, "manual"
            ):
                pass

        with self.assertRaises(icontract.ViolationError):
            download()

    def test_snapshot_with_an_internal_error(self) -> None:
        with self.assertRaises(icontract.ViolationError):
            sequential_submodel_repository.delete_submodel_by_id(
                _server(500), _SUBMODEL_ID
            )


class TestEveryFunction(unittest.TestCase):
    def test_every_function_of_the_testing_client_is_covered(self) -> None:
        for module in conformance.api_modules():
            short_name = module.__name__.split(".")[-1]
            testing_module = importlib.import_module(
                f"aas_testing_client3_2.{short_name}"
            )
            tree = ast.parse(inspect.getsource(testing_module))
            for node in tree.body:
                if not isinstance(node, ast.FunctionDef) or node.name.startswith("_"):
                    continue

                with self.subTest(module=short_name, function=node.name):
                    # NOTE (mristin):
                    # The decorator must be the innermost one, so that it also
                    # covers the downloads, which are entered after the call.
                    self.assertEqual(
                        "_checks.checked_errors",
                        ast.unparse(node.decorator_list[-1]),
                        "Decorate the function directly with @_checks.checked_errors",
                    )


if __name__ == "__main__":
    unittest.main()
