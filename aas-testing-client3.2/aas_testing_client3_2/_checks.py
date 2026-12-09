# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Provide the checks shared among the contracts of the testing client.

The postconditions of :py:mod:`icontract` see only the arguments and the result of
a function. Hence every operation is split into a public function, which gives
the result of the client, and a private one, which gives the whole
:py:class:`Exchange`, so that the postconditions can check the raw response.
"""

import base64
import collections.abc
import copy
import dataclasses
import datetime
import functools
import importlib
import inspect
import itertools
import json
import re
import urllib.parse
from typing import (
    Any,
    Callable,
    Final,
    Generic,
    Iterable,
    List,
    Mapping,
    Optional,
    Sequence,
    TypeVar,
    Union,
)

import aas_core3_2.common as aas_common
import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types
import aas_core3_2.verification as aas_verification
import icontract

from aas_client3_2 import _bulk
from aas_client3_2 import _invocation
from aas_client3_2 import _json
from aas_client3_2 import _value_only
from aas_client3_2 import description
from aas_client3_2 import errors
from aas_client3_2 import http
from aas_client3_2 import profiles

T = TypeVar("T")


@dataclasses.dataclass(frozen=True)
class Exchange(Generic[T]):
    """Bundle the request, the raw response and the parsed value of an operation."""

    #: Request as built by the client
    request: http.Request

    #: Raw response of the server
    response: http.Response

    #: Value parsed by the client from the response
    value: T


# fmt: off
@icontract.ensure(
    lambda location_on_201, result:
    not location_on_201
    or result.response.status_code != 201
    or has_location(result.response),
    "The server tells the location of the created resource in the header Location",
)
# fmt: on
def exchange(
    server: http.Server,
    request: http.Request,
    parse: Callable[[http.Response], T],
    *,
    location_on_201: bool = True,
) -> Exchange[T]:
    """
    Send :paramref:`request`, and parse the response with :paramref:`parse`.

    A response with 201 must have a ``Location`` header. The OpenAPI of Part 2
    gives the header to every 201 except two, which pass
    :paramref:`location_on_201` as False:

    * ``PutAssetAdministrationShell`` creates the shell at the URL of the request
      itself, ``/aas``. HTTP (RFC 9110, section 15.3.2) takes the target URI as
      the created resource if a 201 has no ``Location``, so the header tells
      nothing new there.
    * ``PostAllAssetLinksById`` creates asset links, which have no URL of their
      own that ``Location`` could give.

    The content type needs no check here: the parse functions of the client
    already reject a response whose content type is not the one which the request
    accepts.
    """
    response = http.send(server.transport, request)
    return Exchange(request=request, response=response, value=parse(response))


def is_server_error(exception: errors.HttpError) -> bool:
    """
    Check that :paramref:`exception` signals a failure of the server itself.

    Part 2 maps an "unexpected condition" to 500, and the gateway errors are no
    answer of the API at all. A well-formed request answered with them always
    points to a bug of the server. Only 501 is an answer which Part 2 intends:
    the server does not implement an operation beyond its service profiles.
    """
    status_code = exception.response.status_code
    return 500 <= status_code < 600 and status_code != 501


def violation_of_server_error(exception: errors.HttpError) -> icontract.ViolationError:
    """Explain the server error :paramref:`exception` as a violated contract."""
    return icontract.ViolationError(
        f"The server failed internally, which is never a conformant answer to "
        f"a well-formed request: {exception}"
    )


F = TypeVar("F", bound=Callable[..., Any])


def is_rejection(exception: errors.HttpError) -> bool:
    """Check that :paramref:`exception` signals that the server rejected the request."""
    return 400 <= exception.response.status_code < 500


def has_result(exception: errors.HttpError) -> bool:
    """
    Check that the body of the rejection :paramref:`exception` is a valid ``Result``.

    Part 2 states that "in case of a failed operation execution, a result object
    shall be returned containing more information about the reasons why
    the operation failed to execute", and its table of the status codes marks every
    failure, except 501, as one which has a result object. The messages of
    the result are optional, so we check only the schema and the verification.
    """
    return (
        http.has_media_type(exception.response.headers, _json.CONTENT_TYPE)
        and exception.result is not None
        and verifies(exception.result)
    )


def violation_of_missing_result(
    exception: errors.HttpError,
) -> icontract.ViolationError:
    """Explain the rejection :paramref:`exception` without a result as a violation."""
    return icontract.ViolationError(
        f"The server rejected the request with "
        f"the status code {exception.response.status_code}, but its body is not "
        f"a valid Result in JSON, which Part 2 requires for every failure: "
        f"Content-Type {http.find_header(exception.response.headers, 'Content-Type')!r}, "
        f"body {exception.response.body[:256]!r}"
    )


def _client_function(func: Callable[..., Any]) -> Optional[Callable[..., object]]:
    """
    Find the function of the client which :paramref:`func` mirrors.

    The modules of the testing client have the same names and the same functions as
    the API modules of the client.
    """
    module_name = func.__module__.rsplit(".", maxsplit=1)[-1]
    try:
        module = importlib.import_module(f"aas_client3_2.{module_name}")
    except ImportError:
        return None

    found = getattr(module, func.__name__, None)
    return found if callable(found) else None


def declares_profile_with(server: http.Server, func: Callable[..., Any]) -> bool:
    """
    Check that :paramref:`server` declares a profile which covers :paramref:`func`.

    The profiles are read from the description of the server. If the server does
    not describe itself, or the operation is not covered by any profile which
    the client knows, we can not tell, and give False.
    """
    client_function = _client_function(func)
    if client_function is None:
        return False

    try:
        declared = description.get_self_description_profiles(server)
    except (errors.Error, ValueError):
        return False

    return client_function in profiles.functions_of(declared)


def violation_of_undeclared_not_implemented(
    func: Callable[..., Any], exception: errors.HttpError
) -> icontract.ViolationError:
    """Explain a 501 for an operation of a declared profile as a violation."""
    return icontract.ViolationError(
        f"The server answered {func.__name__} with 501 Not Implemented, but it "
        f"declares a service profile which includes the operation in its "
        f"description; Part 2 intends 501 only for the operations beyond the "
        f"supported profiles: {exception}"
    )


def _check_error(
    func: Callable[..., Any],
    signature: inspect.Signature,
    args: Sequence[Any],
    kwargs: Mapping[str, Any],
    exception: errors.HttpError,
) -> None:
    """Raise a violation if the error :paramref:`exception` is not conformant."""
    if is_server_error(exception):
        raise violation_of_server_error(exception) from exception

    if is_rejection(exception) and not has_result(exception):
        raise violation_of_missing_result(exception) from exception

    if isinstance(exception, errors.NotImplementedByServer):
        server = signature.bind(*args, **kwargs).arguments.get("server", None)
        if isinstance(server, http.Server) and declares_profile_with(server, func):
            raise violation_of_undeclared_not_implemented(
                func, exception
            ) from exception


def checked_errors(func: F) -> F:
    """
    Check the errors of :paramref:`func`, and turn the violations into contract errors.

    The checks are:

    * a server error (5xx except 501) is never a conformant answer to
      a well-formed request,
    * a rejection (4xx) carries a valid ``Result`` in its body, and
    * a 501 is given only for an operation which no profile in the description of
      the server covers.

    A test could otherwise expect an :py:class:`errors.HttpError`, such as when it
    checks that a request is rejected, and accept a non-conformant answer instead.
    Put the decorator directly above the function, below
    :py:func:`contextlib.contextmanager`, so that it also covers the errors
    raised when a download is entered.
    """
    signature = inspect.signature(func)

    if inspect.isgeneratorfunction(func):

        @functools.wraps(func)
        def generator_wrapper(*args: Any, **kwargs: Any) -> Any:
            try:
                return (yield from func(*args, **kwargs))
            except errors.HttpError as exception:
                _check_error(func, signature, args, kwargs, exception)
                raise

        return generator_wrapper  # type: ignore[return-value]

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return func(*args, **kwargs)
        except errors.HttpError as exception:
            _check_error(func, signature, args, kwargs, exception)
            raise

    return wrapper  # type: ignore[return-value]


def has_json_content_type(response: http.Response) -> bool:
    """Check that the ``Content-Type`` of :paramref:`response` is JSON."""
    content_type = http.find_header(response.headers, "Content-Type")
    if content_type is None:
        return False

    # NOTE (mristin):
    # The media type might be followed by parameters such as ``charset=utf-8``.
    return content_type.split(";")[0].strip().lower() == _json.CONTENT_TYPE


def has_text_content_type(response: http.Response) -> bool:
    """Check that the ``Content-Type`` of :paramref:`response` is ``text/plain``."""
    content_type = http.find_header(response.headers, "Content-Type")
    if content_type is None:
        return False

    return content_type.split(";")[0].strip().lower() == "text/plain"


def has_location(response: http.Response) -> bool:
    """Check that :paramref:`response` has a non-empty ``Location`` header."""
    location = http.find_header(response.headers, "Location")
    return location is not None and len(location.strip()) > 0


def has_status_location(response: http.Response, status_segment: str) -> bool:
    """
    Check that the ``Location`` of :paramref:`response` ends with
    :paramref:`status_segment` followed by the handle, as Part 2 defines it.

    The client also accepts a location of the status of an invocation with
    ``/$value`` appended, which Part 2 does not define, so we report it here.
    """
    location = http.find_header(response.headers, "Location")
    if location is None:
        return False

    path = urllib.parse.urlsplit(location).path
    index = path.rfind(status_segment)
    if index < 0:
        return False

    segment = path[index + len(status_segment) :]
    return len(segment) > 0 and "/" not in segment


def verifies(instance: Optional[aas_types.Class]) -> bool:
    """Check that :paramref:`instance` passes :py:mod:`aas_core3_2.verification`."""
    if instance is None:
        return True

    return next(aas_verification.verify(instance), None) is None


def are_identifiers(identifiers: Iterable[str]) -> bool:
    """Check that :paramref:`identifiers` pass :py:mod:`aas_core3_2.verification`."""
    return all(
        next(aas_verification.verify_identifier(identifier), None) is None
        for identifier in identifiers
    )


#: Properties, per model type, which hold the elements named by their ID-shorts.
#:
#: Part 1 states that the elements of a submodel element collection are not ordered,
#: and only recommends to keep the order of the submodel template. The elements of
#: a submodel, the statements of an entity and the annotations of a relationship are
#: named by their ID-shorts in the same way, and Part 1 does not order them either.
#: The elements of a submodel element list, in contrast, are ordered.
_UNORDERED_BY_MODEL_TYPE: Final[Mapping[str, str]] = {
    "Submodel": "submodelElements",
    "SubmodelElementCollection": "value",
    "Entity": "statements",
    "AnnotatedRelationshipElement": "annotations",
}


def _with_defaults(instance: aas_types.Class) -> aas_types.Class:
    """
    Copy :paramref:`instance`, and set the optional attributes to their defaults.

    Part 1 defines the defaults of a few optional attributes, such as ``kind`` of
    a submodel, which is ``Instance`` if not set. An attribute which is not set
    and an attribute which is set to its default mean the same, so a server may
    give either.
    """
    result = copy.deepcopy(instance)
    for something in itertools.chain([result], result.descend()):
        if (isinstance(something, aas_types.HasKind) and something.kind is None) or (
            isinstance(something, aas_types.Qualifier) and something.kind is None
        ):
            something.kind = something.kind_or_default()
        elif (
            isinstance(something, aas_types.SubmodelElementList)
            and something.order_relevant is None
        ):
            something.order_relevant = something.order_relevant_or_default()
        elif (
            isinstance(something, aas_types.Extension) and something.value_type is None
        ):
            something.value_type = something.value_type_or_default()
    return result


def canonical(instance: aas_types.Class) -> aas_jsonization.Jsonable:
    """
    Serialize :paramref:`instance` to JSON, in a form which compares by meaning.

    The optional attributes with a default in Part 1 are set to it (see
    :py:func:`_with_defaults`), and the elements named by their ID-shorts are
    sorted by their ID-shorts, so that two instances compare equal regardless of
    the order a server chose for them.
    """
    result: aas_jsonization.Jsonable = _canonical_jsonable(
        aas_jsonization.to_jsonable(_with_defaults(instance))
    )
    return result


def _canonical_jsonable(jsonable: Any) -> Any:
    array_like = aas_common.try_to_cast_to_array_like(jsonable)
    if array_like is not None:
        return [_canonical_jsonable(item) for item in array_like]

    if not isinstance(jsonable, collections.abc.Mapping):
        return jsonable

    result = {key: _canonical_jsonable(value) for key, value in jsonable.items()}

    unordered = _UNORDERED_BY_MODEL_TYPE.get(result.get("modelType", ""), None)
    if (
        unordered is not None
        and aas_common.try_to_cast_to_array_like(result.get(unordered)) is not None
    ):
        result[unordered] = sorted(
            result[unordered],
            key=lambda item: (
                item.get("idShort", "")
                if isinstance(item, collections.abc.Mapping)
                else ""
            ),
        )

    return result


def same(expected: aas_types.Class, got: Optional[aas_types.Class]) -> bool:
    """
    Check that :paramref:`got` is :paramref:`expected`.

    The order of the elements named by their ID-shorts is ignored (see
    :py:func:`canonical`).
    """
    if got is None:
        return False

    return canonical(expected) == canonical(got)


def body_is_same(
    response: http.Response,
    from_jsonable: Callable[[aas_jsonization.Jsonable], aas_types.Class],
    expected: aas_types.Class,
) -> bool:
    """Check that the JSON body of :paramref:`response` is :paramref:`expected`."""
    return has_json_content_type(response) and same(
        expected, _json.parse(response, from_jsonable)
    )


def at_most(items: Sequence[object], limit: Optional[int]) -> bool:
    """Check that there are no more :paramref:`items` than :paramref:`limit`, if set."""
    return limit is None or len(items) <= limit


def is_model_reference_to(
    reference: aas_types.Reference,
    key_type: aas_types.KeyTypes,
    identifier: Optional[str],
) -> bool:
    """
    Check that :paramref:`reference` refers to exactly the given identifiable.

    The :paramref:`identifier` is None if the client does not know it, as at
    the endpoints of the Asset Administration Shell API and the Submodel API.
    """
    return (
        reference.type == aas_types.ReferenceTypes.MODEL_REFERENCE
        and len(reference.keys) == 1
        and reference.keys[0].type == key_type
        and (identifier is None or reference.keys[0].value == identifier)
    )


def has_semantic_id(
    instance: aas_types.HasSemantics, semantic_id: aas_types.Reference
) -> bool:
    """
    Check that :paramref:`instance` has :paramref:`semantic_id`.

    The specification lets the query parameter ``semanticId`` target both
    the semantic ID and the supplemental semantic IDs.
    """
    if instance.semantic_id is not None and same(semantic_id, instance.semantic_id):
        return True

    return any(
        same(semantic_id, supplemental)
        for supplemental in instance.over_supplemental_semantic_ids_or_empty()
    )


def without_blob_values(instance: aas_types.Class) -> bool:
    """Check that no blob in :paramref:`instance`, nor in itself, carries a value."""
    if isinstance(instance, aas_types.Blob) and instance.value is not None:
        return False

    return not any(
        isinstance(descendant, aas_types.Blob) and descendant.value is not None
        for descendant in instance.descend()
    )


def blob_values_omitted(
    extent: Optional[aas_types.Extent], instance: aas_types.Class
) -> bool:
    """
    Check that the blob values are omitted unless :paramref:`extent` requests them.

    The default extent is ``withoutBlobValue``.
    """
    if extent == aas_types.Extent.WITH_BLOB_VALUE:
        return True

    return without_blob_values(instance)


def last_id_short(id_short_path: str) -> Optional[str]:
    """
    Give the ID-short at the end of :paramref:`id_short_path`.

    :returns: the ID-short, or None if the path ends with an index such as ``[0]``

    >>> last_id_short("motor.speed")
    'speed'
    >>> last_id_short("motor")
    'motor'
    >>> print(last_id_short("motor.list[0]"))
    None
    """
    if id_short_path.endswith("]"):
        return None

    return id_short_path.rsplit(".", maxsplit=1)[-1]


def _children(instance: aas_types.Class) -> Optional[Sequence[aas_types.Class]]:
    """
    Give the children of :paramref:`instance` in the sense of the modifier Level.

    Part 2 defines the children as the submodel elements in ``submodelElements``
    of a submodel, ``value`` of a submodel element collection or list,
    ``statements`` of an entity and ``annotations`` of an annotated relationship
    element.
    """
    if isinstance(instance, aas_types.Submodel):
        return instance.submodel_elements

    if isinstance(
        instance,
        (aas_types.SubmodelElementCollection, aas_types.SubmodelElementList),
    ):
        return instance.value

    if isinstance(instance, aas_types.Entity):
        return instance.statements

    if isinstance(instance, aas_types.AnnotatedRelationshipElement):
        return instance.annotations

    return None


def respects_level(level: Optional[aas_types.Level], instance: aas_types.Class) -> bool:
    """
    Check that :paramref:`instance` is not deeper than :paramref:`level` allows.

    With ``Core``, Part 2 returns "only elements of a requested hierarchy level as
    well as direct children". Hence no direct child of :paramref:`instance` has
    children of its own. The examples of Part 2 omit them, instead of giving empty
    lists. With ``Deep`` (the default), all the children on all the levels are
    returned, which we can not check without knowing the stored content.
    """
    if level != aas_types.Level.CORE:
        return True

    children = _children(instance)
    if children is None:
        return True

    return all(_children(child) is None for child in children)


def value_only_serializable(
    instance: Union[aas_types.Submodel, aas_types.SubmodelElement],
) -> bool:
    """
    Check that the client can serialize :paramref:`instance` in the ValueOnly format.

    This is not the case for operations and capabilities, which Part 1 excludes
    from the format, and for the values which JSON can not represent, such as
    an ``xs:double`` of ``INF``.
    """
    try:
        _value_only.serialize(instance)
    except ValueError:
        return False

    return True


def are_single_entry_objects(items: Iterable[aas_types.JsonObject]) -> bool:
    """
    Check that each of :paramref:`items` is a JSON object with exactly one key.

    Each item of a page of the values of the submodel elements maps the ID-short
    of the element to its value.
    """
    return all(len(item) == 1 for item in items)


#: Match a single segment of an ID-short path, an ID-short or an index
_SEGMENT_RE: Final[re.Pattern[str]] = re.compile(
    r"\[(?P<index>[0-9]+)\]|(?P<id_short>[^.\[\]]+)"
)


def segments(id_short_path: str) -> List[str]:
    """
    Split :paramref:`id_short_path` into its ID-shorts and indices.

    >>> segments("motor.readings[1].value")
    ['motor', 'readings', '1', 'value']
    >>> segments("speed")
    ['speed']
    """
    return [
        match.group("index") or match.group("id_short")
        for match in _SEGMENT_RE.finditer(id_short_path)
    ]


def are_path_items(paths: Iterable[str]) -> bool:
    """Check that every item of :paramref:`paths` is a valid ID-short path."""
    return all(aas_verification.matches_path_item(path) for path in paths)


def is_within(path: str, id_short_path: str) -> bool:
    """
    Check that :paramref:`path` is :paramref:`id_short_path` or one of its descendants.

    >>> is_within("motor.speed", "motor")
    True
    >>> is_within("motor", "motor")
    True
    >>> is_within("readings[0]", "readings")
    True
    >>> is_within("motorbike", "motor")
    False
    """
    return path == id_short_path or path.startswith(
        (id_short_path + ".", id_short_path + "[")
    )


def respects_level_of_paths(
    level: Optional[aas_types.Level],
    paths: Iterable[str],
    id_short_path: Optional[str] = None,
) -> bool:
    """
    Check that :paramref:`paths` go no deeper than :paramref:`level` allows.

    With ``Core``, the paths of a submodel (:paramref:`id_short_path` is None)
    are those of its top-level elements, and the paths of an element are its own
    and those of its direct children (see the annex "SerializationModifier
    Examples" of Part 2). With ``Deep`` (the default), we can not check anything
    without knowing the stored content.

    >>> respects_level_of_paths(aas_types.Level.CORE, ["motor", "speed"])
    True
    >>> respects_level_of_paths(aas_types.Level.CORE, ["motor", "motor.speed"])
    False
    >>> respects_level_of_paths(
    ...     aas_types.Level.CORE, ["motor", "motor.speed", "motor.list"], "motor"
    ... )
    True
    >>> respects_level_of_paths(aas_types.Level.CORE, ["motor.list[0]"], "motor")
    False
    """
    if level != aas_types.Level.CORE:
        return True

    depth = 0 if id_short_path is None else len(segments(id_short_path))
    return all(len(segments(path)) <= depth + 1 for path in paths)


def is_model_reference_to_element(
    reference: aas_types.Reference,
    submodel_identifier: Optional[str],
    id_short_path: str,
) -> bool:
    """
    Check that :paramref:`reference` refers to the element at :paramref:`id_short_path`.

    The first key refers to the submodel, and the following keys hold the ID-shorts
    and the indices along the path. We do not check the types of the following keys,
    since we do not know the kinds of the elements. The :paramref:`submodel_identifier`
    is None if the client does not know it, as at the endpoint of the Submodel API.
    """
    return (
        reference.type == aas_types.ReferenceTypes.MODEL_REFERENCE
        and len(reference.keys) >= 2
        and reference.keys[0].type == aas_types.KeyTypes.SUBMODEL
        and (
            submodel_identifier is None
            or reference.keys[0].value == submodel_identifier
        )
        and [key.value for key in reference.keys[1:]] == segments(id_short_path)
    )


@icontract.require(
    lambda download: download.content_type is not None,
    "The server gives the content type of the file",
)
def checked_download(download: http.Download) -> http.Download:
    """
    Give :paramref:`download` back, after checking its headers.

    The content of a download is streamed, so a postcondition can not see it. Hence
    the check runs as a precondition of this function before the download is given
    to the test.
    """
    return download


def is_finished(execution_state: aas_types.ExecutionState) -> bool:
    """
    Check that :paramref:`execution_state` is final.

    Part 2 gives the result of an asynchronous invocation only once its processing
    is finished, so its state is neither ``Initiated`` nor ``Running``.
    """
    return execution_state not in (
        aas_types.ExecutionState.INITIATED,
        aas_types.ExecutionState.RUNNING,
    )


def _decode_jws_segment(segment: str) -> Any:
    """Decode a base64url segment of a JWS to JSON."""
    return json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))


def jws_has_header_parameters(jws: str) -> bool:
    """
    Check that the header of :paramref:`jws` names the algorithm and the certificate.

    Part 2 lists ``alg`` and ``x5c`` among the header parameters of the signatures;
    without the certificate in ``x5c``, the receiver can not verify the signature.
    We do not check the signature itself, since that needs the trusted root
    certificate, which Part 2 leaves to the business partners.
    """
    try:
        header = _decode_jws_segment(jws.split(".", maxsplit=1)[0])
    except ValueError:
        return False

    return (
        isinstance(header, collections.abc.Mapping)
        and isinstance(header.get("alg"), str)
        and aas_common.try_to_cast_to_array_like(header.get("x5c")) is not None
        and len(header["x5c"]) > 0
    )


def jws_payload_is(
    jws: str,
    from_jsonable: Callable[[Any], aas_types.Identifiable],
    identifier: str,
) -> bool:
    """
    Check that the payload of :paramref:`jws` is a valid identifiable with the ID.

    :param jws: JWS in the compact serialization
    :param from_jsonable: de-serialize the identifiable from the payload
    :param identifier: expected identifier of the identifiable
    """
    try:
        instance = from_jsonable(_decode_jws_segment(jws.split(".")[1]))
    except (ValueError, aas_jsonization.DeserializationException):
        return False

    return verifies(instance) and instance.id == identifier


_DATE_TIME_UTC_RE: Final[re.Pattern[str]] = re.compile(
    r"^(?P<date>[0-9]{4}-[0-9]{2}-[0-9]{2})T"
    r"(?P<time>[0-9]{2}:[0-9]{2}:[0-9]{2})(?:\.(?P<fraction>[0-9]+))?"
    r"(?:Z|[+-]00:00)$"
)


def parse_date_time_utc(text: str) -> Optional[datetime.datetime]:
    """
    Parse :paramref:`text` as a ``DateTimeUtc`` of Part 1, if possible.

    A ``DateTimeUtc`` is always in UTC: its time zone is ``Z``, ``+00:00`` or
    ``-00:00``, as :py:func:`aas_core3_2.verification.is_xs_date_time_utc` checks.
    Any other time zone is refused.

    >>> parse_date_time_utc("2026-01-01T00:00:00.1234567Z")
    datetime.datetime(2026, 1, 1, 0, 0, 0, 123456, tzinfo=datetime.timezone.utc)
    >>> parse_date_time_utc("2026-01-01T00:00:00-00:00")
    datetime.datetime(2026, 1, 1, 0, 0, tzinfo=datetime.timezone.utc)
    >>> parse_date_time_utc("2026-12-31T24:00:00Z")
    datetime.datetime(2027, 1, 1, 0, 0, tzinfo=datetime.timezone.utc)
    >>> print(parse_date_time_utc("2026-01-01T01:00:00+01:00"))
    None
    >>> print(parse_date_time_utc("2026-01-01T00:00:00"))
    None
    >>> print(parse_date_time_utc("yesterday"))
    None

    :param text: text to be parsed
    :returns: the date and time in UTC, or None if :paramref:`text` is not
        a ``DateTimeUtc`` which Python can represent (such as the years before 1
        or after 9999)
    """
    if not aas_verification.is_xs_date_time_utc(text):
        return None

    match = _DATE_TIME_UTC_RE.match(text)
    if match is None:
        return None

    # NOTE (mristin):
    # The time 24:00:00 is the end of the day, which is the start of the next day.
    end_of_day = match.group("time") == "24:00:00"
    time = "00:00:00" if end_of_day else match.group("time")

    # NOTE (mristin):
    # The function datetime.fromisoformat before Python 3.11 understands only fractions
    # of 3 or 6 digits, so we normalize the fraction first.
    fraction = (match.group("fraction") or "").ljust(6, "0")[:6]

    try:
        parsed = datetime.datetime.fromisoformat(
            f"{match.group('date')}T{time}.{fraction}+00:00"
        )
        return parsed + datetime.timedelta(days=1) if end_of_day else parsed
    except (ValueError, OverflowError):
        return None


def changed_from(
    created_at: str,
    updated_at: str,
    created_from: Optional[datetime.datetime],
    updated_from: Optional[datetime.datetime],
) -> bool:
    """
    Check that a recent change matches the filters of the time.

    Part 2 combines ``createdFrom`` and ``updatedFrom`` with "or": the change matches
    if it was created at or after :paramref:`created_from`, or updated at or after
    :paramref:`updated_from`. Without either filter, every change matches.
    """
    if created_from is None and updated_from is None:
        return True

    created = parse_date_time_utc(created_at)
    updated = parse_date_time_utc(updated_at)

    return (
        created_from is not None and created is not None and created >= created_from
    ) or (updated_from is not None and updated is not None and updated >= updated_from)


def change_has_semantic_id(
    change: aas_types.SubmodelRecentChange, semantic_id: aas_types.Reference
) -> bool:
    """
    Check that the submodel of :paramref:`change` has :paramref:`semantic_id`.

    As for the submodels, the filter targets both the semantic ID and
    the supplemental semantic IDs.
    """
    if change.semantic_id is not None and same(semantic_id, change.semantic_id):
        return True

    return any(
        same(semantic_id, supplemental)
        for supplemental in change.over_supplemental_semantic_ids_or_empty()
    )


@icontract.ensure(lambda result: has_json_content_type(result.response))
@icontract.ensure(lambda result: verifies(result.value))
@icontract.ensure(lambda result: is_finished(result.value.execution_state))
def follow_to_result(
    server: http.Server, url: str
) -> Exchange[aas_types.BaseOperationResult]:
    """Follow the redirect of a status to the result of an asynchronous invocation."""
    return exchange(
        server, _invocation.build_follow_request(url), _invocation.parse_followed
    )


def redirects_to_the_bulk_result(response: http.Response, handle_id: str) -> bool:
    """
    Check that :paramref:`response` redirects to the result of the bulk operation.

    The specification fixes the result endpoint at ``/bulk/result/{handleId}``, so
    the location must end with it, with the same handle.
    """
    location = http.find_header(response.headers, "Location")
    if location is None:
        return False

    path = urllib.parse.urlsplit(location).path
    index = path.rfind(_bulk.RESULT_SEGMENT)
    if index < 0:
        return False

    segment = path[index + len(_bulk.RESULT_SEGMENT) :]
    return "/" not in segment and urllib.parse.unquote(segment) == handle_id


@icontract.require(
    lambda download, media_type: download.content_type is not None
    and http.has_media_type({"Content-Type": download.content_type}, media_type),
    "The server gives the content in the media type which the specification "
    "or the request asks for",
)
def checked_download_of_media_type(
    download: http.Download, media_type: str
) -> http.Download:
    """
    Give :paramref:`download` back, after checking that it is of :paramref:`media_type`.

    As for :py:func:`checked_download`, the check runs as a precondition, since
    the content is streamed.
    """
    return download


def same_asset_links(
    expected: Sequence[aas_types.SpecificAssetID],
    got: Sequence[aas_types.SpecificAssetID],
) -> bool:
    """
    Check that :paramref:`got` links the same asset IDs as :paramref:`expected`.

    Part 2 lets the server ignore the semantic IDs of the specific asset IDs, and
    does not order the links, so we compare the names, the values and the external
    subject IDs, regardless of the order.
    """

    def key(asset_id: aas_types.SpecificAssetID) -> str:
        return json.dumps(
            [
                asset_id.name,
                asset_id.value,
                (
                    canonical(asset_id.external_subject_id)
                    if asset_id.external_subject_id is not None
                    else None
                ),
            ],
            sort_keys=True,
        )

    return sorted(map(key, expected)) == sorted(map(key, got))


# region Arguments

Argument = Union[
    None,
    aas_types.Class,
    Sequence[aas_types.Class],
]


def frozen(argument: Argument) -> Argument:
    """Copy :paramref:`argument`, so that it can be compared after the call."""
    return copy.deepcopy(argument)


def _jsonable(argument: Argument) -> aas_jsonization.Jsonable:
    if argument is None:
        return None

    if isinstance(argument, aas_types.Class):
        return aas_jsonization.to_jsonable(argument)

    return [aas_jsonization.to_jsonable(item) for item in argument]


def unchanged(old: Argument, new: Argument) -> bool:
    """
    Check that :paramref:`new` equals :paramref:`old` exactly, including the order.

    The client must not change the instances given by the caller, since the caller
    might use them further.
    """
    return _jsonable(old) == _jsonable(new)


# endregion
