# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Update the OpenAPI documents in the test data from ``admin-shell-io/aas-specs-api``.

The unit tests check the client against these copies, so updating them is
a deliberate step: run this script, inspect ``git diff``, fix what the tests
report, and commit the copies together with the fixes.

By default, the script takes the newest release tag ``v<major>.<minor>.<patch>`` of
the version which the client implements, ``SPECIFICATION_VERSION`` in
``dev/dev_scripts/common.py``. It also reports the release tags of the later
versions, if there are any, so that you know when a new version of
the specification is out.
"""

import argparse
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Final, List, Mapping, Optional, Sequence, Tuple

import dev_scripts.common as dev_scripts_common

_REPOSITORY_URL: Final[str] = "https://github.com/admin-shell-io/aas-specs-api.git"

_VERSION: Final[str] = dev_scripts_common.SPECIFICATION_VERSION_TEXT

#: Copies of the OpenAPI documents, by their paths upstream
_TARGETS: Final[Mapping[str, pathlib.Path]] = {
    f"Entire-API-Collection/V{_VERSION}.yaml": (
        dev_scripts_common.ENTIRE_API_COLLECTION_PATH
    ),
    "Part2-API-Schemas/openapi.yaml": dev_scripts_common.PART2_API_SCHEMAS_PATH,
}

#: Pattern of the normative documents of the profiles in the upstream repository
_PROFILE_GLOB: Final[str] = f"*ServiceSpecification/V{_VERSION}_SSP-*.yaml"

_RELEASE_TAG_RE: Final[re.Pattern[str]] = re.compile(
    r"^v(?P<major>[0-9]+)\.(?P<minor>[0-9]+)\.(?P<patch>[0-9]+)$"
)


def _release_tags() -> List[Tuple[Tuple[int, int, int], str]]:
    """List the release tags of the upstream repository with their versions."""
    output = subprocess.check_output(
        ["git", "ls-remote", "--tags", "--refs", _REPOSITORY_URL], text=True
    )

    result: List[Tuple[Tuple[int, int, int], str]] = []
    for line in output.splitlines():
        tag = line.split("\t", 1)[1][len("refs/tags/") :]
        match = _RELEASE_TAG_RE.match(tag)
        if match is not None:
            version = (
                int(match.group("major")),
                int(match.group("minor")),
                int(match.group("patch")),
            )
            result.append((version, tag))

    return sorted(result)


def _newest_tag_of_the_version(
    tags: Sequence[Tuple[Tuple[int, int, int], str]],
) -> Optional[str]:
    candidates = [
        tag
        for version, tag in tags
        if version[:2] == dev_scripts_common.SPECIFICATION_VERSION
    ]
    return candidates[-1] if len(candidates) > 0 else None


def _render_readme(ref: str, commit: str) -> str:
    entire = dev_scripts_common.ENTIRE_API_COLLECTION_PATH.name
    return f"""\
OpenAPI from the Specification
==============================

The OpenAPI documents in this directory are copied unchanged from
`admin-shell-io/aas-specs-api`_ at ``{ref}`` (commit ``{commit}``), licensed under
CC BY 4.0:

* ``{entire}`` is ``Entire-API-Collection/V{_VERSION}.yaml``,
* ``Part2-API-Schemas-openapi.yaml`` is ``Part2-API-Schemas/openapi.yaml``, and
* ``profiles/<ServiceSpecification>/V{_VERSION}_SSP-<number>.yaml`` are the normative
  documents of the profiles, ``<ServiceSpecification>/V{_VERSION}_SSP-<number>.yaml``.

Do not edit them by hand. Update them with::

    python dev/dev_scripts/update_openapi.py

The workflow ``.github/workflows/check-openapi.yml`` runs the tests which depend on
them whenever they change.

.. _admin-shell-io/aas-specs-api: https://github.com/admin-shell-io/aas-specs-api
"""


def _copy(source_dir: pathlib.Path, target_dir: pathlib.Path) -> None:
    # NOTE (mristin):
    # We remove the old copies first, so that the copies of the previous version
    # disappear when moving to a new version.
    for path in target_dir.glob("*.yaml"):
        path.unlink()

    for relative, target in _TARGETS.items():
        shutil.copyfile(source_dir / relative, target)

    profiles_dir = target_dir / "profiles"

    # NOTE (mristin):
    # We remove the old documents of the profiles first, so that a profile
    # removed upstream also disappears here. Only the YAML files are removed,
    # the README stays.
    for path in profiles_dir.glob("*/*.yaml"):
        path.unlink()
    for path in profiles_dir.iterdir():
        if path.is_dir() and not any(path.iterdir()):
            path.rmdir()

    sources = sorted(source_dir.glob(_PROFILE_GLOB))
    if len(sources) == 0:
        raise RuntimeError(
            f"No documents of the profiles matched {_PROFILE_GLOB!r} in {source_dir}"
        )

    for source in sources:
        target = profiles_dir / source.parent.name / source.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)


def main() -> int:
    """Execute the main routine."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ref",
        help=(
            "Tag or branch of aas-specs-api to copy from; "
            f"if not given, the newest release tag v{_VERSION}.<patch>"
        ),
    )
    args = parser.parse_args()

    tags = _release_tags()

    ref: Optional[str] = args.ref
    if ref is None:
        ref = _newest_tag_of_the_version(tags)
        if ref is None:
            print(
                f"There is no release tag v{_VERSION}.* in {_REPOSITORY_URL}",
                file=sys.stderr,
            )
            return 1

    later = [
        tag
        for version, tag in tags
        if version[:2] > dev_scripts_common.SPECIFICATION_VERSION
    ]
    if len(later) > 0:
        print(
            f"Note: there are release tags of later versions: {', '.join(later)}",
            file=sys.stderr,
        )

    target_dir = dev_scripts_common.OPENAPI_DIR

    with tempfile.TemporaryDirectory() as tmp:
        clone_dir = pathlib.Path(tmp) / "aas-specs-api"
        print(f"Cloning {_REPOSITORY_URL} at {ref} ...")
        subprocess.check_call(
            [
                "git",
                "-c",
                "advice.detachedHead=false",
                "clone",
                "--quiet",
                "--depth",
                "1",
                "--branch",
                ref,
                _REPOSITORY_URL,
                str(clone_dir),
            ]
        )
        commit = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=clone_dir, text=True
        ).strip()

        _copy(clone_dir, target_dir)

    (target_dir / "README.rst").write_text(
        _render_readme(ref, commit), encoding="utf-8"
    )

    print(
        f"Copied the OpenAPI from {ref} (commit {commit}) to {target_dir}. "
        f"Inspect the changes with: git diff --stat -- {target_dir}"
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())
