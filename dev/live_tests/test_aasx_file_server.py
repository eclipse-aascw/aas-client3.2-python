# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the AASX File Server API against a live server through the testing client."""

import contextlib
import time
import unittest

import aas_core3_2.types as aas_types

import live_tests.common as live_tests_common
from aas_client3_2 import aasx_file_server as client_aasx_file_server
from aas_client3_2 import errors
from aas_testing_client3_2 import _checks
from aas_testing_client3_2 import aasx_file_server


class _Case(unittest.TestCase):
    def setUp(self) -> None:
        self.server = live_tests_common.server_from_environment(
            self, live_tests_common.AASX_FILE_SERVER_URL_VARIABLE
        )
        self.aas_identifier = live_tests_common.unique_identifier("aas")
        self.package = live_tests_common.minimal_aasx(self.aas_identifier)

    def _delete_if_exists(self, package_id: str) -> None:
        with contextlib.suppress(errors.NotFound):
            aasx_file_server.delete_aasx_by_package_id(self.server, package_id)

    def _post(self) -> str:
        """Upload the package, and give its ID."""
        description = aasx_file_server.post_aasx_package(
            self.server,
            self.package,
            aas_ids=[self.aas_identifier],
            file_name="package.aasx",
        )
        assert description.package_id is not None
        self.addCleanup(self._delete_if_exists, description.package_id)
        return description.package_id


class TestPackages(_Case):
    def test_post(self) -> None:
        got = aasx_file_server.post_aasx_package(
            self.server,
            self.package,
            aas_ids=[self.aas_identifier],
            file_name="package.aasx",
        )
        assert got.package_id is not None
        self.addCleanup(self._delete_if_exists, got.package_id)

        self.assertEqual([self.aas_identifier], list(got.over_aas_ids_or_empty()))

    def test_listing_by_the_shell(self) -> None:
        package_id = self._post()

        page = aasx_file_server.get_all_aasx_package_ids(
            self.server, aas_id=self.aas_identifier
        )
        self.assertEqual(
            [package_id],
            [description.package_id for description in page.over_result_or_empty()],
        )

    def test_download_has_the_content_type_of_a_package(self) -> None:
        package_id = self._post()

        with aasx_file_server.get_aasx_by_package_id(self.server, package_id):
            pass

    def test_download_gives_the_uploaded_package(self) -> None:
        package_id = self._post()

        with aasx_file_server.get_aasx_by_package_id(
            self.server, package_id
        ) as download:
            self.assertEqual(self.package, b"".join(download.iter_chunks()))

    def test_put_creates_and_then_replaces(self) -> None:
        package_id = live_tests_common.unique_identifier("package")
        self.addCleanup(self._delete_if_exists, package_id)

        created = aasx_file_server._put_aasx_by_package_id(
            self.server, package_id, self.package, aas_ids=None, file_name=None
        )
        self.assertEqual(201, created.response.status_code)

        replacement = live_tests_common.minimal_aasx(
            live_tests_common.unique_identifier("aas")
        )
        replaced = aasx_file_server._put_aasx_by_package_id(
            self.server, package_id, replacement, aas_ids=None, file_name=None
        )
        self.assertEqual(204, replaced.response.status_code)

        with client_aasx_file_server.get_aasx_by_package_id(
            self.server, package_id
        ) as download:
            self.assertEqual(replacement, b"".join(download.iter_chunks()))

    def test_delete(self) -> None:
        package_id = self._post()

        aasx_file_server.delete_aasx_by_package_id(self.server, package_id)

        with (
            self.assertRaises(errors.NotFound),
            client_aasx_file_server.get_aasx_by_package_id(self.server, package_id),
        ):
            pass

    def test_invalid_package_is_a_bad_request(self) -> None:
        with self.assertRaises(errors.BadRequest):
            aasx_file_server.post_aasx_package(self.server, b"not a package")


@live_tests_common.since_version(3, 2, "The asynchronous upload of the packages")
class TestAsync(_Case):
    def test_upload(self) -> None:
        handle = aasx_file_server.post_async_aasx_package(
            self.server, self.package, aas_ids=[self.aas_identifier]
        )

        deadline = time.monotonic() + 30.0
        while True:
            status = aasx_file_server.get_aasx_async_status(
                self.server, handle.handle_id
            )
            if _checks.is_finished(status.execution_state):
                break
            self.assertLess(time.monotonic(), deadline, "The upload did not finish")
            time.sleep(0.1)

        self.assertEqual(aas_types.ExecutionState.COMPLETED, status.execution_state)

        result = aasx_file_server.get_aasx_async_result(self.server, handle.handle_id)
        self.assertEqual(aas_types.ExecutionState.COMPLETED, result.execution_state)
        self.assertTrue(result.success)

    def test_status_of_an_unknown_handle(self) -> None:
        with self.assertRaises(errors.NotFound):
            aasx_file_server.get_aasx_async_status(self.server, "unknown-handle")


if __name__ == "__main__":
    unittest.main()
