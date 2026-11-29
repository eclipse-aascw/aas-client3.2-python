# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test that the status codes of the error responses fit their causes.

The testing client checks on every rejection that the body is a valid ``Result``.
It always encodes the identifiers correctly, though, so it never sends
a malformed one. Here we send the requests ourselves, and check:

* a malformed identifier, which is not base64url-encoded, gives 400, as Part 2
  maps "a malformed request" to ``ClientErrorBadRequest``,
* a well-formed identifier of a missing resource gives 404, and
* both carry a ``Result`` in the body.
"""

import unittest
from typing import Final, List, Tuple

import aas_core3_2.verification as aas_verification

import live_tests.common as live_tests_common
from aas_client3_2 import errors
from aas_client3_2 import http

#: Text which is not base64url-encoded, since ``!`` and ``*`` are not in its alphabet
_MALFORMED: Final[str] = "not!base64url*"

#: Services and the path templates of their resources by identifier
_ROUTES: Final[List[Tuple[str, str]]] = [
    (live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE, "/submodels/{}"),
    (live_tests_common.AAS_REPOSITORY_URL_VARIABLE, "/shells/{}"),
    (
        live_tests_common.CONCEPT_DESCRIPTION_REPOSITORY_URL_VARIABLE,
        "/concept-descriptions/{}",
    ),
    (live_tests_common.AAS_REGISTRY_URL_VARIABLE, "/shell-descriptors/{}"),
    (live_tests_common.SUBMODEL_REGISTRY_URL_VARIABLE, "/submodel-descriptors/{}"),
]


def _get(server: http.Server, path: str) -> http.Response:
    return http.send(
        server.transport,
        http.Request(
            method="GET",
            url=server.base_url.rstrip("/") + path,
            headers={"Accept": "application/json"},
            body=None,
        ),
    )


class TestErrorResponses(unittest.TestCase):
    def assert_has_result(self, response: http.Response) -> None:
        self.assertTrue(
            http.has_media_type(response.headers, "application/json"),
            f"Expected a JSON body, but got the headers {response.headers}",
        )
        result = errors.parse_result(response)
        self.assertIsNotNone(result, f"Expected a Result, but got {response.body!r}")
        assert result is not None
        self.assertEqual([], list(aas_verification.verify(result)))

    def test_malformed_identifier_gives_400(self) -> None:
        for variable, template in _ROUTES:
            with self.subTest(route=template):
                server = live_tests_common.server_from_environment(self, variable)
                response = _get(server, template.format(_MALFORMED))
                self.assertEqual(400, response.status_code, response.body)
                self.assert_has_result(response)

    def test_missing_resource_gives_404(self) -> None:
        for variable, template in _ROUTES:
            with self.subTest(route=template):
                server = live_tests_common.server_from_environment(self, variable)
                identifier = http.encode_base64url(
                    live_tests_common.unique_identifier("missing")
                )
                response = _get(server, template.format(identifier))
                self.assertEqual(404, response.status_code, response.body)
                self.assert_has_result(response)


if __name__ == "__main__":
    unittest.main()
