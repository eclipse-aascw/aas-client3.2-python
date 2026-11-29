# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Generate the modules of ``aas_testing_client3_2.concurrent`` from the testing client.

Each module mirrors the module of the same name in ``aas_testing_client3_2``.
The operations are re-exported as they are, except for the resources which
the history of the concurrent testing client tracks (see :py:data:`TRACKED`):

* the writes of a whole resource are recorded in the history,
* the reads of a resource by its identifier are checked against the history, and
* the writes which change a resource only in part stop tracking it.

Run the script after changing the functions of the testing client. The unit test
``dev/tests/test_testing_client_concurrent.py`` checks that the modules are up to
date, and ``--check`` tells it, too.
"""

import argparse
import ast
import importlib
import inspect
import pathlib
import pkgutil
import sys
import textwrap
from typing import Dict, Final, List, Set, Tuple

import black

import aas_client3_2

import dev_scripts.common as dev_scripts_common

#: Directory of the generated modules
PACKAGE: Final[pathlib.Path] = (
    dev_scripts_common.REPO_ROOT
    / "aas-testing-client3.2"
    / "aas_testing_client3_2"
    / "concurrent"
)

#: For each tracked module, the kind of its resource, and how the operations
#: relate to it
TRACKED: Final[Dict[str, Dict[str, object]]] = {
    "submodel_repository": {
        "kind": "submodel",
        "writes": {
            "post_submodel": ("submodel.id", "submodel"),
            "put_submodel_by_id": ("submodel_identifier", "submodel"),
            "delete_submodel_by_id": ("submodel_identifier", "None"),
        },
        "reads": {
            "get_submodel_by_id": (
                "submodel_identifier",
                (
                    "_tracking.representation(extent) "
                    "if level in (None, aas_types.Level.DEEP) else None"
                ),
            ),
        },
        # All the other operations which change the server change a submodel in part
        "untrack_all_others": "submodel_identifier",
        "untrack": {},
        "bulk": {},
    },
    "aas_repository": {
        "kind": "shell",
        "writes": {
            "post_asset_administration_shell": (
                "asset_administration_shell.id",
                "asset_administration_shell",
            ),
            "put_asset_administration_shell_by_id": (
                "aas_identifier",
                "asset_administration_shell",
            ),
            "delete_asset_administration_shell_by_id": ("aas_identifier", "None"),
        },
        "reads": {
            "get_asset_administration_shell_by_id": (
                "aas_identifier",
                "_tracking.representation(None)",
            ),
        },
        "untrack_all_others": None,
        "untrack": {
            "put_asset_information": "aas_identifier",
            "post_submodel_reference": "aas_identifier",
            "delete_submodel_reference": "aas_identifier",
            "put_thumbnail": "aas_identifier",
            "delete_thumbnail": "aas_identifier",
            "delete_submodel_by_id": "aas_identifier",
        },
        "bulk": {},
    },
    "concept_description_repository": {
        "kind": "concept description",
        "writes": {
            "post_concept_description": (
                "concept_description.id",
                "concept_description",
            ),
            "put_concept_description_by_id": ("cd_identifier", "concept_description"),
            "delete_concept_description_by_id": ("cd_identifier", "None"),
        },
        "reads": {
            "get_concept_description_by_id": (
                "cd_identifier",
                "_tracking.representation(None)",
            ),
        },
        "untrack_all_others": None,
        "untrack": {},
        "bulk": {},
    },
    "aas_registry": {
        "kind": "shell descriptor",
        "writes": {
            "post_asset_administration_shell_descriptor": (
                "asset_administration_shell_descriptor.id",
                "asset_administration_shell_descriptor",
            ),
            "put_asset_administration_shell_descriptor_by_id": (
                "aas_identifier",
                "asset_administration_shell_descriptor",
            ),
            "delete_asset_administration_shell_descriptor_by_id": (
                "aas_identifier",
                "None",
            ),
        },
        "reads": {
            "get_asset_administration_shell_descriptor_by_id": (
                "aas_identifier",
                "_tracking.representation(None)",
            ),
        },
        "untrack_all_others": None,
        "untrack": {
            "post_submodel_descriptor_through_superpath": "aas_identifier",
            "put_submodel_descriptor_by_id_through_superpath": "aas_identifier",
            "delete_submodel_descriptor_by_id_through_superpath": "aas_identifier",
        },
        "bulk": {
            "bulk_post_asset_administration_shell_descriptor": (
                "asset_administration_shell_descriptors",
                ".id",
            ),
            "bulk_put_asset_administration_shell_descriptor_by_id": (
                "asset_administration_shell_descriptors",
                ".id",
            ),
            "bulk_delete_asset_administration_shell_descriptor_by_id": (
                "aas_identifiers",
                "",
            ),
        },
    },
    "submodel_registry": {
        "kind": "submodel descriptor",
        "writes": {
            "post_submodel_descriptor": (
                "submodel_descriptor.id",
                "submodel_descriptor",
            ),
            "put_submodel_descriptor_by_id": (
                "submodel_identifier",
                "submodel_descriptor",
            ),
            "delete_submodel_descriptor_by_id": ("submodel_identifier", "None"),
        },
        "reads": {
            "get_submodel_descriptor_by_id": (
                "submodel_identifier",
                "_tracking.representation(None)",
            ),
        },
        "untrack_all_others": None,
        "untrack": {},
        "bulk": {
            "bulk_post_submodel": ("submodel_descriptors", ".id"),
            "bulk_put_submodel_descriptors_by_id": ("submodel_descriptors", ".id"),
            "bulk_delete_submodel_descriptors_by_id": ("submodel_identifiers", ""),
        },
    },
}

MUTATING_PREFIXES: Final[Tuple[str, ...]] = ("post_", "put_", "patch_", "delete_")


def header_of(source_lines: List[str], node: ast.FunctionDef) -> str:
    first_body = node.body[0]
    return "".join(source_lines[node.lineno - 1 : first_body.lineno - 1])


def call_arguments(node: ast.FunctionDef) -> str:
    positional = [argument.arg for argument in node.args.args]
    keyword = [f"{argument.arg}={argument.arg}" for argument in node.args.kwonlyargs]
    return ", ".join(positional + keyword)


def returns_none(node: ast.FunctionDef) -> bool:
    return isinstance(node.returns, ast.Constant) and node.returns.value is None


def names_in(text: str) -> Set[str]:
    tree = ast.parse(text + "\n    pass\n")
    result: Set[str] = set()
    for something in ast.walk(tree):
        if isinstance(something, ast.Name):
            result.add(something.id)
    return result


def generate() -> Dict[str, str]:
    """Generate the text of each module, keyed by the name of the module."""
    result: Dict[str, str] = {}
    for info in pkgutil.iter_modules(aas_client3_2.__path__):
        if info.name.startswith("_"):
            continue
        try:
            base = importlib.import_module(f"aas_testing_client3_2.{info.name}")
        except ImportError:
            continue

        source = inspect.getsource(base)
        lines = source.splitlines(keepends=True)
        tree = ast.parse(source)

        public = [
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and not node.name.startswith("_")
        ]
        config = TRACKED.get(info.name)

        functions: List[str] = []
        reexports: List[str] = []
        used_names: Set[str] = set()

        for node in public:
            name = node.name
            header = header_of(lines, node)
            arguments = call_arguments(node)
            ret = "" if returns_none(node) else "return "
            see = f"    See :py:func:`aas_testing_client3_2.{info.name}.{name}`."

            body = None
            if config is not None:
                writes = config["writes"]
                reads = config["reads"]
                untrack = config["untrack"]
                bulk = config["bulk"]
                assert isinstance(writes, dict)
                assert isinstance(reads, dict)
                assert isinstance(untrack, dict)
                assert isinstance(bulk, dict)

                if name in writes:
                    identifier, instance = writes[name]
                    body = (
                        f'    """\n    Write the whole {config["kind"]}, and record the write in the history.\n\n{see}\n    """\n'
                        f"    with _tracking.writing(\n"
                        f"        server, _key(server, {identifier}), {instance}\n"
                        f"    ):\n"
                        f"        {ret}_base.{name}({arguments})\n"
                    )
                elif name in reads:
                    identifier, represent = reads[name]
                    body = (
                        f'    """\n    Read the {config["kind"]}, and check the read against the history.\n\n{see}\n    """\n'
                        f"    return _tracking.reading(\n"
                        f"        server,\n"
                        f"        _key(server, {identifier}),\n"
                        f"        lambda: _base.{name}({arguments}),\n"
                        f"        {represent},\n"
                        f"    )\n"
                    )
                    used_names.add("aas_types")
                elif name in bulk:
                    collection, attribute = bulk[name]
                    body = (
                        f'    """\n    Start the bulk operation, and stop tracking its resources.\n\n'
                        f"{see}\n\n"
                        f"    The bulk operation changes the resources asynchronously, so their\n"
                        f'    reads are not checked any more.\n    """\n'
                        f"    for item in {collection}:\n"
                        f"        _tracking.untrack(server, _key(server, item{attribute}))\n"
                        f"    {ret}_base.{name}({arguments})\n"
                    )
                elif name in untrack or (
                    config["untrack_all_others"] is not None
                    and name.startswith(MUTATING_PREFIXES)
                ):
                    identifier = untrack.get(name, config["untrack_all_others"])
                    body = (
                        f'    """\n    Change the {config["kind"]} in part, and stop tracking it.\n\n'
                        f"{see}\n\n"
                        f"    The operation changes the {config['kind']} only in part, so its reads\n"
                        f'    are not checked any more.\n    """\n'
                        f"    _tracking.untrack(server, _key(server, {identifier}))\n"
                        f"    {ret}_base.{name}({arguments})\n"
                    )

            if body is None:
                reexports.append(f"{name} = _base.{name}")
            else:
                functions.append(header + body)
                used_names |= names_in(header)

        imports: List[str] = []
        for statement in tree.body:
            if isinstance(statement, (ast.Import, ast.ImportFrom)):
                bound = [
                    (alias.asname or alias.name).split(".")[0]
                    for alias in statement.names
                ]
                if any(name in used_names for name in bound):
                    if (
                        isinstance(statement, ast.ImportFrom)
                        and statement.module == "typing"
                    ):
                        names = [
                            alias.name
                            for alias in statement.names
                            if alias.name in used_names
                        ]
                        imports.append(f"from typing import {', '.join(names)}")
                    else:
                        imports.append(ast.unparse(statement))

        title = base.__doc__.strip().splitlines()[0] if base.__doc__ else info.name
        paragraphs = [
            f"{title.rstrip('.')}, from several threads at once.",
            f"This module mirrors :py:mod:`aas_testing_client3_2.{info.name}`, with the "
            "same contracts of each single call, which hold also when the calls "
            "overlap. "
            + (
                "If the transport of the server carries a history (see "
                ":py:mod:`aas_testing_client3_2.concurrent.history`), the writes of "
                f"whole {config['kind']}s are recorded in it, and every read of "
                f"a {config['kind']} by its identifier is checked against them."
                if config is not None
                else "The resources of this API are not tracked in a history, so "
                "the operations are the same as there."
            ),
        ]
        # REUSE-IgnoreStart
        text: List[str] = [
            "# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS",
            "#",
            "# SPDX-License-Identifier: MIT",
            "",
            '"""',
        ]
        # REUSE-IgnoreEnd
        for i, paragraph in enumerate(paragraphs):
            if i > 0:
                text.append("")
            text += textwrap.wrap(
                paragraph, width=88, break_long_words=False, break_on_hyphens=False
            )
        text += ['"""', ""]

        def group(statement: str) -> Tuple[int, str]:
            if statement.startswith(("from typing", "import typing")):
                return (0, statement)
            if "aas_client3_2" in statement:
                return (2, statement)
            return (1, statement)

        ordered = sorted(imports, key=group)
        previous = None
        for import_text in ordered:
            if previous is not None and group(import_text)[0] != previous:
                text.append("")
            text.append(import_text)
            previous = group(import_text)[0]
        if config is not None:
            text += ["", "from aas_testing_client3_2 import _tracking"]
        text += [f"from aas_testing_client3_2 import {info.name} as _base", ""]
        if config is not None:
            text += [
                "",
                "def _key(server: http.Server, identifier: str) -> object:",
                f'    """Identify the {config["kind"]} in the history of the server."""',
                f'    return ("{config["kind"]}", server.base_url, identifier)',
                "",
            ]
        if reexports:
            text += [
                "",
                "# region Operations which are the same as in the testing client",
                "",
            ]
            text += reexports
            text += ["", "# endregion", ""]
        for function in functions:
            text += ["", function]

        result[info.name] = black.format_str("\n".join(text) + "\n", mode=black.Mode())

    return result


def main() -> int:
    """Execute the main routine."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Only check that the modules are up to date, without changing them",
    )
    args = parser.parse_args()

    out_of_date: List[str] = []
    for name, text in generate().items():
        path = PACKAGE / f"{name}.py"
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                out_of_date.append(str(path))
        else:
            path.write_text(text, encoding="utf-8")
            print(f"Generated {path}.")

    if len(out_of_date) > 0:
        print(
            f"Out of date; run {pathlib.Path(__file__).name}: "
            + ", ".join(out_of_date),
            file=sys.stderr,
        )
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
