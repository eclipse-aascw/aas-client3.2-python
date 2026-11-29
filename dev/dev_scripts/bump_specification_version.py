# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Move the client to a new version of the specification Part 2.

The client of each version of Part 2 is a separate package,
``aas-client<major>.<minor>``, so that the clients of different versions can be
installed side by side, like the SDKs ``aas-core<major>.<minor>``.
Start the new client as a copy of the repository of the previous one, and run this
script in the copy, on a clean working tree, for example::

    python dev/dev_scripts/bump_specification_version.py --to 3.3

The script does only the mechanical part, which is safe to do blindly:

* it renames the packages and their directories (``aas_client3_2``,
  ``aas-testing-client3.2`` *etc.*), and the SDK (``aas_core3_2``,
  ``aas-core3.2``), which you can set separately with ``--aas-core``, since
  Part 1 and Part 2 need not share the version,
* the environment variables ``AAS_CLIENT3_2_*``,
* the base URL of the tests (``https://example.com/api/v3.2``), also in the golden
  files,
* the links to the prose of Part 2 (``.../IDTA-01002/v3.2/...``), and the version
  in the descriptions of the packages,
* ``SPECIFICATION_VERSION`` in ``dev/dev_scripts/common.py``, from which the other
  development scripts and the tests derive the names of the OpenAPI documents and
  the identifiers of the profiles.

It leaves the copies of the upstream documents in the test data untouched. At the
end, it lists all the remaining mentions of the old version, which need a human:
the quotes and the section names of the prose, the interfaces of the endpoints
(such as ``SUBMODEL-3.2``), the links to Part 1, the pinned versions of
the dependencies, the changelog *etc.* Then follow the steps it prints.
"""

import argparse
import pathlib
import re
import shutil
import subprocess
import sys
from typing import Final, List, Optional, Sequence, Tuple

import dev_scripts.common as dev_scripts_common

#: Directories of the copies of the upstream documents, relative to the repository,
#: which are never changed by this script
_UPSTREAM_COPIES: Final[Tuple[str, ...]] = (
    "dev/test_data/openapi/",
    "dev/test_data/query_language/",
)

_VERSION_RE: Final[re.Pattern[str]] = re.compile(
    r"^(?P<major>[0-9]+)\.(?P<minor>[0-9]+)$"
)


def _parse_version(text: str) -> Tuple[int, int]:
    match = _VERSION_RE.match(text)
    if match is None:
        raise argparse.ArgumentTypeError(
            f"Expected a version as <major>.<minor>, but got: {text!r}"
        )
    return int(match.group("major")), int(match.group("minor"))


def replacements(
    old: Tuple[int, int],
    new: Tuple[int, int],
    old_aas_core: Tuple[int, int],
    new_aas_core: Tuple[int, int],
) -> List[Tuple[str, str]]:
    """List the mechanical replacements of the text, in the order of application."""

    def dot(version: Tuple[int, int]) -> str:
        return f"{version[0]}.{version[1]}"

    def underscore(version: Tuple[int, int]) -> str:
        return f"{version[0]}_{version[1]}"

    return [
        (
            f"aas_testing_client{underscore(old)}",
            f"aas_testing_client{underscore(new)}",
        ),
        (f"aas-testing-client{dot(old)}", f"aas-testing-client{dot(new)}"),
        (f"aas_client{underscore(old)}", f"aas_client{underscore(new)}"),
        (f"aas-client{dot(old)}", f"aas-client{dot(new)}"),
        (f"AAS_CLIENT{underscore(old)}_", f"AAS_CLIENT{underscore(new)}_"),
        (f"aas_core{underscore(old_aas_core)}", f"aas_core{underscore(new_aas_core)}"),
        (f"aas-core{dot(old_aas_core)}", f"aas-core{dot(new_aas_core)}"),
        (
            f"https://example.com/api/v{dot(old)}",
            f"https://example.com/api/v{dot(new)}",
        ),
        (f"/IDTA-01002/v{dot(old)}/", f"/IDTA-01002/v{dot(new)}/"),
        (f"AAS V{dot(old)} servers", f"AAS V{dot(new)} servers"),
        (f"HTTP/REST API, version {dot(old)}", f"HTTP/REST API, version {dot(new)}"),
        (
            f"SPECIFICATION_VERSION: Final[Tuple[int, int]] = ({old[0]}, {old[1]})",
            f"SPECIFICATION_VERSION: Final[Tuple[int, int]] = ({new[0]}, {new[1]})",
        ),
    ]


def apply(text: str, pairs: Sequence[Tuple[str, str]]) -> str:
    """Apply the replacements :paramref:`pairs` to :paramref:`text`."""
    for old, new in pairs:
        text = text.replace(old, new)
    return text


def _tracked_files(repo_root: pathlib.Path) -> List[str]:
    output = subprocess.check_output(
        ["git", "ls-files", "-z"], cwd=repo_root, text=True
    )
    return [path for path in output.split("\0") if path != ""]


def _is_upstream_copy(path: str) -> bool:
    return any(path.startswith(prefix) for prefix in _UPSTREAM_COPIES)


def _read_text(path: pathlib.Path) -> Optional[str]:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None


def _renamed_directories(
    files: Sequence[str], pairs: Sequence[Tuple[str, str]]
) -> List[Tuple[str, str]]:
    """List the directories to rename, the deepest first, so that renames compose."""
    directories = set()
    for path in files:
        parts = pathlib.PurePosixPath(path).parts[:-1]
        for i in range(1, len(parts) + 1):
            directories.add(pathlib.PurePosixPath(*parts[:i]))

    result: List[Tuple[str, str]] = []
    for directory in sorted(directories, key=lambda d: -len(d.parts)):
        new_name = apply(directory.name, pairs)
        if new_name != directory.name:
            result.append((str(directory), str(directory.parent / new_name)))

    return result


def _review_pattern(old: Tuple[int, int], old_aas_core: Tuple[int, int]) -> str:
    versions = {old, old_aas_core}
    alternatives: List[str] = []
    for major, minor in sorted(versions):
        alternatives.extend(
            [
                rf"{major}\.{minor}(?![0-9])",
                rf"{major}_{minor}(?![0-9])",
                rf"{major}/{minor}/",
                rf"\({major}, {minor}\)",
            ]
        )
    return "|".join(alternatives)


def main() -> int:
    """Execute the main routine."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--to",
        type=_parse_version,
        required=True,
        help="New version of the specification Part 2, such as 3.3",
    )
    parser.add_argument(
        "--aas-core",
        type=_parse_version,
        help=(
            "New version of the SDK aas-core, such as 3.3; "
            "if not given, the same as --to"
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Only print what would change, without changing anything",
    )
    args = parser.parse_args()

    repo_root = dev_scripts_common.REPO_ROOT

    old: Tuple[int, int] = dev_scripts_common.SPECIFICATION_VERSION
    new: Tuple[int, int] = args.to

    # NOTE (mristin):
    # The SDK aas-core has so far followed the version of the specification, so we
    # take the old version of the SDK from the name of its package in
    # the dependencies, rather than assume it.
    pyproject = (repo_root / "pyproject.toml").read_text(encoding="utf-8")
    aas_core_match = re.search(r'"aas-core(?P<version>[0-9]+\.[0-9]+)', pyproject)
    if aas_core_match is None:
        print("Could not find the dependency on aas-core in pyproject.toml")
        return 1
    old_aas_core = _parse_version(aas_core_match.group("version"))
    new_aas_core: Tuple[int, int] = args.aas_core if args.aas_core is not None else new

    if new == old:
        print(f"The client already implements the version {old[0]}.{old[1]}")
        return 1

    if not args.dry_run:
        status = subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=repo_root, text=True
        )
        if status.strip() != "":
            print(
                "The working tree is not clean; commit or stash the changes first, "
                "so that you can review and revert the changes of this script.",
                file=sys.stderr,
            )
            return 1

    pairs = replacements(old, new, old_aas_core, new_aas_core)
    files = _tracked_files(repo_root)

    changed: List[str] = []
    for path in files:
        if _is_upstream_copy(path):
            continue

        text = _read_text(repo_root / path)
        if text is None:
            continue

        new_text = apply(text, pairs)
        if new_text != text:
            changed.append(path)
            if not args.dry_run:
                (repo_root / path).write_text(new_text, encoding="utf-8")

    # NOTE (mristin):
    # Python validates the cached bytecode by the time of the modification and
    # the size of the source. A replacement such as ``(3, 2)`` to ``(3, 3)`` keeps
    # the size, and may happen within the same second as the last compilation, so
    # the next script would run the stale bytecode. Hence we remove the caches.
    if not args.dry_run:
        for directory in sorted(
            {(repo_root / path).parent for path in changed if path.endswith(".py")}
        ):
            shutil.rmtree(directory / "__pycache__", ignore_errors=True)

    renames = _renamed_directories(
        [path for path in files if not _is_upstream_copy(path)], pairs
    )

    print(f"Changed the text of {len(changed)} files.")
    for source, target in renames:
        print(f"Renaming {source} to {target}")
        if not args.dry_run:
            subprocess.check_call(["git", "mv", source, target], cwd=repo_root)

    # NOTE (mristin):
    # We list the files anew, since the directories have been renamed.
    review: List[str] = []
    pattern = re.compile(_review_pattern(old, old_aas_core))
    for path in _tracked_files(repo_root) if not args.dry_run else files:
        if _is_upstream_copy(path):
            continue

        text = _read_text(repo_root / path)
        if text is None:
            continue

        if args.dry_run:
            text = apply(text, pairs)

        for line_number, line in enumerate(text.splitlines(), start=1):
            if pattern.search(line) is not None:
                review.append(f"{path}:{line_number}: {line.strip()[:120]}")

    print()
    print(f"Review these {len(review)} mentions of the old version by hand:")
    for item in review:
        print(f"  {item}")

    new_text_version = f"{new[0]}.{new[1]}"
    print()
    print("Next steps:")
    print(
        f"  1. Copy the OpenAPI of the new version: "
        f"python dev/dev_scripts/update_openapi.py (or --ref v{new_text_version}.0)"
    )
    print(
        f"  2. Install aas-core{new_aas_core[0]}.{new_aas_core[1]}, and the packages "
        f"anew: pip install -e . -e aas-testing-client{new_text_version}/ -e dev/"
    )
    print(
        "  3. Run the pre-commit checks; mypy reports the changes of aas-core, and "
        "the tests of the OpenAPI the missing or changed operations and profiles: "
        "python dev/continuous_integration/precommit.py"
    )
    print(
        "  4. Implement the new operations, regenerate the profiles with "
        "python dev/dev_scripts/generate_profiles.py, and re-record the golden "
        "files with python dev/dev_scripts/rerecord_tests.py if needed."
    )
    print(
        "  5. Reset the version of the packages and the changelog, and run "
        "the live tests against a server of the new version."
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())
