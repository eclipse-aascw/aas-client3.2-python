# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Record the exchanges which the testing clients send through a transport.

The sequential testing client needs the status code of an operation, which the
functions do not give. The concurrent testing client needs the history of all
the exchanges with their times, to check what the readers saw against what the
writers wrote.
"""

import contextlib
import dataclasses
import threading
import time
from typing import ContextManager, Iterator, List

from aas_client3_2 import http


@dataclasses.dataclass(frozen=True)
class Record:
    """Represent a single exchange with the server."""

    #: Request as sent
    request: http.Request

    #: Status code of the response
    status_code: int

    #: Monotonic time just before the request was sent
    sent_at: float

    #: Monotonic time just after the headers of the response were received
    received_at: float


class Recorder:
    """
    Send the requests through another transport, and record the exchanges.

    The recorder is thread-safe. The times are taken from :py:func:`time.monotonic`,
    so the records of all the threads of one process can be compared. The time of
    sending is taken before the request leaves, and the time of receiving after the
    response arrived, so the interval of a record contains the moment at which the
    server handled the request.
    """

    def __init__(self, transport: http.Transport) -> None:
        """Initialize with the transport which actually sends the requests."""
        self._transport = transport
        self._lock = threading.Lock()
        self._records: List[Record] = []

    @property
    def records(self) -> List[Record]:
        """Give a copy of the records so far, in the order of receiving."""
        with self._lock:
            return list(self._records)

    def send(self, request: http.Request) -> ContextManager[http.StreamedResponse]:
        """Send :paramref:`request`, and record the exchange."""
        return self._send(request)

    @contextlib.contextmanager
    def _send(self, request: http.Request) -> Iterator[http.StreamedResponse]:
        sent_at = time.monotonic()
        with self._transport.send(request) as streamed:
            received_at = time.monotonic()
            with self._lock:
                self._records.append(
                    Record(
                        request=request,
                        status_code=streamed.status_code,
                        sent_at=sent_at,
                        received_at=received_at,
                    )
                )
            yield streamed
