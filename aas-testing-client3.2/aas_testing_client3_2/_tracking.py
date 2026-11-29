# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Record the operations of the concurrent testing client in the history of the server.

If the transport of the server carries no history (see
:py:mod:`aas_testing_client3_2.concurrent.history`), the operations are sent as
they are, and only the contracts of each single call are checked.
"""

import contextlib
import copy
import json
import time
from typing import Callable, ContextManager, Optional, TypeVar

import aas_core3_2.types as aas_types
import icontract

from aas_client3_2 import errors
from aas_client3_2 import http

from aas_testing_client3_2 import _checks
from aas_testing_client3_2.concurrent import history as concurrent_history

T = TypeVar("T")


def _without_blob_values(instance: aas_types.Class) -> aas_types.Class:
    result = copy.deepcopy(instance)
    for something in result.descend():
        if isinstance(something, aas_types.Blob):
            something.value = None
    return result


def representation(
    extent: Optional[aas_types.Extent],
) -> Callable[[object], str]:
    """
    Give how an instance compares when read with :paramref:`extent`.

    Without the extent ``WithBlobValue``, the server omits the values of the blobs,
    so we omit them from the written instances as well.
    """

    def represent(instance: object) -> str:
        assert isinstance(instance, aas_types.Class)
        if extent != aas_types.Extent.WITH_BLOB_VALUE:
            instance = _without_blob_values(instance)
        return json.dumps(_checks.canonical(instance), sort_keys=True)

    return represent


def writing(
    server: http.Server, key: concurrent_history.Key, instance: Optional[object]
) -> ContextManager[None]:
    """Record the write of the whole resource, if the server has a history."""
    history = concurrent_history.of(server)
    if history is None:
        return contextlib.nullcontext()

    return history.writing(key, instance)


def untrack(server: http.Server, key: concurrent_history.Key) -> None:
    """Stop checking the reads of the resource, which a write changes in part."""
    history = concurrent_history.of(server)
    if history is not None:
        history.untrack(key)


def reading(
    server: http.Server,
    key: concurrent_history.Key,
    fetch: Callable[[], T],
    represent: Optional[Callable[[object], str]],
) -> T:
    """
    Read the resource with :paramref:`fetch`, and check the read against the history.

    :param represent:
        how the instances compare in this read, or None if the read can not be
        compared with the writes, such as a read with the level ``Core``
    :raises:
        :py:class:`icontract.ViolationError` if the read violates the guarantee
        which the history expects
    """
    history = concurrent_history.of(server)
    if history is None or represent is None:
        return fetch()

    started = time.monotonic()
    try:
        value = fetch()
    except errors.NotFound:
        violations = history.check_read(key, started, time.monotonic(), None, represent)
        _raise_if_expected(history, violations)
        raise

    violations = history.check_read(key, started, time.monotonic(), value, represent)
    _raise_if_expected(history, violations)
    return value


def _raise_if_expected(
    history: concurrent_history.History,
    violations: "list[concurrent_history.Violation]",
) -> None:
    for violation in violations:
        if violation.consistency.value <= history.expected.value:
            raise icontract.ViolationError(
                f"The read of {violation.key!r} violates "
                f"the {violation.consistency.name.lower()} guarantee: "
                f"{violation.message}"
            )
