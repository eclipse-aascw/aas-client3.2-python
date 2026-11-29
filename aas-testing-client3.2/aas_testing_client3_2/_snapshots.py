# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Capture the state before an operation, so that the postconditions can check its effect.

The postconditions of the sequential testing client compare the state of the server
before an operation with the one after it. For example, a deleted submodel element
must be gone, while all the other elements of the submodel stay as they were.
The state before the operation is captured with :py:func:`icontract.snapshot`, and
the state after it is read in the postcondition.

The snapshots assume that nobody else changes the resource during the operation,
so they belong to the sequential testing client only.
"""

import collections.abc
import copy
import dataclasses
import functools
import inspect
import json
from typing import (
    Any,
    Callable,
    ContextManager,
    Dict,
    Final,
    FrozenSet,
    Generic,
    IO,
    Iterable,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
    TypeVar,
    Union,
)

import aas_core3_2.common as aas_common
import aas_core3_2.types as aas_types
import icontract

from aas_client3_2 import _value_only
from aas_client3_2 import errors
from aas_client3_2 import http

from aas_testing_client3_2 import _checks
from aas_testing_client3_2 import _progress
from aas_testing_client3_2 import _recording

T = TypeVar("T")


@dataclasses.dataclass(frozen=True)
class State(Generic[T]):
    """Represent a resource on the server at one moment."""

    #: The resource, or None if the server did not find it
    value: Optional[T]

    @property
    def exists(self) -> bool:
        """Tell whether the server found the resource."""
        return self.value is not None


def read(fetch: Callable[[], T]) -> State[T]:
    """
    Read the resource with :paramref:`fetch`.

    The resource is absent if :paramref:`fetch` raises :py:class:`errors.NotFound`.
    A server error is a violation, as in the testing client. All the other errors
    propagate, since we can not tell the state of the server.
    """
    try:
        return State(value=fetch())
    except errors.NotFound:
        return State(value=None)
    except errors.HttpError as exception:
        if _checks.is_server_error(exception):
            raise _checks.violation_of_server_error(exception) from exception
        raise


@dataclasses.dataclass(frozen=True)
class Outcome(Generic[T]):
    """Bundle the value given by an operation with the status code of its response."""

    #: Value given by the operation
    value: T

    #: Status code of the last response to the operation
    status_code: int


def call(server: http.Server, operation: Callable[[http.Server], T]) -> Outcome[T]:
    """
    Run :paramref:`operation` on :paramref:`server`, and record its status code.

    The functions of the testing client give only the value, so we send their
    requests through a recording transport to see the status code as well.
    """
    recorder = _recording.Recorder(server.transport)
    value = operation(http.Server(transport=recorder, base_url=server.base_url))
    assert len(recorder.records) > 0, "The operation sent no request"
    return Outcome(value=value, status_code=recorder.records[-1].status_code)


class Later(Generic[T]):
    """
    Read the resource once, on the first access, and keep the state.

    The state after an operation is read in the postconditions. If a postcondition
    fails, :py:mod:`icontract` evaluates it once more to explain the failure, and
    several postconditions of an operation read the same resource. A snapshot of
    :py:class:`Later` taken before the call lets them all share a single read after
    the call.
    """

    def __init__(self, fetch: Callable[[], T]) -> None:
        """Initialize with the function which reads the resource."""
        self._fetch = fetch
        self._state: Optional[State[T]] = None

    @property
    def state(self) -> State[T]:
        """Give the state of the resource, read on the first access."""
        if self._state is None:
            self._state = read(self._fetch)
        return self._state

    @property
    def value(self) -> Optional[T]:
        """Give the resource, or None if the server did not find it."""
        return self.state.value


def is_absent(fetch: Callable[[], object]) -> bool:
    """Check that :paramref:`fetch` does not find the resource."""
    return not read(fetch).exists


def same(expected: Optional[aas_types.Class], got: Optional[aas_types.Class]) -> bool:
    """
    Check that :paramref:`got` is :paramref:`expected`, ignoring the order of named
    elements.

    If :paramref:`expected` is None, there is nothing that :paramref:`got` could be,
    such as when the element to be deleted did not exist.
    """
    return expected is not None and got is not None and _checks.same(expected, got)


def same_state(before: State[Any], after: State[Any]) -> bool:
    """
    Check that the resource did not change between :paramref:`before` and
    :paramref:`after`.
    """
    if before.value is None or after.value is None:
        return before.value is None and after.value is None

    if isinstance(before.value, aas_types.Class) and isinstance(
        after.value, aas_types.Class
    ):
        return _checks.same(before.value, after.value)

    # NOTE (mristin):
    # The instances of aas-core3.2 do not compare by value, so we compare the lists
    # of them, such as the asset links of a shell, by their serializations.
    if isinstance(before.value, collections.abc.Sequence) and isinstance(
        after.value, collections.abc.Sequence
    ):
        return _multiset(before.value) == _multiset(after.value)

    return bool(before.value == after.value)


def _key(instance: Any) -> str:
    """Serialize :paramref:`instance` to a text which compares by meaning."""
    if isinstance(instance, aas_types.Class):
        return json.dumps(_checks.canonical(instance), sort_keys=True)

    return json.dumps(instance, sort_keys=True, default=repr)


def _multiset(items: Iterable[Any]) -> "collections.Counter[str]":
    return collections.Counter(_key(item) for item in items)


def same_except(
    before: Optional[aas_types.Class],
    after: Optional[aas_types.Class],
    attributes: Sequence[str],
) -> bool:
    """
    Check that :paramref:`after` equals :paramref:`before` except for the attributes.

    The :paramref:`attributes` are given as the names of the Python properties.
    """
    if before is None or after is None:
        return False

    expected = copy.deepcopy(before)
    for attribute in attributes:
        setattr(expected, attribute, copy.deepcopy(getattr(after, attribute)))

    return _checks.same(expected, after)


def reference_added(
    before: Optional[aas_types.AssetAdministrationShell],
    after: Optional[aas_types.AssetAdministrationShell],
    reference: aas_types.Reference,
) -> bool:
    """
    Check that the shell :paramref:`after` gained exactly :paramref:`reference`.

    Part 1 does not order the references to the submodels of a shell, so we
    compare them as a multiset. The rest of the shell stays as it was.
    """
    if before is None or after is None:
        return False

    return _multiset(after.over_submodels_or_empty()) == _multiset(
        before.over_submodels_or_empty()
    ) + _multiset([reference]) and same_except(before, after, ["submodels"])


def _refers_to(reference: aas_types.Reference, submodel_identifier: str) -> bool:
    return (
        len(reference.keys) > 0
        and reference.keys[0].type == aas_types.KeyTypes.SUBMODEL
        and reference.keys[0].value == submodel_identifier
    )


def reference_removed(
    before: Optional[aas_types.AssetAdministrationShell],
    after: Optional[aas_types.AssetAdministrationShell],
    submodel_identifier: str,
) -> bool:
    """
    Check that the shell :paramref:`after` lost its references to the submodel.

    The shell :paramref:`before` referred to the submodel, since the server
    would have rejected the deletion otherwise. The rest of the shell stays as
    it was.
    """
    if before is None or after is None:
        return False

    kept = [
        reference
        for reference in before.over_submodels_or_empty()
        if not _refers_to(reference, submodel_identifier)
    ]
    return (
        len(kept) < len(list(before.over_submodels_or_empty()))
        and _multiset(after.over_submodels_or_empty()) == _multiset(kept)
        and same_except(before, after, ["submodels"])
    )


def bulk_effect(
    fetches: Mapping[str, Callable[[], aas_types.Class]],
    stored: Mapping[str, Optional[aas_types.Class]],
) -> _progress.Effect:
    """
    Read the resources which an asynchronous bulk request changes, and give its effect.

    If the request succeeded, the server stores every resource of :paramref:`stored`
    as sent, or does not find it if it is None, as after a deletion. If the request
    failed, all the resources stay as they were now.

    :param fetches: the functions which read the affected resources, by identifier
    :param stored:
        the resources as stored by a successful request, by identifier, or None if
        the request deletes them; the identifiers which the request mentions more
        than once are left out, since Part 2 does not say which item wins
    """
    before = {identifier: read(fetch) for identifier, fetch in fetches.items()}

    def succeeded() -> Optional[str]:
        for identifier, expected in stored.items():
            after = read(fetches[identifier])
            if expected is None:
                if after.exists:
                    return f"the deleted resource {identifier!r} is still there"
            elif not same(expected, after.value):
                return (
                    f"the server does not store the resource {identifier!r} as sent: "
                    f"expected {expected!r}, got {after.value!r}"
                )
        return None

    def failed() -> Optional[str]:
        for identifier, fetch in fetches.items():
            after = read(fetch)
            if not same_state(before[identifier], after):
                return (
                    f"the resource {identifier!r} changed "
                    f"from {before[identifier].value!r} to {after.value!r}"
                )
        return None

    return _progress.Effect(succeeded=succeeded, failed=failed)


F = TypeVar("F", bound=Callable[..., Any])


def unchanged_if_rejected(
    capture: Callable[..., Callable[[], object]],
) -> Callable[[F], F]:
    """
    Check that a rejected request does not change the resource given by
    :paramref:`capture`.

    Part 2 states that the server is always consistent after each operation, so
    a request which the server rejects with an error must have no effect.
    The postconditions of :py:mod:`icontract` do not run if the function raises,
    hence this separate decorator.

    :param capture:
        takes the arguments of the decorated function by their names, like the
        conditions of :py:mod:`icontract`, and gives the function which reads
        the resource
    """

    def decorator(func: F) -> F:
        signature = inspect.signature(func)
        names = list(inspect.signature(capture).parameters)

        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            bound = signature.bind(*args, **kwargs)
            bound.apply_defaults()
            fetch = capture(**{name: bound.arguments[name] for name in names})

            before = read(fetch)
            try:
                return func(*args, **kwargs)
            except errors.HttpError as exception:
                after = read(fetch)
                if not same_state(before, after):
                    raise icontract.ViolationError(
                        f"The server rejected the request of {func.__name__} with "
                        f"the status code {exception.response.status_code}, "
                        f"but changed the resource from {before.value!r} "
                        f"to {after.value!r}"
                    ) from exception
                raise

        return wrapper  # type: ignore[return-value]

    return decorator


# region Submodel trees


def _children_of(instance: aas_types.Class) -> Optional[List[aas_types.Class]]:
    children = _checks._children(instance)
    return None if children is None else list(children)


def _set_children(
    instance: aas_types.Class, children: Optional[List[aas_types.Class]]
) -> None:
    """
    Set the children of :paramref:`instance`.

    An empty list is set as None, since aas-core3.2 does not allow empty lists.
    """
    value = children if children is not None and len(children) > 0 else None

    if isinstance(instance, aas_types.Submodel):
        instance.submodel_elements = value  # type: ignore[assignment]
    elif isinstance(
        instance,
        (aas_types.SubmodelElementCollection, aas_types.SubmodelElementList),
    ):
        instance.value = value  # type: ignore[assignment]
    elif isinstance(instance, aas_types.Entity):
        instance.statements = value  # type: ignore[assignment]
    elif isinstance(instance, aas_types.AnnotatedRelationshipElement):
        instance.annotations = value  # type: ignore[assignment]
    else:
        raise TypeError(f"{type(instance).__name__} has no children")


def _index_of(children: Sequence[aas_types.Class], segment: str) -> Optional[int]:
    """
    Find the child named by :paramref:`segment`, an ID-short or an index.

    An ID-short starts with a letter (Constraint AASd-002), so a segment of digits
    is an index into a submodel element list.
    """
    if segment.isdigit():
        index = int(segment)
        return index if index < len(children) else None

    for index, child in enumerate(children):
        if isinstance(child, aas_types.Referable) and child.id_short == segment:
            return index

    return None


def _parent_and_index(
    root: aas_types.Class, id_short_path: str
) -> Optional[Tuple[aas_types.Class, Optional[int]]]:
    """
    Find the parent of the element at :paramref:`id_short_path`, and its index.

    :returns:
        the parent and the index of the element among its children; the index is
        None if the parent exists, but not the element; None if the parent does
        not exist
    """
    path_segments = _checks.segments(id_short_path)
    if len(path_segments) == 0:
        return None

    parent = root
    for segment in path_segments[:-1]:
        children = _children_of(parent)
        if children is None:
            return None
        index = _index_of(children, segment)
        if index is None:
            return None
        parent = children[index]

    if _checks._children(parent) is None and not _can_have_children(parent):
        return None

    return parent, _index_of(_children_of(parent) or [], path_segments[-1])


def _can_have_children(instance: aas_types.Class) -> bool:
    return isinstance(
        instance,
        (
            aas_types.Submodel,
            aas_types.SubmodelElementCollection,
            aas_types.SubmodelElementList,
            aas_types.Entity,
            aas_types.AnnotatedRelationshipElement,
        ),
    )


def find(
    submodel: Optional[aas_types.Submodel], id_short_path: str
) -> Optional[aas_types.SubmodelElement]:
    """Find the element at :paramref:`id_short_path` in :paramref:`submodel`, if any."""
    if submodel is None:
        return None

    located = _parent_and_index(submodel, id_short_path)
    if located is None:
        return None

    parent, index = located
    if index is None:
        return None

    element = (_children_of(parent) or [])[index]
    assert isinstance(element, aas_types.SubmodelElement)
    return element


def _parent_at(
    submodel: aas_types.Submodel, parent_path: Optional[str]
) -> Optional[aas_types.Class]:
    if parent_path is None:
        return submodel

    parent = find(submodel, parent_path)
    if parent is None or not _can_have_children(parent):
        return None

    return parent


def without(
    submodel: Optional[aas_types.Submodel], id_short_path: str
) -> Optional[aas_types.Submodel]:
    """
    Copy :paramref:`submodel` without the element at :paramref:`id_short_path`.

    :returns: the copy, or None if there is no submodel or no element at the path
    """
    if submodel is None:
        return None

    result = copy.deepcopy(submodel)
    located = _parent_and_index(result, id_short_path)
    if located is None:
        return None

    parent, index = located
    if index is None:
        return None

    children = _children_of(parent) or []
    del children[index]
    _set_children(parent, children)
    return result


def with_element(
    submodel: Optional[aas_types.Submodel],
    id_short_path: str,
    element: aas_types.SubmodelElement,
) -> Optional[aas_types.Submodel]:
    """
    Copy :paramref:`submodel` with :paramref:`element` at :paramref:`id_short_path`.

    The element replaces the existing one at the path, or is appended to the children
    of the parent if there is none yet.

    :returns: the copy, or None if there is no submodel or no parent of the path
    """
    if submodel is None:
        return None

    result = copy.deepcopy(submodel)
    located = _parent_and_index(result, id_short_path)
    if located is None:
        return None

    parent, index = located
    children = _children_of(parent) or []
    if index is None:
        children.append(copy.deepcopy(element))
    else:
        children[index] = copy.deepcopy(element)
    _set_children(parent, children)
    return result


def added(
    before: Optional[aas_types.Submodel],
    after: Optional[aas_types.Submodel],
    parent_path: Optional[str],
    element: aas_types.SubmodelElement,
) -> bool:
    """
    Check that :paramref:`after` is :paramref:`before` with :paramref:`element` added.

    The element is added among the children of the element at
    :paramref:`parent_path`, or among the top-level elements of the submodel if
    :paramref:`parent_path` is None. Part 2 does not say where a new item of
    a submodel element list goes, so we accept any position, as long as the other
    items keep their order.
    """
    if before is None or after is None:
        return False

    expected_base = copy.deepcopy(before)
    parent = _parent_at(expected_base, parent_path)
    if parent is None:
        return False

    children = _children_of(parent) or []
    positions = (
        range(len(children) + 1)
        if isinstance(parent, aas_types.SubmodelElementList)
        else [len(children)]
    )

    for position in positions:
        candidate = copy.deepcopy(expected_base)
        candidate_parent = _parent_at(candidate, parent_path)
        assert candidate_parent is not None
        candidate_children = _children_of(candidate_parent) or []
        candidate_children.insert(position, copy.deepcopy(element))
        _set_children(candidate_parent, candidate_children)

        if _checks.same(candidate, after):
            return True

    return False


def changed_only_at(
    before: Optional[aas_types.Submodel],
    after: Optional[aas_types.Submodel],
    id_short_path: str,
) -> bool:
    """
    Check that :paramref:`before` and :paramref:`after` differ at most at the path.

    The element at :paramref:`id_short_path` must exist in :paramref:`after`. If it
    does not exist in :paramref:`before`, it must have been added to its parent.
    """
    if before is None or after is None:
        return False

    element = find(after, id_short_path)
    if element is None:
        return False

    expected = with_element(before, id_short_path, element)
    return expected is not None and _checks.same(expected, after)


def changed_only_in_attribute(
    before: Optional[aas_types.Submodel],
    after: Optional[aas_types.Submodel],
    id_short_path: str,
    attributes: Sequence[str],
) -> bool:
    """
    Check that :paramref:`after` differs from :paramref:`before` at most in the
    attributes.

    Only the :paramref:`attributes` of the element at :paramref:`id_short_path`
    may differ, given as the names of the Python properties.
    """
    if before is None or after is None:
        return False

    old_element = find(before, id_short_path)
    new_element = find(after, id_short_path)
    if old_element is None or new_element is None:
        return False

    expected_element = copy.deepcopy(old_element)
    for attribute in attributes:
        setattr(expected_element, attribute, getattr(new_element, attribute))

    expected = with_element(before, id_short_path, expected_element)
    return expected is not None and _checks.same(expected, after)


#: Properties of the JSON serialization, per model type, which hold the value of
#: an element in the sense of the ValueOnly format of Part 2.
#:
#: The items of a submodel element list are its value, since a list is
#: serialized as an array of the values of its items. The children of the other
#: elements are named by their ID-shorts, so they are not a value themselves, only
#: their values are.
_VALUE_KEYS_BY_MODEL_TYPE: Final[Mapping[str, FrozenSet[str]]] = {
    "Property": frozenset(["value"]),
    "MultiLanguageProperty": frozenset(["value"]),
    "ReferenceElement": frozenset(["value"]),
    "Range": frozenset(["min", "max"]),
    "Blob": frozenset(["contentType", "value"]),
    "File": frozenset(["contentType", "value"]),
    "RelationshipElement": frozenset(["first", "second"]),
    "AnnotatedRelationshipElement": frozenset(["first", "second"]),
    "Entity": frozenset(["entityType", "globalAssetId", "specificAssetIds"]),
    "BasicEventElement": frozenset(["observed"]),
    "SubmodelElementList": frozenset(["value"]),
}

#: Properties of the JSON serialization, per model type, which hold the children
#: named by their ID-shorts
_NAMED_CHILDREN_KEY_BY_MODEL_TYPE: Final[Mapping[str, str]] = {
    "Submodel": "submodelElements",
    "SubmodelElementCollection": "value",
    "Entity": "statements",
    "AnnotatedRelationshipElement": "annotations",
}


def _model_type(jsonable: Any) -> str:
    if isinstance(jsonable, collections.abc.Mapping):
        model_type = jsonable.get("modelType", "")
        if isinstance(model_type, str):
            return model_type
    return ""


def _without_values(jsonable: Any) -> Any:
    """Remove the values from the JSON serialization of an element, at all depths."""
    array_like = aas_common.try_to_cast_to_array_like(jsonable)
    if array_like is not None:
        return [_without_values(item) for item in array_like]

    if not isinstance(jsonable, collections.abc.Mapping):
        return jsonable

    model_type = _model_type(jsonable)
    value_keys = _VALUE_KEYS_BY_MODEL_TYPE.get(model_type, frozenset())
    children_key = _NAMED_CHILDREN_KEY_BY_MODEL_TYPE.get(model_type, None)

    result = {}
    for key, value in jsonable.items():
        if key in value_keys and key != children_key:
            continue

        result[key] = _without_values(value) if key == children_key else value

    return result


def _content_of(jsonable: Any) -> Dict[str, Any]:
    """
    Give the value and the children of the serialized element :paramref:`jsonable`.

    These are the parts of an element which a patch of its metadata must not change.
    """
    assert isinstance(jsonable, collections.abc.Mapping)
    model_type = _model_type(jsonable)
    keys = set(_VALUE_KEYS_BY_MODEL_TYPE.get(model_type, frozenset()))
    children_key = _NAMED_CHILDREN_KEY_BY_MODEL_TYPE.get(model_type, None)
    if children_key is not None:
        keys.add(children_key)

    return {key: jsonable[key] for key in sorted(keys) if key in jsonable}


def _canonical_at(
    submodel: aas_types.Submodel, id_short_path: Optional[str]
) -> Optional[Any]:
    if id_short_path is None:
        return _checks.canonical(submodel)

    element = find(submodel, id_short_path)
    return None if element is None else _checks.canonical(element)


def metadata_patched(
    before: Optional[aas_types.Submodel],
    after: Optional[aas_types.Submodel],
    id_short_path: Optional[str],
) -> bool:
    """
    Check that a patch of the metadata changed nothing but the metadata.

    The metadata are given for the element at :paramref:`id_short_path`, or for
    the submodel itself if :paramref:`id_short_path` is None. Part 2 notes that
    "values remain unchanged with content=metadata". Moreover, the metadata do not
    include the children, so the children stay as they were, too.
    """
    if before is None or after is None:
        return False

    if id_short_path is not None and not changed_only_at(before, after, id_short_path):
        return False

    old = _canonical_at(before, id_short_path)
    new = _canonical_at(after, id_short_path)
    return old is not None and new is not None and _content_of(old) == _content_of(new)


def values_patched(
    before: Optional[aas_types.Submodel],
    after: Optional[aas_types.Submodel],
    id_short_path: Optional[str],
) -> bool:
    """
    Check that a patch in the ValueOnly format changed nothing but the values.

    The values are given for the element at :paramref:`id_short_path`, or for
    the whole submodel if :paramref:`id_short_path` is None. The ValueOnly format
    carries only the values, so all the other attributes stay as they were.
    """
    if before is None or after is None:
        return False

    if id_short_path is not None and not changed_only_at(before, after, id_short_path):
        return False

    old = _canonical_at(before, id_short_path)
    new = _canonical_at(after, id_short_path)
    return (
        old is not None
        and new is not None
        and _without_values(old) == _without_values(new)
    )


def _contains(sent: Any, stored: Any) -> bool:
    """
    Check that the ValueOnly :paramref:`stored` carries everything in :paramref:`sent`.

    The objects of the ValueOnly format name the elements by their ID-shorts, so
    :paramref:`stored` may have more of them than :paramref:`sent`; the arrays, the
    values of the submodel element lists and of the multi-language properties, must
    match item by item.
    """
    if sent is None:
        return True

    if isinstance(sent, collections.abc.Mapping):
        return isinstance(stored, collections.abc.Mapping) and all(
            key in stored and _contains(value, stored[key])
            for key, value in sent.items()
        )

    sent_items = aas_common.try_to_cast_to_array_like(sent)
    if sent_items is not None:
        stored_items = aas_common.try_to_cast_to_array_like(stored)
        return (
            stored_items is not None
            and len(sent_items) == len(stored_items)
            and all(
                _contains(sent_item, stored_item)
                for sent_item, stored_item in zip(sent_items, stored_items, strict=True)
            )
        )

    return bool(sent == stored)


def values_stored(
    sent: Union[aas_types.Submodel, aas_types.SubmodelElement],
    after: Optional[aas_types.Submodel],
    id_short_path: Optional[str],
) -> bool:
    """
    Check that the normal view :paramref:`after` gives back the values of a patch.

    The values were sent in the ValueOnly format for the element at
    :paramref:`id_short_path`, or for the whole submodel if :paramref:`id_short_path`
    is None. Part 2 defines the ValueOnly format as a serialization of the same
    submodel, so serializing the stored submodel in the ValueOnly format gives back
    the values which were sent. The elements which the patch does not name may keep
    their values, since Part 2 does not say whether a patch removes them.
    """
    if after is None:
        return False

    stored: Optional[Union[aas_types.Submodel, aas_types.SubmodelElement]] = (
        after if id_short_path is None else find(after, id_short_path)
    )
    if stored is None:
        return False

    try:
        sent_values = _value_only.serialize(sent)
        stored_values = _value_only.serialize(stored)
    except ValueError:
        # NOTE (mristin):
        # The client could not have sent the values, so there is nothing to compare.
        return True

    return _contains(sent_values, stored_values)


def downloaded(download: ContextManager[http.Download]) -> bytes:
    """Read the whole content of :paramref:`download`."""
    with download as opened:
        return b"".join(opened.iter_chunks())


def uploaded_content(content: Union[bytes, IO[bytes]], stored: "Later[bytes]") -> bool:
    """
    Check that the server gives back :paramref:`content` as :paramref:`stored`.

    The content of a stream has already been consumed by the upload, so we can
    only compare the content given as bytes.
    """
    if not isinstance(content, bytes):
        return True

    return stored.value == content


# endregion
