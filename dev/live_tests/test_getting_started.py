# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Run the examples of the getting started against the live servers.

The examples address the servers at the default ports of the live tests on
``localhost``, as a reader would run them. We replace these addresses with the base
URLs from the environment, so that the examples also run against other servers.
"""

import os
import pathlib
import tempfile
import unittest
from typing import Dict, Final, List, Mapping

import dev_scripts.docs_examples as docs_examples
import live_tests.common as live_tests_common

#: Addresses in the examples, mapped to the environment variables of their servers
_ADDRESSES: Final[Mapping[str, str]] = {
    "http://localhost:5004": live_tests_common.AAS_REPOSITORY_URL_VARIABLE,
    "http://localhost:5005": live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE,
    "http://localhost:5006": (
        live_tests_common.CONCEPT_DESCRIPTION_REPOSITORY_URL_VARIABLE
    ),
    "http://localhost:5007": live_tests_common.AAS_REGISTRY_URL_VARIABLE,
    "http://localhost:5008": live_tests_common.SUBMODEL_REGISTRY_URL_VARIABLE,
    "http://localhost:5009": live_tests_common.DISCOVERY_URL_VARIABLE,
    "http://localhost:5010": live_tests_common.AASX_FILE_SERVER_URL_VARIABLE,
    "http://localhost:5011": live_tests_common.AAS_ENVIRONMENT_URL_VARIABLE,
}


def _replacements() -> Dict[str, str]:
    result: Dict[str, str] = {}
    missing: List[str] = []
    for address, variable in _ADDRESSES.items():
        base_url = os.environ.get(variable, "").strip()
        if base_url == "":
            missing.append(variable)
        else:
            result[address] = base_url.rstrip("/")

    if len(missing) > 0:
        raise unittest.SkipTest(
            f"The environment variables with the base URLs are not set: {missing}"
        )

    return result


#: ID of the shell in the package which the example of the AASX File Server uploads
_AASX_SHELL_ID: Final[str] = "https://example.com/ids/aas/getting-started/aasx"


class TestGettingStarted(unittest.TestCase):
    def setUp(self) -> None:
        # NOTE (mristin):
        # The examples read and write the files of the reader in the current
        # directory, such as the package motor.aasx which the example of the AASX
        # File Server uploads. We run them in a temporary directory with these
        # files, so that the examples run as they are written, and leave nothing
        # behind.
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)

        (pathlib.Path(directory.name) / "motor.aasx").write_bytes(
            live_tests_common.minimal_aasx(_AASX_SHELL_ID)
        )

        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(directory.name)

    def test_examples(self) -> None:
        replacements = _replacements()

        # NOTE (mristin):
        # The examples build on each other, within a page and across the pages of
        # the tutorial, so they all run in order in one namespace.
        namespace: Dict[str, object] = {"__name__": "getting_started"}
        for example in docs_examples.all_examples():
            location = (
                f"{example.path.relative_to(docs_examples.GETTING_STARTED_DIR)}"
                f":{example.line}"
            )
            if example.skip_reason is not None:
                continue

            code = example.code
            for address, base_url in replacements.items():
                code = code.replace(address, base_url)

            try:
                exec(compile(code, location, "exec"), namespace)
            except Exception as exception:
                self.fail(f"The example at {location} failed: {exception!r}")


if __name__ == "__main__":
    unittest.main()
