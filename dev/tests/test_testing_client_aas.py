# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the contracts of the testing client for the Asset Administration Shell API."""

import unittest
from typing import Final, Mapping, Optional

import aas_core3_2.types as aas_types
import icontract

import tests.common as tests_common
from aas_client3_2 import _json
from aas_client3_2 import http
from aas_testing_client3_2 import aas

_AAS_ID: Final[str] = "urn:example:aas:1"

_BASE_URL: Final[str] = "https://example.com/api/v3.2"


def _example_shell(an_id: str = _AAS_ID) -> aas_types.AssetAdministrationShell:
    return aas_types.AssetAdministrationShell(
        id=an_id,
        asset_information=aas_types.AssetInformation(
            asset_kind=aas_types.AssetKind.INSTANCE,
            global_asset_id="urn:example:asset:1",
        ),
    )


def _response(
    status_code: int,
    instance: Optional[aas_types.Class] = None,
    headers: Optional[Mapping[str, str]] = None,
) -> http.Response:
    return http.Response(
        status_code=status_code,
        headers=(
            headers if headers is not None else {"Content-Type": "application/json"}
        ),
        body=_json.serialize(instance) if instance is not None else b"",
    )


def _server(*responses: http.Response) -> http.Server:
    return http.Server(
        transport=tests_common.FakeTransport(responses), base_url=_BASE_URL
    )


class TestPutAssetAdministrationShell(unittest.TestCase):
    def test_created_without_location(self) -> None:
        # The shell is created at the URL of the request, so a 201 needs no
        # Location (RFC 9110, section 15.3.2).
        aas.put_asset_administration_shell(
            _server(_response(201, _example_shell())), _example_shell()
        )

    def test_updated(self) -> None:
        aas.put_asset_administration_shell(
            _server(_response(204, headers={})), _example_shell()
        )

    def test_created_with_different_shell(self) -> None:
        with self.assertRaises(icontract.ViolationError) as context:
            aas.put_asset_administration_shell(
                _server(_response(201, _example_shell("urn:example:aas:other"))),
                _example_shell(),
            )
        self.assertIn("body_is_same", str(context.exception))


if __name__ == "__main__":
    unittest.main()
