# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the profiles against their normative OpenAPI documents of Part 2.

The documents are copied in ``dev/test_data/openapi/profiles``. We match their
operations with those of the entire API collection by the methods and the paths,
since the documents of the profiles re-use some operation IDs for different paths
(for example, ``GetSubmodelById`` for ``/aas/submodels/{submodelIdentifier}``).
"""

import pathlib
import re
import unittest
from typing import Callable, Dict, Final, FrozenSet, List, Set, Tuple

import aas_core3_2.types as aas_types
import yaml

import dev_scripts.openapi_conformance as conformance
import dev_scripts.generate_profiles as generate_profiles
import dev_scripts.common as dev_scripts_common
from aas_client3_2 import description
from aas_client3_2 import profiles
from aas_client3_2 import submodel_repository

_PROFILES_DIR: Final[pathlib.Path] = dev_scripts_common.PROFILES_DIR

_FILE_NAME_RE: Final[re.Pattern[str]] = re.compile(
    rf"^V{re.escape(dev_scripts_common.SPECIFICATION_VERSION_TEXT)}"
    r"_SSP-(?P<number>[0-9]{3})\.yaml$"
)


def _profile_paths() -> List[pathlib.Path]:
    return sorted(_PROFILES_DIR.glob("*/*.yaml"))


def _identifier_of(path: pathlib.Path) -> str:
    match = _FILE_NAME_RE.match(path.name)
    assert match is not None, path
    return (
        f"{dev_scripts_common.PROFILE_IDENTIFIER_PREFIX}{path.parent.name}"
        f"/SSP-{match.group('number')}"
    )


def _operation_ids_of(
    path: pathlib.Path, by_method_path: Dict[Tuple[str, str], str]
) -> Set[str]:
    with path.open(encoding="utf-8") as fid:
        document = yaml.safe_load(fid)

    result: Set[str] = set()
    for operation_path, item in document["paths"].items():
        for method, operation in item.items():
            if isinstance(operation, dict) and "operationId" in operation:
                result.add(by_method_path[(method.upper(), operation_path)])
    return result


def _names(functions: FrozenSet[Callable[..., object]]) -> Set[Tuple[str, str]]:
    return {
        (function.__module__.split(".")[-1], function.__name__)
        for function in functions
    }


class TestProfiles(unittest.TestCase):
    def test_the_profiles_of_the_specification(self) -> None:
        paths = _profile_paths()
        self.assertEqual(34, len(paths))
        self.assertEqual(
            sorted(_identifier_of(path) for path in paths),
            sorted(profile.identifier for profile in profiles.PROFILES),
        )
        self.assertEqual(len(profiles.PROFILES), len(profiles.BY_IDENTIFIER))

    def test_the_versions_of_the_documents(self) -> None:
        for path in _profile_paths():
            with self.subTest(path=path.relative_to(_PROFILES_DIR).as_posix()):
                with path.open(encoding="utf-8") as fid:
                    version = yaml.safe_load(fid)["info"]["version"]
                self.assertRegex(
                    version,
                    rf"^V{re.escape(dev_scripts_common.SPECIFICATION_VERSION_TEXT)}"
                    rf"\.[0-9]+_{_identifier_of(path).rsplit('/', 1)[-1]}$",
                )

    def test_the_functions_of_each_profile(self) -> None:
        by_method_path = {
            (operation.method, operation.path): operation.operation_id
            for operation in conformance.load_operations().values()
        }
        implementations = [
            implementation
            for module in conformance.api_modules()
            for implementation in conformance.implementations_of(module)
        ]

        for path in _profile_paths():
            identifier = _identifier_of(path)
            with self.subTest(profile=identifier):
                operation_ids = _operation_ids_of(path, by_method_path)

                expected = {
                    (implementation.module, implementation.name)
                    for implementation in implementations
                    if implementation.operation_id in operation_ids
                }
                implemented = {
                    implementation.operation_id
                    for implementation in implementations
                    if implementation.operation_id in operation_ids
                }

                self.assertEqual(operation_ids, implemented)
                self.assertEqual(
                    sorted(expected),
                    sorted(_names(profiles.BY_IDENTIFIER[identifier].functions)),
                )

    def test_the_module_is_up_to_date(self) -> None:
        text = generate_profiles.module_path().read_text(encoding="utf-8")
        self.assertEqual(
            text,
            generate_profiles.regenerate(text),
            "Run dev/dev_scripts/generate_profiles.py",
        )

    def test_functions_of_ignores_the_unknown_profiles(self) -> None:
        read = profiles.SUBMODEL_REPOSITORY_SERVICE_SPECIFICATION_SSP_002
        proprietary = (
            "https://basyx.org/aas/API/3/2/SubmodelRepositoryServiceSpecification"
            "/SSP-001"
        )
        earlier_version = (
            aas_types.ServiceSpecificationProfileEnum.SUBMODEL_REPOSITORY_SERVICE_SPECIFICATION_SSP_001_V3_1
        )
        got = profiles.functions_of(
            [read.identifier, proprietary, earlier_version.value]
        )
        self.assertEqual(read.functions, got)
        self.assertIn(submodel_repository.get_submodel_by_id, got)
        self.assertNotIn(submodel_repository.put_submodel_by_id, got)
        self.assertIn(description.get_self_description, got)
        self.assertIn(description.get_self_description_profiles, got)

    def test_functions_of_unites_the_profiles(self) -> None:
        got = profiles.functions_of(
            [
                profiles.SUBMODEL_REPOSITORY_SERVICE_SPECIFICATION_SSP_002.identifier,
                profiles.SUBMODEL_REPOSITORY_SERVICE_SPECIFICATION_SSP_005.identifier,
            ]
        )
        self.assertIn(submodel_repository.get_submodel_by_id, got)
        self.assertIn(submodel_repository.query_submodels, got)
        self.assertIn(submodel_repository.query_submodel_ids, got)


if __name__ == "__main__":
    unittest.main()
