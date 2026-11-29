# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Check that the documentation is in sync with the modules of the client.

* The API reference has exactly one page per public module, which documents it.
* The getting started has a chapter for every API module, and lists all its pages.
* The examples of the getting started compile, and refer only to the functions,
  classes and constants which the modules have, so that renaming one in the client
  breaks this test rather than the documentation. The live tests run the examples.
* The docstrings of the modules do not refer to parameters with the role paramref,
  since a module has no parameters, and Sphinx can not resolve the reference.
"""

import ast
import importlib
import pathlib
import pkgutil
import re
import types
import unittest
from typing import Dict, Final, List, Set, Tuple

import aas_client3_2

import dev_scripts.common as dev_scripts_common
import dev_scripts.openapi_conformance as conformance
import dev_scripts.docs_examples as docs_examples

_DOCS_DIR: Final[pathlib.Path] = dev_scripts_common.REPO_ROOT / "docs" / "source"

_API_DIR: Final[pathlib.Path] = _DOCS_DIR / "api"

#: Packages whose modules the examples may refer to, checked attribute by attribute
_CHECKED_PACKAGES: Final[Tuple[str, ...]] = (
    "aas_client3_2",
    "aas_testing_client3_2",
    "aas_core3_2",
)


def _public_modules() -> List[str]:
    return sorted(
        module.name
        for module in pkgutil.iter_modules(aas_client3_2.__path__)
        if not module.name.startswith("_")
    )


def _toctree_entries(path: pathlib.Path) -> List[str]:
    entries: List[str] = []
    in_toctree = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith(".. toctree::"):
            in_toctree = True
        elif in_toctree and line.startswith(" ") and not line.strip().startswith(":"):
            if line.strip() != "":
                entries.append(line.strip())
        elif in_toctree and line.strip() != "" and not line.startswith(" "):
            in_toctree = False
    return entries


def _imported_modules(tree: ast.AST) -> Dict[str, types.ModuleType]:
    """Map the names bound by the imports of the checked packages to the modules."""
    result: Dict[str, types.ModuleType] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module is not None:
            if not node.module.startswith(_CHECKED_PACKAGES):
                continue
            for alias in node.names:
                module = importlib.import_module(f"{node.module}.{alias.name}")
                result[alias.asname or alias.name] = module
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith(_CHECKED_PACKAGES) and alias.asname:
                    result[alias.asname] = importlib.import_module(alias.name)
    return result


class TestAPIReference(unittest.TestCase):
    def test_one_page_per_public_module(self) -> None:
        pages = sorted(
            path.stem for path in _API_DIR.glob("*.rst") if path.stem != "index"
        )
        self.assertEqual(_public_modules(), pages)

    def test_each_page_documents_its_module(self) -> None:
        for name in _public_modules():
            with self.subTest(module=name):
                text = (_API_DIR / f"{name}.rst").read_text(encoding="utf-8")
                self.assertIn(f".. automodule:: aas_client3_2.{name}\n", text)

    def test_the_index_lists_all_the_pages(self) -> None:
        self.assertEqual(
            _public_modules(), sorted(_toctree_entries(_API_DIR / "index.rst"))
        )


class TestModuleDocstrings(unittest.TestCase):
    def test_no_paramref(self) -> None:
        for directory in ("aas_client3_2", "aas-testing-client3.2", "dev"):
            for path in sorted(
                (dev_scripts_common.REPO_ROOT / directory).rglob("*.py")
            ):
                with self.subTest(path=path):
                    docstring = ast.get_docstring(
                        ast.parse(path.read_text(encoding="utf-8")), clean=False
                    )
                    self.assertNotIn(
                        ":paramref:",
                        docstring or "",
                        "A module has no parameters; name the argument in "
                        "double back-quotes instead",
                    )


class TestGettingStarted(unittest.TestCase):
    def test_every_page_is_listed(self) -> None:
        listed = set(docs_examples.pages())
        present = set(docs_examples.GETTING_STARTED_DIR.rglob("*.rst"))
        self.assertEqual(
            sorted(str(path) for path in present),
            sorted(str(path) for path in listed),
        )

    def test_a_chapter_for_every_api_module(self) -> None:
        expected: Set[str] = {
            module.__name__.split(".")[-1] for module in conformance.api_modules()
        } | {"profiles"}
        chapters = {
            path.stem
            for path in (docs_examples.GETTING_STARTED_DIR / "modules").glob("*.rst")
            if path.stem != "index"
        }
        self.assertEqual(sorted(expected), sorted(chapters))

    def test_the_examples_refer_to_what_exists(self) -> None:
        examples = docs_examples.all_examples()
        self.assertGreater(len(examples), 0)

        for example in examples:
            location = (
                f"{example.path.relative_to(docs_examples.GETTING_STARTED_DIR)}"
                f":{example.line}"
            )
            with self.subTest(example=location):
                tree = ast.parse(example.code, filename=location)
                compile(tree, location, "exec")

                modules = _imported_modules(tree)
                for node in ast.walk(tree):
                    if (
                        isinstance(node, ast.Attribute)
                        and isinstance(node.value, ast.Name)
                        and node.value.id in modules
                    ):
                        module = modules[node.value.id]
                        self.assertTrue(
                            hasattr(module, node.attr),
                            f"{module.__name__} has no {node.attr}",
                        )

    def test_the_appetizers_in_the_readmes_refer_to_what_exists(self) -> None:
        for readme in (
            dev_scripts_common.REPO_ROOT / "README.rst",
            dev_scripts_common.REPO_ROOT / "aas-testing-client3.2" / "README.rst",
        ):
            with self.subTest(readme=str(readme)):
                (example,) = docs_examples.examples_of(readme)
                tree = ast.parse(example.code, filename=str(readme))
                compile(tree, str(readme), "exec")

                modules = _imported_modules(tree)
                self.assertIn("submodel_repository", modules)
                for node in ast.walk(tree):
                    if (
                        isinstance(node, ast.Attribute)
                        and isinstance(node.value, ast.Name)
                        and node.value.id in modules
                    ):
                        module = modules[node.value.id]
                        self.assertTrue(
                            hasattr(module, node.attr),
                            f"{module.__name__} has no {node.attr}",
                        )

    def test_the_examples_name_the_ports_of_the_live_tests(self) -> None:
        # NOTE (mristin):
        # The live tests replace these addresses with the base URLs of the servers
        # under test, so the examples must not use any other local address.
        allowed = {f"http://localhost:{port}" for port in range(5004, 5012)}
        for example in docs_examples.all_examples():
            for address in re.findall(r"http://localhost:\d+", example.code):
                self.assertIn(address, allowed, f"{example.path}:{example.line}")


if __name__ == "__main__":
    unittest.main()
