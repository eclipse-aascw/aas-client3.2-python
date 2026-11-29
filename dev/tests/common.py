# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Provide the fixtures shared among the unit tests."""

import base64
import collections.abc
import contextlib
import json
import os
import pathlib
import unittest
from typing import (
    Any,
    Callable,
    Final,
    Iterator,
    List,
    Mapping,
    Optional,
    Sequence,
    TypeVar,
)

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types
import dev_scripts.common as dev_scripts_common

from aas_client3_2 import _json
from aas_client3_2 import _metadata
from aas_client3_2 import http

#: If set, the tests re-record the golden data instead of comparing against it
RECORD_MODE: Final[bool] = os.environ.get(
    dev_scripts_common.record_mode_variable(), ""
).lower() in ("1", "true", "on")

#: Directory of the golden data used by the unit tests
TEST_DATA_DIR: Final[pathlib.Path] = dev_scripts_common.TEST_DATA_DIR

#: Base URL of the fake servers in the unit tests
BASE_URL: Final[str] = "https://example.com/api/v3.2"

T = TypeVar("T")


class FakeTransport:
    """Record the requests, and give the prepared responses in order."""

    def __init__(self, responses: Sequence[http.Response]) -> None:
        """Initialize with the responses to be given, in order."""
        self.responses = list(responses)
        self.requests: List[http.Request] = []

    @contextlib.contextmanager
    def send(self, request: http.Request) -> Iterator[http.StreamedResponse]:
        """Record the request, and give the next prepared response."""
        self.requests.append(request)

        if len(self.responses) == 0:
            raise AssertionError(f"Unexpected request without a response: {request}")

        response = self.responses.pop(0)
        yield http.StreamedResponse(
            status_code=response.status_code,
            headers=response.headers,
            chunks=iter([response.body]),
        )


def json_response(status_code: int, body: bytes) -> http.Response:
    """Prepare a response with a JSON body."""
    return http.Response(
        status_code=status_code,
        headers={"Content-Type": "application/json"},
        body=body,
    )


def dump_request(request: http.Request) -> str:
    """
    Dump :paramref:`request` as text for the golden files.

    The headers are sorted, and the JSON bodies are pretty-printed, so that
    the golden files are readable and stable.
    """
    lines = [f"{request.method} {request.url}"]
    lines.extend(f"{name}: {request.headers[name]}" for name in sorted(request.headers))
    if not request.follow_redirects:
        lines.append("(the redirects are not followed)")

    if request.body is not None:
        body = request.body
        if not isinstance(body, bytes):
            # NOTE (mristin):
            # We iterate twice to check that the streamed body can be replayed,
            # and that it is as long as it claims.
            first = b"".join(body)
            second = b"".join(body)
            if first != second or len(first) != len(body):
                raise AssertionError(
                    f"Expected a streamed body of {len(body)} bytes which gives "
                    f"the same bytes on every iteration, but got {first!r} "
                    f"and {second!r}"
                )
            body = first

        lines.append("")
        if http.find_header(request.headers, "Content-Type") == "application/json":
            lines.append(json.dumps(json.loads(body), indent=2, ensure_ascii=False))
        else:
            lines.append(repr(body))

    return "\n".join(lines) + "\n"


def assert_golden(test_case: unittest.TestCase, got: str, path: pathlib.Path) -> None:
    """
    Compare :paramref:`got` against the golden file at :paramref:`path`.

    In the record mode, write :paramref:`got` to :paramref:`path` instead.
    """
    if RECORD_MODE:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(got, encoding="utf-8")
        return

    if not path.exists():
        raise FileNotFoundError(
            f"The golden file {path} does not exist; "
            f"re-record the tests with dev/dev_scripts/rerecord_tests.py"
        )

    test_case.assertEqual(path.read_text(encoding="utf-8"), got, str(path))


def respond(instance: aas_types.Class, status_code: int = 200) -> http.Response:
    """Prepare a response with :paramref:`instance` serialized as the JSON body."""
    return json_response(status_code, _json.serialize(instance))


def respond_metadata(instance: aas_types.Class) -> http.Response:
    """Prepare a response with the metadata :paramref:`instance` as sent over HTTP."""
    return json_response(200, _metadata.serialize(instance))


def respond_metadata_page(page: aas_types.Class) -> http.Response:
    """Prepare a response with the :paramref:`page` of metadata as sent over HTTP."""
    jsonable = aas_jsonization.to_jsonable(page)
    assert isinstance(jsonable, collections.abc.Mapping)
    for item in jsonable.get("result", []):
        _metadata.strip_metadata_suffix_from_model_type_in_situ(item)
    return json_response(200, json.dumps(jsonable).encode("utf-8"))


def no_content() -> http.Response:
    """Prepare a response 204 No Content."""
    return http.Response(status_code=204, headers={}, body=b"")


class OperationCase(unittest.TestCase):
    """Call the operations on a fake transport, and check them against golden files."""

    #: Name of the directory of the golden files in :py:data:`TEST_DATA_DIR`
    golden_dir_name: str

    def call(
        self,
        operation: Callable[[http.Server], T],
        response: http.Response,
        golden_name: str,
    ) -> T:
        """
        Call :paramref:`operation` which responds with :paramref:`response`.

        The request is compared against the golden file of :paramref:`golden_name`.
        """
        transport = FakeTransport([response])
        result = operation(http.Server(transport=transport, base_url=BASE_URL))

        (request,) = transport.requests
        assert_golden(
            self,
            dump_request(request),
            TEST_DATA_DIR / self.golden_dir_name / golden_name / "request.txt",
        )

        return result

    def assert_same_instance(
        self, expected: aas_types.Class, got: Optional[aas_types.Class]
    ) -> None:
        """
        Check that :paramref:`got` serializes to the same JSON as :paramref:`expected`.
        """
        assert got is not None
        self.assertEqual(
            aas_jsonization.to_jsonable(expected), aas_jsonization.to_jsonable(got)
        )


def fake_jws(payload: Any, header: Optional[Mapping[str, Any]] = None) -> str:
    """
    Build a JWS in the compact serialization with a fake signature.

    The client never verifies the signature, so any bytes do for the tests.
    """

    def encode(jsonable: Any) -> str:
        return (
            base64.urlsafe_b64encode(json.dumps(jsonable).encode("utf-8"))
            .decode("ascii")
            .rstrip("=")
        )

    return ".".join(
        [
            encode(
                header
                if header is not None
                else {"alg": "RS256", "typ": "JWS", "x5c": ["MIIBfake"]}
            ),
            encode(payload),
            "ZmFrZS1zaWduYXR1cmU",
        ]
    )


def example_query(
    select: Optional[aas_types.QuerySelect] = None,
) -> aas_types.Query:
    """
    Build a query which uses a comparison, a logical expression and a filter.

    The query is not meant to be meaningful; it only exercises the serialization.
    """
    return aas_types.Query(
        select=select,
        condition=aas_types.AndExpression(
            and_operands=[
                aas_types.EqualComparison(
                    eq=(
                        aas_types.FieldOperand(field="$sm#idShort"),
                        aas_types.StringLiteral(str_val="Nameplate"),
                    )
                ),
                aas_types.GreaterThanComparison(
                    gt=(
                        aas_types.FieldOperand(field="$sme.speed#value"),
                        aas_types.NumberLiteral(num_val=5),
                    )
                ),
            ]
        ),
        filters=[
            aas_types.QueryFilter(
                fragment="$sme.secret",
                condition=aas_types.BooleanLiteral(boolean=False),
            )
        ],
    )


def raw_json_response(jsonable: aas_jsonization.Jsonable) -> http.Response:
    """Prepare a response 200 with :paramref:`jsonable` dumped as the JSON body."""
    return json_response(200, json.dumps(jsonable).encode("utf-8"))
