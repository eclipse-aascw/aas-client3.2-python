# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the operations of the Submodel Registry API."""

from typing import Final
import collections.abc
import datetime
import unittest

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

import tests.common as tests_common
from aas_client3_2 import http
from aas_client3_2 import submodel_registry

_SUBMODEL_ID: Final[str] = "https://example.com/ids/sm/1?x=ü"

_BASE_URL: Final[str] = tests_common.BASE_URL


def _example_submodel_descriptor() -> aas_types.SubmodelDescriptor:
    return aas_types.SubmodelDescriptor(
        id=_SUBMODEL_ID,
        id_short="someSubmodel",
        endpoints=[
            aas_types.Endpoint(
                interface="SUBMODEL-3.2",
                protocol_information=aas_types.ProtocolInformation(
                    href="https://example.com/submodels/aHR0cHM6Ly9leGFtcGxlLmNvbS9pZHMvc20vMT94PcO8"
                ),
            )
        ],
    )


def _accepted() -> http.Response:
    return http.Response(
        status_code=202,
        headers={"Location": "https://example.com/api/v3.2/bulk/status/abc"},
        body=b"",
    )


class _Case(tests_common.OperationCase):
    golden_dir_name = "submodel_registry"


_respond = tests_common.respond

_no_content = tests_common.no_content


class TestSubmodelDescriptors(_Case):
    def test_get_all_submodel_descriptors(self) -> None:
        page = aas_types.GetSubmodelDescriptorsResult(
            paging_metadata=aas_types.PagingMetadata(cursor="next"),
            result=[_example_submodel_descriptor()],
        )
        got = self.call(
            lambda server: submodel_registry.get_all_submodel_descriptors(
                server,
                created_from=datetime.datetime(
                    2026, 1, 2, 3, 4, 5, tzinfo=datetime.timezone.utc
                ),
                updated_from=datetime.datetime(
                    2026, 6, 7, 8, 9, 10, tzinfo=datetime.timezone.utc
                ),
                limit=10,
                cursor="abc",
            ),
            _respond(page),
            "get_all_submodel_descriptors",
        )
        self.assert_same_instance(page, got)

    def test_post_submodel_descriptor(self) -> None:
        got = self.call(
            lambda server: submodel_registry.post_submodel_descriptor(
                server, _example_submodel_descriptor()
            ),
            _respond(_example_submodel_descriptor(), status_code=201),
            "post_submodel_descriptor",
        )
        self.assert_same_instance(_example_submodel_descriptor(), got)

    def test_get_submodel_descriptor_by_id(self) -> None:
        got = self.call(
            lambda server: submodel_registry.get_submodel_descriptor_by_id(
                server, _SUBMODEL_ID
            ),
            _respond(_example_submodel_descriptor()),
            "get_submodel_descriptor_by_id",
        )
        self.assert_same_instance(_example_submodel_descriptor(), got)

    def test_put_submodel_descriptor_by_id(self) -> None:
        for response in [
            _no_content(),
            _respond(_example_submodel_descriptor(), status_code=201),
        ]:
            self.call(
                lambda server: submodel_registry.put_submodel_descriptor_by_id(
                    server, _SUBMODEL_ID, _example_submodel_descriptor()
                ),
                response,
                "put_submodel_descriptor_by_id",
            )

    def test_delete_submodel_descriptor_by_id(self) -> None:
        self.call(
            lambda server: submodel_registry.delete_submodel_descriptor_by_id(
                server, _SUBMODEL_ID
            ),
            _no_content(),
            "delete_submodel_descriptor_by_id",
        )


class TestQuery(_Case):
    def test_query_submodel_descriptors(self) -> None:
        page = aas_types.GetSubmodelDescriptorsResult(
            paging_metadata=aas_types.PagingMetadata(cursor="next"),
            result=[_example_submodel_descriptor()],
        )
        jsonable = aas_jsonization.to_jsonable(page)
        assert isinstance(jsonable, collections.abc.MutableMapping)
        jsonable["paging_metadata"]["resultType"] = "SubmodelDescriptor"

        got = self.call(
            lambda server: submodel_registry.query_submodel_descriptors(
                server, tests_common.example_query(), limit=5, cursor="abc"
            ),
            tests_common.raw_json_response(jsonable),
            "query_submodel_descriptors",
        )
        self.assert_same_instance(page, got)

    def test_query_submodel_descriptor_ids(self) -> None:
        got = self.call(
            lambda server: submodel_registry.query_submodel_descriptor_ids(
                server, tests_common.example_query(aas_types.QuerySelect.ID)
            ),
            tests_common.raw_json_response(
                {"paging_metadata": {}, "result": [_SUBMODEL_ID]}
            ),
            "query_submodel_descriptor_ids",
        )
        self.assertEqual([_SUBMODEL_ID], list(got.over_result_or_empty()))


class TestBulk(_Case):
    def test_bulk_post_submodel(self) -> None:
        got = self.call(
            lambda server: submodel_registry.bulk_post_submodel(
                server, [_example_submodel_descriptor()]
            ),
            _accepted(),
            "bulk_post_submodel",
        )
        self.assertEqual("abc", got.handle_id)

    def test_bulk_put_submodel_descriptors_by_id(self) -> None:
        got = self.call(
            lambda server: submodel_registry.bulk_put_submodel_descriptors_by_id(
                server, [_example_submodel_descriptor()]
            ),
            _accepted(),
            "bulk_put_submodel_descriptors_by_id",
        )
        self.assertEqual("abc", got.handle_id)

    def test_bulk_delete_submodel_descriptors_by_id(self) -> None:
        got = self.call(
            lambda server: submodel_registry.bulk_delete_submodel_descriptors_by_id(
                server, [_SUBMODEL_ID]
            ),
            _accepted(),
            "bulk_delete_submodel_descriptors_by_id",
        )
        self.assertEqual("abc", got.handle_id)

    def test_empty_bulk_is_rejected_before_sending(self) -> None:
        transport = tests_common.FakeTransport([])
        server = http.Server(transport=transport, base_url=_BASE_URL)
        with self.assertRaises(ValueError):
            submodel_registry.bulk_put_submodel_descriptors_by_id(server, [])
        self.assertEqual([], transport.requests)


if __name__ == "__main__":
    unittest.main()
