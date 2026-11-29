# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Record what the concurrent testing client wrote and read, and check the reads.

Part 2 states only that "the server is always consistent after each operation".
It does not say what a read gives while a write is in progress. The weakest
guarantee, a *safe* register, allows such a read to give anything at all, even
a submodel which nobody ever wrote. No user of an AAS server would accept that.
The users assume at least a *regular* register, and often an *atomic* one:

* **Safe**: a read which overlaps no write gives the last written value. The sequential
  testing client checks this (see :py:mod:`aas_testing_client3_2.sequential`).
* **Not invented**: a read gives a value which somebody wrote. A safe register
  does not guarantee this; every regular register does.
* **Regular**: a read gives the value of the last write completed before the read
  started, or of a write which overlaps the read.
* **Atomic**: a regular register where the reads never go back in time. If a read
  finished before another one started, the second one does not give an older
  value than the first one.

A :py:class:`History` records the intervals of the writes and the reads of
the concurrent testing client, and checks every read against the writes when it
finishes. The times are taken conservatively: the start before the request is
sent, and the end after the response arrived. Hence a read is only blamed if
the server could not have given its value under any order of the requests.

The checks assume that only the clients of the history write the tracked
resources. A write which changes a resource only in part, such as an added
submodel element, makes the resource untracked, since its result depends on the
order in which the server applied the concurrent writes.
"""

import contextlib
import dataclasses
import enum
import math
import threading
import time
from typing import (
    Callable,
    ContextManager,
    Dict,
    Hashable,
    Iterator,
    List,
    Optional,
)

from aas_client3_2 import errors
from aas_client3_2 import http


class Consistency(enum.Enum):
    """List the guarantees of a register which the history can check, weakest first."""

    #: Every read gives a value which somebody wrote
    NOT_INVENTED = 1

    #: Every read gives the last completed write, or an overlapping one
    REGULAR = 2

    #: Regular, and the reads never go back in time
    ATOMIC = 3


@dataclasses.dataclass
class _Write:
    """Represent a write of a whole resource."""

    #: The written instance, or None if the write deletes the resource
    instance: Optional[object]

    #: Monotonic time before the request was sent
    started: float

    #: Monotonic time after the response arrived, or infinity while it is pending
    finished: float = math.inf

    #: Set if the server rejected the write, which must then have no effect
    rejected: bool = False


@dataclasses.dataclass
class _Read:
    """Represent a finished read, with the writes which can explain its value."""

    started: float
    finished: float

    #: Writes which can explain the value; None stands for the state before
    #: the first write of the history, which we do not know
    explanations: List[Optional[_Write]]


@dataclasses.dataclass
class _Register:
    """Hold the history of a single resource."""

    writes: List[_Write] = dataclasses.field(default_factory=list)
    reads: List[_Read] = dataclasses.field(default_factory=list)
    tracked: bool = True


#: Key of a resource, such as ``("submodel", base URL, identifier)``
Key = Hashable


@dataclasses.dataclass(frozen=True)
class Violation:
    """Describe a read which a register of the given consistency does not allow."""

    #: The weakest guarantee which the read violates
    consistency: Consistency

    #: Resource which was read
    key: Key

    #: Explanation of the violation
    message: str


class History:
    """
    Record the writes and the reads of the concurrent testing client.

    Give the transport of :py:meth:`transport` to the server, and use the functions
    of :py:mod:`aas_testing_client3_2.concurrent` with it from as many threads as
    you need:

    .. code-block:: python

        history = concurrent_history.History()
        server = aas_client_http.Server(
            transport=history.transport(transport), base_url=base_url
        )

    A read which violates :paramref:`expected` raises
    :py:class:`icontract.ViolationError`. The reads which violate a stronger
    guarantee are only recorded, and listed in :py:attr:`violations`.

    :param expected: the guarantee which the server must give
    """

    def __init__(self, expected: Consistency = Consistency.REGULAR) -> None:
        """Initialize with the guarantee which the server must give."""
        self.expected = expected
        self._lock = threading.Lock()
        self._registers: Dict[Key, _Register] = {}
        self._violations: List[Violation] = []

    def transport(self, transport: http.Transport) -> http.Transport:
        """Wrap :paramref:`transport`, so that the client finds this history."""
        return _HistoryTransport(transport, self)

    @property
    def violations(self) -> List[Violation]:
        """List all the violations so far, including the ones which did not raise."""
        with self._lock:
            return list(self._violations)

    def strongest_kept(self) -> Optional[Consistency]:
        """
        Give the strongest guarantee which no read violated so far.

        :returns: the guarantee, or None if some read gave an invented value
        """
        violated = [violation.consistency for violation in self.violations]
        if len(violated) == 0:
            return Consistency.ATOMIC

        weakest = min(violated, key=lambda consistency: consistency.value)
        stronger = [
            consistency
            for consistency in Consistency
            if consistency.value < weakest.value
        ]
        return stronger[-1] if len(stronger) > 0 else None

    # region Writes

    @contextlib.contextmanager
    def writing(self, key: Key, instance: Optional[object]) -> Iterator[None]:
        """
        Record a write of the whole resource around the request.

        The write is registered before the request is sent, so that a read which
        sees it is explained. If the server rejects the write, the write must have
        no effect, and no read may see it. If the request fails otherwise, such as
        with a timeout, we do not know whether the server applied it, so it stays
        pending forever.

        :param key: the written resource
        :param instance: the written instance, or None for a deletion
        """
        write = _Write(instance=instance, started=time.monotonic())
        with self._lock:
            register = self._registers.setdefault(key, _Register())
            register.writes.append(write)

        try:
            yield
        except errors.HttpError as exception:
            # NOTE (mristin):
            # With a server error, we do not know whether the write was applied,
            # so it stays pending.
            if 400 <= exception.response.status_code < 500:
                with self._lock:
                    write.rejected = True
            raise

        finished = time.monotonic()
        with self._lock:
            write.finished = finished

    def untrack(self, key: Key) -> None:
        """Stop checking the reads of the resource, since a write changed it in part."""
        with self._lock:
            self._registers.setdefault(key, _Register()).tracked = False

    # endregion

    # region Reads

    def check_read(
        self,
        key: Key,
        started: float,
        finished: float,
        observed: Optional[object],
        represent: Callable[[object], str],
    ) -> List[Violation]:
        """
        Record a read of the resource, and check it against the writes.

        :param key: the read resource
        :param started: monotonic time before the request was sent
        :param finished: monotonic time after the response arrived
        :param observed: the instance which the server gave, or None if absent
        :param represent:
            gives an instance as it compares in the representation of the read,
            such as without the values of the blobs
        :returns: the violations of the read
        """
        with self._lock:
            register = self._registers.get(key, None)
            if register is None or not register.tracked:
                return []

            def value_of(instance: Optional[object]) -> Optional[str]:
                return None if instance is None else represent(instance)

            violations = self._check(
                key, register, started, finished, value_of(observed), value_of
            )
            self._violations.extend(violations)
            return violations

    def _check(
        self,
        key: Key,
        register: _Register,
        started: float,
        finished: float,
        value: Optional[str],
        value_of: Callable[[Optional[object]], Optional[str]],
    ) -> List[Violation]:
        writes = [write for write in register.writes if not write.rejected]

        def overwritten(finished_before: float) -> bool:
            """Check that a write started and finished in the given window."""
            return any(
                finished_before < write.started and write.finished < started
                for write in writes
            )

        # NOTE (mristin):
        # The state before the first write of the history is unknown, so it
        # explains any value, as long as no write finished before the read started.
        initial_possible = not any(write.finished < started for write in writes)

        candidates = [
            write
            for write in writes
            if write.started < finished and value_of(write.instance) == value
        ]

        explanations: List[Optional[_Write]] = [
            write for write in candidates if not overwritten(write.finished)
        ]
        if initial_possible:
            explanations.append(None)

        violations: List[Violation] = []
        if len(explanations) == 0:
            if len(candidates) == 0:
                violations.append(
                    Violation(
                        consistency=Consistency.NOT_INVENTED,
                        key=key,
                        message=(
                            "The server gave a value which nobody wrote, "
                            "or which only a rejected write sent"
                        ),
                    )
                )
            else:
                violations.append(
                    Violation(
                        consistency=Consistency.REGULAR,
                        key=key,
                        message=(
                            "The server gave a value which another write had "
                            "already replaced before the read started"
                        ),
                    )
                )
        else:
            for earlier in register.reads:
                if earlier.finished < started and _goes_back(
                    explanations, earlier.explanations
                ):
                    violations.append(
                        Violation(
                            consistency=Consistency.ATOMIC,
                            key=key,
                            message=(
                                "The read gave an older value than another read "
                                "which had finished before this one started"
                            ),
                        )
                    )
                    break

        register.reads.append(
            _Read(started=started, finished=finished, explanations=explanations)
        )
        return violations

    # endregion


def _precedes(earlier: Optional[_Write], later: Optional[_Write]) -> bool:
    """
    Check that the write :paramref:`earlier` finished before :paramref:`later` started.
    """
    if earlier is None:
        return later is not None

    if later is None:
        return False

    return earlier.finished < later.started


def _goes_back(
    explanations: List[Optional[_Write]], earlier_explanations: List[Optional[_Write]]
) -> bool:
    """
    Check that every explanation of a read precedes every one of an earlier read.

    Only then the read certainly gave an older value, whatever the server did.

    If the earlier read has no explanations, it has already been reported as stale
    or invented, and it gives no value to go back from. Without the check, ``all``
    over the empty pairs would be true, and every later read would be reported
    as an atomic violation as well.
    """
    return (
        len(explanations) > 0
        and len(earlier_explanations) > 0
        and all(
            _precedes(explanation, earlier)
            for explanation in explanations
            for earlier in earlier_explanations
        )
    )


class _HistoryTransport:
    """Send the requests through another transport, and carry the history."""

    def __init__(self, transport: http.Transport, history: History) -> None:
        self._transport = transport
        self.history = history

    def send(self, request: http.Request) -> ContextManager[http.StreamedResponse]:
        return self._transport.send(request)


def of(server: http.Server) -> Optional[History]:
    """Find the history of :paramref:`server`, if its transport carries one."""
    if isinstance(server.transport, _HistoryTransport):
        return server.transport.history
    return None
