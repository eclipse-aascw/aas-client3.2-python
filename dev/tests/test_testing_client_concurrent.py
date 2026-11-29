# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Test the history and the modules of the concurrent testing client."""

import unittest
import unittest.mock
from typing import ContextManager, Final, List, Optional, Tuple

import aas_core3_2.types as aas_types
import icontract

import dev_scripts.generate_concurrent_testing_client as generate
import tests.common as tests_common
from aas_client3_2 import errors
from aas_client3_2 import http
from aas_testing_client3_2.concurrent import history as concurrent_history
from aas_testing_client3_2.concurrent import submodel_repository

_KEY: Final[Tuple[str, str, str]] = (
    "submodel",
    "https://example.com",
    "urn:example:submodel:1",
)


def _version(number: int) -> aas_types.Submodel:
    return aas_types.Submodel(id=_KEY[2], id_short=f"version{number}")


def _represent(instance: object) -> str:
    assert isinstance(instance, aas_types.Submodel)
    return str(instance.id_short)


def _clock(*times: float) -> ContextManager[object]:
    """Let ``time.monotonic`` give :paramref:`times` one after another."""
    return unittest.mock.patch("time.monotonic", side_effect=list(times))


def _reject() -> None:
    raise errors.BadRequest(tests_common.json_response(400, b'{"messages": []}'), None)


def _write(
    history: concurrent_history.History,
    started: float,
    finished: float,
    instance: Optional[aas_types.Submodel],
    rejected: bool = False,
) -> None:
    with _clock(started, finished):
        try:
            with history.writing(_KEY, instance):
                if rejected:
                    _reject()
        except errors.BadRequest:
            pass


def _read(
    history: concurrent_history.History,
    started: float,
    finished: float,
    instance: Optional[aas_types.Submodel],
) -> List[concurrent_history.Consistency]:
    return [
        violation.consistency
        for violation in history.check_read(
            _KEY, started, finished, instance, _represent
        )
    ]


class TestHistory(unittest.TestCase):
    def test_unknown_state_before_the_first_write(self) -> None:
        history = concurrent_history.History()
        _write(history, 2, 3, _version(1))
        self.assertEqual([], _read(history, 0, 1, _version(7)))

    def test_invented_value(self) -> None:
        history = concurrent_history.History()
        _write(history, 1, 2, _version(1))
        self.assertEqual(
            [concurrent_history.Consistency.NOT_INVENTED],
            _read(history, 3, 4, _version(9)),
        )
        self.assertIsNone(history.strongest_kept())

    def test_stale_value(self) -> None:
        history = concurrent_history.History()
        _write(history, 1, 2, _version(1))
        _write(history, 3, 4, _version(2))
        self.assertEqual(
            [concurrent_history.Consistency.REGULAR],
            _read(history, 5, 6, _version(1)),
        )
        self.assertEqual(
            concurrent_history.Consistency.NOT_INVENTED, history.strongest_kept()
        )

    def test_overlapping_write_gives_either_value(self) -> None:
        history = concurrent_history.History()
        _write(history, 1, 2, _version(1))
        _write(history, 3, 6, _version(2))
        self.assertEqual([], _read(history, 4, 5, _version(1)))
        self.assertEqual([], _read(history, 4, 5, _version(2)))

    def test_new_old_inversion(self) -> None:
        history = concurrent_history.History()
        _write(history, 1, 2, _version(1))
        _write(history, 3, 10, _version(2))
        self.assertEqual([], _read(history, 4, 5, _version(2)))
        self.assertEqual(
            [concurrent_history.Consistency.ATOMIC],
            _read(history, 6, 7, _version(1)),
        )
        self.assertEqual(
            concurrent_history.Consistency.REGULAR, history.strongest_kept()
        )

    def test_no_atomic_violation_after_a_stale_read(self) -> None:
        history = concurrent_history.History()
        _write(history, 1, 2, _version(1))
        _write(history, 3, 4, _version(2))
        self.assertEqual(
            [concurrent_history.Consistency.REGULAR],
            _read(history, 5, 6, _version(1)),
        )
        self.assertEqual([], _read(history, 7, 8, _version(2)))
        self.assertEqual(
            [concurrent_history.Consistency.REGULAR],
            [violation.consistency for violation in history.violations],
        )

    def test_no_atomic_violation_after_an_invented_read(self) -> None:
        history = concurrent_history.History()
        _write(history, 1, 2, _version(1))
        self.assertEqual(
            [concurrent_history.Consistency.NOT_INVENTED],
            _read(history, 3, 4, _version(9)),
        )
        self.assertEqual([], _read(history, 5, 6, _version(1)))

    def test_rejected_write_is_invisible(self) -> None:
        history = concurrent_history.History()
        _write(history, 1, 2, _version(1))
        _write(history, 3, 4, _version(2), rejected=True)
        self.assertEqual(
            [concurrent_history.Consistency.NOT_INVENTED],
            _read(history, 3.5, 5, _version(2)),
        )
        self.assertEqual([], _read(history, 5, 6, _version(1)))

    def test_deletion(self) -> None:
        history = concurrent_history.History()
        _write(history, 1, 2, _version(1))
        _write(history, 3, 4, None)
        self.assertEqual([], _read(history, 5, 6, None))
        self.assertEqual(
            [concurrent_history.Consistency.REGULAR],
            _read(history, 7, 8, _version(1)),
        )

    def test_untracked(self) -> None:
        history = concurrent_history.History()
        _write(history, 1, 2, _version(1))
        history.untrack(_KEY)
        self.assertEqual([], _read(history, 3, 4, _version(9)))

    def test_all_kept(self) -> None:
        history = concurrent_history.History()
        _write(history, 1, 2, _version(1))
        _read(history, 3, 4, _version(1))
        self.assertEqual(
            concurrent_history.Consistency.ATOMIC, history.strongest_kept()
        )


class TestClient(unittest.TestCase):
    def server(
        self, history: concurrent_history.History, *responses: http.Response
    ) -> http.Server:
        return http.Server(
            transport=history.transport(tests_common.FakeTransport(responses)),
            base_url=tests_common.BASE_URL,
        )

    def test_read_of_what_was_written(self) -> None:
        history = concurrent_history.History()
        server = self.server(
            history, tests_common.no_content(), tests_common.respond(_version(1))
        )
        submodel_repository.put_submodel_by_id(server, _KEY[2], _version(1))
        submodel_repository.get_submodel_by_id(server, _KEY[2])
        self.assertEqual([], history.violations)

    def test_read_of_an_invented_submodel(self) -> None:
        history = concurrent_history.History()
        server = self.server(
            history, tests_common.no_content(), tests_common.respond(_version(2))
        )
        submodel_repository.put_submodel_by_id(server, _KEY[2], _version(1))
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_submodel_by_id(server, _KEY[2])
        self.assertIn("nobody wrote", str(context.exception))

    def test_read_of_a_deleted_submodel(self) -> None:
        history = concurrent_history.History()
        server = self.server(
            history,
            tests_common.no_content(),
            tests_common.no_content(),
            tests_common.respond(_version(1)),
        )
        submodel_repository.put_submodel_by_id(server, _KEY[2], _version(1))
        submodel_repository.delete_submodel_by_id(server, _KEY[2])
        with self.assertRaises(icontract.ViolationError) as context:
            submodel_repository.get_submodel_by_id(server, _KEY[2])
        self.assertIn("regular", str(context.exception))

    def test_atomic_violations_are_only_recorded_by_default(self) -> None:
        history = concurrent_history.History()
        _write(history, 1, 2, _version(1))
        _write(history, 3, 10, _version(2))
        _read(history, 4, 5, _version(2))
        _read(history, 6, 7, _version(1))
        self.assertEqual(
            [concurrent_history.Consistency.ATOMIC],
            [violation.consistency for violation in history.violations],
        )

    def test_element_writes_stop_tracking(self) -> None:
        history = concurrent_history.History()
        server = self.server(
            history,
            tests_common.no_content(),
            tests_common.no_content(),
            tests_common.respond(_version(9)),
        )
        submodel_repository.put_submodel_by_id(server, _KEY[2], _version(1))
        submodel_repository.delete_submodel_element_by_path(server, _KEY[2], "speed")
        submodel_repository.get_submodel_by_id(server, _KEY[2])
        self.assertEqual([], history.violations)

    def test_without_a_history(self) -> None:
        server = http.Server(
            transport=tests_common.FakeTransport([tests_common.respond(_version(2))]),
            base_url=tests_common.BASE_URL,
        )
        submodel_repository.get_submodel_by_id(server, _KEY[2])


class TestGenerated(unittest.TestCase):
    def test_the_modules_are_up_to_date(self) -> None:
        for name, text in generate.generate().items():
            with self.subTest(module=name):
                path = generate.PACKAGE / f"{name}.py"
                self.assertEqual(
                    text,
                    path.read_text(encoding="utf-8"),
                    "Run dev/dev_scripts/generate_concurrent_testing_client.py",
                )


if __name__ == "__main__":
    unittest.main()
