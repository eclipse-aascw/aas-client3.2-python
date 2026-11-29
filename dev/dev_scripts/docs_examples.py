# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Extract the examples in Python from the pages of the getting started.

The unit tests check that the examples compile and refer only to the functions
which the client has, and the live tests run them against the servers, so that
the getting started does not drift from the client.

The pages are taken in the order of their table of contents, since the examples
on a page, and the pages of the tutorial, build on each other. An example which
can not run against the servers of the live tests is preceded by the comment
``.. skip-live-test: <reason>``.
"""

import dataclasses
import pathlib
import re
import textwrap
from typing import Final, List, Optional

import dev_scripts.common as dev_scripts_common

#: Directory of the pages of the getting started
GETTING_STARTED_DIR: Final[pathlib.Path] = (
    dev_scripts_common.REPO_ROOT / "docs" / "source" / "getting_started"
)

_TOCTREE_RE: Final[re.Pattern[str]] = re.compile(r"^\.\. toctree::")

_CODE_BLOCK_RE: Final[re.Pattern[str]] = re.compile(r"^\.\. code-block:: python\s*$")

_SKIP_RE: Final[re.Pattern[str]] = re.compile(r"^\.\. skip-live-test: (?P<reason>.+)$")


@dataclasses.dataclass(frozen=True)
class Example:
    """Represent an example in Python on a page."""

    #: Page which contains the example
    path: pathlib.Path

    #: Line of the directive ``code-block``, starting at 1
    line: int

    #: Code of the example, without the indentation
    code: str

    #: Why the live tests do not run the example, if they do not
    skip_reason: Optional[str]


def pages(
    index: pathlib.Path = GETTING_STARTED_DIR / "index.rst",
) -> List[pathlib.Path]:
    """List the pages in the order of the tables of contents, starting at index."""
    result = [index]

    lines = index.read_text(encoding="utf-8").splitlines()
    in_toctree = False
    for line in lines:
        if _TOCTREE_RE.match(line):
            in_toctree = True
            continue

        if not in_toctree:
            continue

        if line.strip() == "" or line.strip().startswith(":"):
            continue

        if not line.startswith(" "):
            in_toctree = False
            continue

        entry = index.parent / f"{line.strip()}.rst"
        if entry.name == "index.rst":
            result.extend(pages(entry))
        else:
            result.append(entry)

    return result


def examples_of(path: pathlib.Path) -> List[Example]:
    """Extract the examples in Python from the page :paramref:`path`."""
    lines = path.read_text(encoding="utf-8").splitlines()

    result: List[Example] = []
    i = 0
    while i < len(lines):
        if _CODE_BLOCK_RE.match(lines[i]) is None:
            i += 1
            continue

        skip_reason: Optional[str] = None
        j = i - 1
        while j >= 0 and lines[j].strip() == "":
            j -= 1
        if j >= 0:
            match = _SKIP_RE.match(lines[j])
            if match is not None:
                skip_reason = match.group("reason")

        start = i
        i += 1
        body: List[str] = []
        while i < len(lines) and (lines[i].strip() == "" or lines[i].startswith(" ")):
            body.append(lines[i])
            i += 1

        result.append(
            Example(
                path=path,
                line=start + 1,
                code=textwrap.dedent("\n".join(body)).strip() + "\n",
                skip_reason=skip_reason,
            )
        )

    return result


def all_examples() -> List[Example]:
    """Extract the examples of all the pages, in the order of the pages."""
    return [example for path in pages() for example in examples_of(path)]
