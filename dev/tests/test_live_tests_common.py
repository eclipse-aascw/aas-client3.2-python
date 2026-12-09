# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the helpers of the live tests."""

import unittest
from typing import Iterator, List, Optional

import aas_core3_2.types as aas_types

import live_tests.common as live_tests_common


class _Page:
    def __init__(self, items: List[int], cursor: Optional[str]) -> None:
        self.items = items
        self.paging_metadata = aas_types.PagingMetadata(cursor=cursor)

    def over_result_or_empty(self) -> Iterator[int]:
        return iter(self.items)


class TestIterate(unittest.TestCase):
    def test_endless_empty_pages(self) -> None:
        # NOTE (mristin):
        # The AASX Server gives a new cursor on every empty page.
        with self.assertRaises(AssertionError):
            list(
                live_tests_common.iterate(
                    lambda cursor: _Page([], str(int(cursor or "0") + 1))
                )
            )

    def test_empty_pages_between_items(self) -> None:
        empty = live_tests_common.MAX_EMPTY_PAGES_IN_A_ROW - 1
        pages = [_Page([1], "1")]
        pages.extend(_Page([], str(2 + index)) for index in range(empty))
        pages.append(_Page([2], None))

        self.assertEqual(
            [1, 2],
            list(
                live_tests_common.iterate(
                    lambda cursor: pages[0 if cursor is None else int(cursor)]
                )
            ),
        )


if __name__ == "__main__":
    unittest.main()
