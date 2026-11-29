# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Follow the progress of the asynchronous requests across the calls.

An asynchronous request, such as a bulk operation, an asynchronous invocation of an
operation or an asynchronous upload of a package, is followed by asking for its
status and its result in later calls. A single call can not tell whether the server
reports a consistent progress, so we remember what the server told about every
handle, and check each new answer against it:

* the progress moves only forward: initiated, running, finished, and possibly gone,
* a finished request keeps its outcome, such as ``Completed`` or ``Failed``, and
* a result which is gone does not come back.

Part 2 lets a server remove the result of a bulk request "after a certain amount
of time", and "after a client has retrieved it at least once", so a result may
disappear, but it may not change.

The asynchronous writes, such as the bulk operations and the asynchronous upload of
a package, change the server only after the call which submitted them. Hence their
effect can not be checked after that call. Instead, the call captures the affected
resources before it is sent, and leaves an :py:class:`Effect` under the handle (see
:py:func:`submitted`). Once the status or the result first tells the outcome,
the effect is checked: the server must keep what a successful request changed, and
a failed request must leave the server as it was, since Part 2 states for the bulk
operations that "a client must not expect that any part of the request has been
persisted", and that the server is always consistent after each operation.

The progress is remembered per transport, since the functions of the testing client
take only the server, and the transport stands for the session of a test. The
checks assume that the answers arrive in the order of the calls, so they belong to
the sequential testing client only.
"""

import dataclasses
import enum
import functools
import inspect
import threading
import weakref
from typing import (
    Any,
    Callable,
    Dict,
    Final,
    FrozenSet,
    MutableMapping,
    Optional,
    Tuple,
    TypeVar,
    Union,
)

import aas_core3_2.types as aas_types
import icontract

from aas_client3_2 import async_bulk
from aas_client3_2 import errors
from aas_client3_2 import http


class Stage(enum.IntEnum):
    """Represent how far an asynchronous request got, in the order of the progress."""

    INITIATED = 0
    RUNNING = 1
    FINISHED = 2
    GONE = 3


@dataclasses.dataclass(frozen=True)
class Observation:
    """Represent what the server told about an asynchronous request at one moment."""

    #: How far the request got
    stage: Stage

    #: Outcome of the finished request, if the answer tells it, such as ``Completed``
    outcome: Optional[str] = None


def _of_execution_state(execution_state: aas_types.ExecutionState) -> Observation:
    if execution_state == aas_types.ExecutionState.INITIATED:
        return Observation(stage=Stage.INITIATED)

    if execution_state == aas_types.ExecutionState.RUNNING:
        return Observation(stage=Stage.RUNNING)

    return Observation(stage=Stage.FINISHED, outcome=execution_state.value)


def of_operation_result(
    result: Union[aas_types.BaseOperationResult, aas_types.OperationResultValueOnly],
) -> Observation:
    """Observe the status or the result of an invocation or an upload."""
    return _of_execution_state(result.execution_state)


def of_bulk_status(status: async_bulk.BulkStatus) -> Observation:
    """
    Observe the status of a bulk operation.

    The status of a finished bulk operation is only a redirect to the result, so it
    does not tell the outcome.
    """
    if status.running is not None:
        return _of_execution_state(status.running.execution_state)

    return Observation(stage=Stage.FINISHED)


def of_bulk_result(_: None) -> Observation:
    """Observe the result of a bulk operation which succeeded."""
    return Observation(stage=Stage.FINISHED, outcome="succeeded")


def _of_error(
    exception: errors.HttpError, failure_is_a_result: bool
) -> Optional[Observation]:
    """
    Observe the error of a status or a result request, if it tells the progress.

    A result of a failed bulk operation is given with 400
    (:paramref:`failure_is_a_result`). A 404 tells that the request is gone. The other
    errors tell nothing.
    """
    if isinstance(exception, errors.NotFound):
        return Observation(stage=Stage.GONE)

    if failure_is_a_result and isinstance(exception, errors.BadRequest):
        return Observation(stage=Stage.FINISHED, outcome="failed")

    return None


#: Outcomes of the asynchronous requests which succeeded
_SUCCEEDED: Final[FrozenSet[str]] = frozenset(
    ["succeeded", aas_types.ExecutionState.COMPLETED.value]
)

#: Outcomes of the asynchronous requests which failed
_FAILED: Final[FrozenSet[str]] = frozenset(
    ["failed", aas_types.ExecutionState.FAILED.value]
)


@dataclasses.dataclass(frozen=True)
class Effect:
    """
    Check what an asynchronous write did to the server once it finished.

    Both checks read the server, and give the explanation of a violation, or None if
    the server is as expected.
    """

    #: Check the server after the request succeeded
    succeeded: Callable[[], Optional[str]]

    #: Check the server after the request failed, or after the server rejected it
    failed: Callable[[], Optional[str]]


Key = Tuple[str, str, Tuple[Any, ...]]


@dataclasses.dataclass
class _Session:
    """Remember the asynchronous requests sent over a transport."""

    #: Last observation of every request
    observed: Dict[Key, Observation] = dataclasses.field(default_factory=dict)

    #: Effects of the asynchronous writes whose outcome we have not seen yet
    expected: Dict[Key, Effect] = dataclasses.field(default_factory=dict)


_LOCK: Final[threading.Lock] = threading.Lock()

#: Session of every transport
_SESSIONS: Final[MutableMapping[Any, _Session]] = weakref.WeakKeyDictionary()

#: Session of every transport which can not be referred to weakly
_SESSIONS_STRONGLY: Final[Dict[int, _Session]] = {}


def _session_of(transport: http.Transport) -> _Session:
    try:
        return _SESSIONS.setdefault(transport, _Session())
    except TypeError:
        return _SESSIONS_STRONGLY.setdefault(id(transport), _Session())


def _key_of_handle(kind: str, server: http.Server, handle_id: str) -> Key:
    """
    Give the key of the request with :paramref:`handle_id`, as the status and
    the result functions of :paramref:`kind` see it.
    """
    return (kind, server.base_url, (handle_id,))


def explain_regression(old: Observation, new: Observation) -> Optional[str]:
    """
    Explain why :paramref:`new` can not follow :paramref:`old`, or give None if it can.

    >>> print(explain_regression(
    ...     Observation(Stage.RUNNING), Observation(Stage.FINISHED, "Completed")
    ... ))
    None
    >>> explain_regression(
    ...     Observation(Stage.FINISHED, "Completed"), Observation(Stage.RUNNING)
    ... )
    'the progress went back from FINISHED to RUNNING'
    >>> explain_regression(
    ...     Observation(Stage.FINISHED, "Completed"),
    ...     Observation(Stage.FINISHED, "Failed"),
    ... )
    "the outcome of the finished request changed from 'Completed' to 'Failed'"
    """
    if new.stage < old.stage:
        return f"the progress went back from {old.stage.name} to {new.stage.name}"

    if (
        old.stage == Stage.FINISHED
        and new.stage == Stage.FINISHED
        and old.outcome is not None
        and new.outcome is not None
        and old.outcome != new.outcome
    ):
        return (
            f"the outcome of the finished request changed "
            f"from {old.outcome!r} to {new.outcome!r}"
        )

    return None


def _record(server: http.Server, key: Key, new: Observation, function: str) -> None:
    """Check :paramref:`new` against the last observation, and remember it."""
    with _LOCK:
        observed = _session_of(server.transport).observed
        old = observed.get(key, None)

        if new.stage == Stage.GONE and (old is None or old.stage < Stage.FINISHED):
            # NOTE (mristin):
            # A 404 before the request finished might as well mean that the result
            # is not there yet, so it does not tell the progress.
            return

        if old is not None:
            explanation = explain_regression(old, new)
            if explanation is not None:
                raise icontract.ViolationError(
                    f"The server answered {function} for the request {key[2]!r} "
                    f"inconsistently with an earlier answer: {explanation}"
                )

            if (
                new.outcome is None
                and old.outcome is not None
                and new.stage == old.stage
            ):
                new = old

        observed[key] = new


def _check_effect(
    server: http.Server, key: Key, observation: Observation, function: str
) -> None:
    """
    Check the effect of the asynchronous write under :paramref:`key`, if one is
    expected, and :paramref:`observation` tells its outcome for the first time.

    The effect is checked only once, so that the later answers about the same request
    do not read the server again.
    """
    if observation.outcome is None:
        return

    with _LOCK:
        effect = _session_of(server.transport).expected.pop(key, None)

    if effect is None:
        return

    if observation.outcome in _SUCCEEDED:
        explanation = effect.succeeded()
    elif observation.outcome in _FAILED:
        explanation = effect.failed()
    else:
        # NOTE (mristin):
        # Part 2 does not say what a canceled or a timed out request leaves behind.
        explanation = None

    if explanation is not None:
        raise icontract.ViolationError(
            f"The server answered {function} that the request {key[2]!r} finished "
            f"with the outcome {observation.outcome!r}, but {explanation}"
        )


F = TypeVar("F", bound=Callable[..., Any])


def submitted(kind: str, effect_of: Callable[..., Effect]) -> Callable[[F], F]:
    """
    Check the effect of the decorated asynchronous write once it finished.

    The decorated function gives the handle of the request. Its effect is checked by
    the status and the result functions decorated with :py:func:`tracked` with
    the same :paramref:`kind`, once they first tell the outcome. If the server
    rejects the request outright, it must not have changed anything either.

    :param kind: kind of the asynchronous requests, such as ``bulk``
    :param effect_of:
        takes the arguments of the decorated function by their names, like
        the conditions of :py:mod:`icontract`, and is called before the request is
        sent, so that it can capture the affected resources
    """

    def decorator(func: F) -> F:
        signature = inspect.signature(func)
        names = list(inspect.signature(effect_of).parameters)

        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            bound = signature.bind(*args, **kwargs)
            bound.apply_defaults()
            server = bound.arguments["server"]
            assert isinstance(server, http.Server)

            effect = effect_of(**{name: bound.arguments[name] for name in names})

            try:
                handle = func(*args, **kwargs)
            except errors.HttpError as exception:
                explanation = effect.failed()
                if explanation is not None:
                    raise icontract.ViolationError(
                        f"The server rejected the request of {func.__name__} with "
                        f"the status code {exception.response.status_code}, "
                        f"but {explanation}"
                    ) from exception
                raise

            assert isinstance(handle, aas_types.OperationHandle)
            with _LOCK:
                _session_of(server.transport).expected[
                    _key_of_handle(kind, server, handle.handle_id)
                ] = effect

            return handle

        return wrapper  # type: ignore[return-value]

    return decorator


def tracked(
    kind: str,
    observe: Callable[[Any], Observation],
    failure_is_a_result: bool = False,
) -> Callable[[F], F]:
    """
    Check every answer of the decorated function against the earlier ones.

    :param kind:
        kind of the asynchronous requests, so that the status and the result of
        the same request share their observations, such as ``bulk``
    :param observe: tell the progress from the value given by the function
    :param failure_is_a_result:
        if set, a 400 is the result of a failed request, as for the bulk operations
    """

    def decorator(func: F) -> F:
        signature = inspect.signature(func)

        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            bound = signature.bind(*args, **kwargs)
            bound.apply_defaults()
            server = bound.arguments["server"]
            assert isinstance(server, http.Server)
            key: Key = (
                kind,
                server.base_url,
                tuple(
                    value for name, value in bound.arguments.items() if name != "server"
                ),
            )

            try:
                value = func(*args, **kwargs)
            except errors.HttpError as exception:
                observation = _of_error(exception, failure_is_a_result)
                if observation is not None:
                    _record(server, key, observation, func.__name__)
                    try:
                        _check_effect(server, key, observation, func.__name__)
                    except icontract.ViolationError as violation:
                        raise violation from exception
                raise

            observation = observe(value)
            _record(server, key, observation, func.__name__)
            _check_effect(server, key, observation, func.__name__)
            return value

        return wrapper  # type: ignore[return-value]

    return decorator
