# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the recipe of the transport which refreshes a token.

We run the recipe as the getting started gives it (section "Refresh a Token" of
``transports.rst``), so that the documentation does not drift from this test.
"""

import contextlib
import dataclasses
import typing
import unittest
import urllib.parse
from typing import Any, Dict, Final, List

import tests.common as tests_common
from aas_client3_2 import http
from aas_client3_2 import submodel_repository

import dev_scripts.docs_examples as docs_examples

_ORIGIN: Final[str] = "http://localhost:5005"


def _bearer_transport_class() -> Any:
    (example,) = [
        example
        for example in docs_examples.examples_of(
            docs_examples.GETTING_STARTED_DIR / "transports.rst"
        )
        if "class BearerTransport" in example.code
    ]

    namespace: Dict[str, Any] = {
        "aas_client_http": http,
        "contextlib": contextlib,
        "dataclasses": dataclasses,
        "urllib": urllib,
        "Iterator": typing.Iterator,
        # NOTE (mristin):
        # The example ends with a server over the transport of the previous one.
        "transport": tests_common.FakeTransport([]),
    }
    exec(compile(example.code, str(example.path), "exec"), namespace)
    return namespace["BearerTransport"]


class _Tokens:
    def __init__(self) -> None:
        self.tokens = ["old", "new"]

    def token(self) -> str:
        return self.tokens[0]

    def invalidate(self) -> None:
        self.tokens.pop(0)


def _authorizations(transport: tests_common.FakeTransport) -> List[Any]:
    return [
        http.find_header(request.headers, "Authorization")
        for request in transport.requests
    ]


class TestTokenRecipe(unittest.TestCase):
    def test_retry_of_a_request_without_a_body(self) -> None:
        inner = tests_common.FakeTransport(
            [
                http.Response(status_code=401, headers={}, body=b""),
                tests_common.no_content(),
            ]
        )
        server = http.Server(
            transport=_bearer_transport_class()(inner, _ORIGIN, _Tokens()),
            base_url=_ORIGIN,
        )

        submodel_repository.delete_submodel_by_id(server, "urn:example:submodel:1")

        self.assertEqual(["Bearer old", "Bearer new"], _authorizations(inner))

    def test_token_only_for_the_origin(self) -> None:
        base_urls = [
            "http://LOCALHOST:5005",
            "http://other.example.com:5005",
            # NOTE (mristin):
            # urlsplit gives the host localhost:5005 for the next one, but requests
            # connects to other.example.
            "http://other.example\\@localhost:5005",
            "http://localhost:5005@other.example",
        ]
        inner = tests_common.FakeTransport(
            [tests_common.no_content() for _ in base_urls]
        )
        transport = _bearer_transport_class()(inner, _ORIGIN, _Tokens())

        for base_url in base_urls:
            submodel_repository.delete_submodel_by_id(
                http.Server(transport=transport, base_url=base_url),
                "urn:example:submodel:1",
            )

        self.assertEqual(["Bearer old", None, None, None], _authorizations(inner))

    def test_origin_given_as_a_base_url(self) -> None:
        inner = tests_common.FakeTransport([tests_common.no_content()])
        transport = _bearer_transport_class()(
            inner, "HTTP://localhost:5005/api/v3.2", _Tokens()
        )

        submodel_repository.delete_submodel_by_id(
            http.Server(transport=transport, base_url=_ORIGIN),
            "urn:example:submodel:1",
        )

        self.assertEqual(["Bearer old"], _authorizations(inner))


if __name__ == "__main__":
    unittest.main()
