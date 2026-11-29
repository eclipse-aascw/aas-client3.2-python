# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Provide the settings shared among the development scripts."""

import os
import pathlib
from typing import Final, FrozenSet, Tuple

REPO_ROOT: Final[pathlib.Path] = pathlib.Path(
    os.path.realpath(__file__)
).parent.parent.parent

#: Directory of the client module relative to the repo root
MODULE_DIR: Final[pathlib.Path] = pathlib.Path("aas_client3_2")

#: Directory of the golden data used by the unit tests
TEST_DATA_DIR: Final[pathlib.Path] = REPO_ROOT / "dev" / "test_data"

#: Sub-directories of the test data which are not recorded, but maintained by hand
NON_RECORDED_TEST_DATA_DIRS: Final[FrozenSet[str]] = frozenset(
    ["openapi", "query_language"]
)


#: Version of the specification Part 2 which the client implements, as (major, minor)
#:
#: The scripts and the tests derive from it the names of the OpenAPI documents and
#: the identifiers of the profiles. When moving to a new version, change it with
#: ``dev/dev_scripts/bump_specification_version.py``, which also renames
#: the packages.
SPECIFICATION_VERSION: Final[Tuple[int, int]] = (3, 2)

#: :py:data:`SPECIFICATION_VERSION` as text, such as ``3.2``
SPECIFICATION_VERSION_TEXT: Final[str] = (
    f"{SPECIFICATION_VERSION[0]}.{SPECIFICATION_VERSION[1]}"
)

#: Directory of the copies of the OpenAPI documents of the specification
OPENAPI_DIR: Final[pathlib.Path] = TEST_DATA_DIR / "openapi"

#: Copy of ``Entire-API-Collection/V<version>.yaml``, all the operations in one file
ENTIRE_API_COLLECTION_PATH: Final[pathlib.Path] = (
    OPENAPI_DIR / f"Entire-API-Collection-V{SPECIFICATION_VERSION_TEXT}.yaml"
)

#: Copy of ``Part2-API-Schemas/openapi.yaml``, the schemas of the payloads
PART2_API_SCHEMAS_PATH: Final[pathlib.Path] = (
    OPENAPI_DIR / "Part2-API-Schemas-openapi.yaml"
)

#: Directory of the copies of the normative OpenAPI documents of the profiles
PROFILES_DIR: Final[pathlib.Path] = OPENAPI_DIR / "profiles"

#: Prefix of the identifiers of the profiles of :py:data:`SPECIFICATION_VERSION`
PROFILE_IDENTIFIER_PREFIX: Final[str] = (
    f"https://admin-shell.io/aas/API/"
    f"{SPECIFICATION_VERSION[0]}/{SPECIFICATION_VERSION[1]}/"
)


def record_mode_variable() -> str:
    """Determine the environment variable which switches the tests to record mode."""
    return "AAS_CLIENT3_2_TESTS_RECORD_MODE"
