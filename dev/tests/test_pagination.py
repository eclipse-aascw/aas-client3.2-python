# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test following the cursors over the paged results."""

import unittest
from typing import Dict, List, Optional

import aas_core3_2.types as aas_types

from aas_client3_2 import pagination


def _page(ids: List[str], cursor: Optional[str]) -> aas_types.GetSubmodelsResult:
    return aas_types.GetSubmodelsResult(
        paging_metadata=aas_types.PagingMetadata(cursor=cursor),
        result=[aas_types.Submodel(id=an_id) for an_id in ids],
    )


class _FakeServer:
    def __init__(self, pages: Dict[Optional[str], aas_types.GetSubmodelsResult]):
        self.pages = pages
        self.cursors: List[Optional[str]] = []

    def get_all_submodels(
        self, cursor: Optional[str] = None
    ) -> aas_types.GetSubmodelsResult:
        self.cursors.append(cursor)
        return self.pages[cursor]


class TestIterate(unittest.TestCase):
    def test_follows_the_cursors(self) -> None:
        server = _FakeServer(
            {
                None: _page(["1", "2"], "c1"),
                "c1": _page([], "c2"),
                "c2": _page(["3"], None),
            }
        )

        submodels: List[aas_types.Submodel] = list(
            pagination.iterate(lambda cursor: server.get_all_submodels(cursor=cursor))
        )

        self.assertEqual(["1", "2", "3"], [a_submodel.id for a_submodel in submodels])
        self.assertEqual([None, "c1", "c2"], server.cursors)

    def test_result_is_missing(self) -> None:
        server = _FakeServer(
            {
                None: aas_types.GetSubmodelsResult(
                    paging_metadata=aas_types.PagingMetadata(cursor=None)
                )
            }
        )
        self.assertEqual(
            [],
            list(
                pagination.iterate(
                    lambda cursor: server.get_all_submodels(cursor=cursor)
                )
            ),
        )

    def test_empty_cursor_ends(self) -> None:
        server = _FakeServer({None: _page(["1"], "")})
        submodels = list(
            pagination.iterate(lambda cursor: server.get_all_submodels(cursor=cursor))
        )
        self.assertEqual(["1"], [a_submodel.id for a_submodel in submodels])
        self.assertEqual([None], server.cursors)

    def test_is_lazy(self) -> None:
        server = _FakeServer({None: _page(["1"], "c1"), "c1": _page(["2"], None)})
        iterator = pagination.iterate(
            lambda cursor: server.get_all_submodels(cursor=cursor)
        )
        self.assertEqual([], server.cursors)

        next(iterator)
        self.assertEqual([None], server.cursors)

    def test_repeated_cursor(self) -> None:
        server = _FakeServer(
            {
                None: _page(["1"], "c1"),
                "c1": _page(["2"], "c2"),
                "c2": _page(["3"], "c1"),
            }
        )

        ids: List[str] = []
        with self.assertRaises(pagination.RepeatedCursor) as context:
            ids.extend(
                a_submodel.id
                for a_submodel in pagination.iterate(
                    lambda cursor: server.get_all_submodels(cursor=cursor)
                )
            )

        self.assertEqual("c1", context.exception.cursor)
        self.assertEqual(["1", "2", "3"], ids)


class TestIteratePages(unittest.TestCase):
    def test_pages(self) -> None:
        server = _FakeServer({None: _page(["1"], "c1"), "c1": _page(["2"], None)})

        pages: List[aas_types.GetSubmodelsResult] = list(
            pagination.iterate_pages(
                lambda cursor: server.get_all_submodels(cursor=cursor)
            )
        )

        self.assertEqual(["c1", None], [page.paging_metadata.cursor for page in pages])


if __name__ == "__main__":
    unittest.main()
