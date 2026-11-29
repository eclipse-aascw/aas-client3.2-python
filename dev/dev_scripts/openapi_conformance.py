# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Check the client against the pinned OpenAPI.

The unit test ``dev/tests/test_openapi_conformance.py`` runs the checks on every
commit, in two parts:

* the *static* part inspects the signatures and the docstrings of the public
  functions, without calling them, and
* the *dynamic* part, here, executes them: we call every public function of
  the API modules with sentinel identifiers and example payloads, with all
  the optional arguments set, on a transport which records the request and stops
  the execution.

Both parts take the operations of the OpenAPI from :py:func:`load_operations`.
The dynamic part checks the recorded requests against them:

* the path template, derived from the recorded path by replacing the encoded
  sentinels with the names of the path parameters, and the method,
* the encoding of the path parameters (base64url or as they are),
* the names and the values of the query parameters (encoding, enumerations,
  date-times, integers and booleans),
* the content type of the request body, and whether there is a body at all,
* the media types in ``Accept``, and
* the return type against the schemas of the success responses.

Run as a script, it also writes the OpenAPI reconstructed from the recorded
requests to a file, for manual inspection.
"""

import argparse
import base64
import binascii
import collections.abc
import dataclasses
import datetime
import enum
import importlib
import inspect
import pathlib
import pkgutil
import re
import sys
import types
import typing
import urllib.parse
from typing import (
    Any,
    Callable,
    ContextManager,
    Dict,
    Final,
    FrozenSet,
    List,
    Mapping,
    MutableMapping,
    Optional,
    Sequence,
    Set,
    Tuple,
)

import aas_core3_2.types as aas_types
import yaml

import aas_client3_2
import dev_scripts.common as dev_scripts_common
from aas_client3_2 import http
from aas_client3_2 import query_results

#: Base URL on which the functions are called
BASE_URL: Final[str] = "https://example.com/api/v3.2"

#: Pattern of the field in a docstring which states the implemented operation
IMPLEMENTS_RE: Final[re.Pattern[str]] = re.compile(
    r"^:implements (?P<operation_id>[^\s:`]+): "
    r"``(?P<method>GET|POST|PUT|PATCH|DELETE) (?P<path>/[^`\s]*)``$",
    re.MULTILINE,
)

#: Pattern of a prefix of the paths of an API which is relative to an endpoint
#:
#: The functions of the Asset Administration Shell API and the Submodel API take
#: the endpoint of the shell or the submodel as the base URL, and append the paths
#: without the prefix (``/aas``, ``/submodel``), since a registry lists that
#: endpoint as the address of the resource itself. We infer the prefix from
#: the OpenAPI, see :py:func:`_endpoint_prefix`, and put it back on the recorded
#: path, so that it compares with the OpenAPI.
_ENDPOINT_PREFIX_RE: Final[re.Pattern[str]] = re.compile(r"^(/[a-z][a-z-]*)?$")

#: Path parameters which the client takes as the path segment, already encoded
#:
#: The server gives the handles of the asynchronous operation invocations and of
#: the bulk operations in ``Location``. The client takes them from there, and sends
#: them back as given, instead of encoding them once more: they are already in
#: the form which the server expects in the path, base64url-encoded or not.
_PATH_PARAMETERS_AS_GIVEN: Final[Mapping[str, Set[str]]] = {
    **{
        f"{operation}{suffix}": {"handleId"}
        for operation in (
            "GetOperationAsyncStatus",
            "GetOperationAsyncResult",
            "GetOperationAsyncResult-ValueOnly",
        )
        for suffix in ("", "_AAS", "_AasRepository", "_SubmodelRepository")
    },
    "BulkGetAsyncStatus": {"handleId"},
    "BulkGetAsyncResult": {"handleId"},
}

#: Return types of the client which deviate on purpose from the schemas of
#: the success responses, by the operation IDs
#:
#: All the other return types are derived from the schemas, see
#: :py:func:`return_types_of`. These are design decisions of the client, so they
#: can not be derived, and every new deviation needs to be added here deliberately.
RETURN_TYPE_DEVIATIONS: Final[Mapping[str, Set[str]]] = {
    # The description with all the profiles as strings, including the proprietary
    # ones which aas-core3.2 does not know.
    "GetSelfDescription": {"List[str]"},
    # The status of a bulk operation tells also when it is finished, since
    # the client does not follow the redirect to the result, which the server may
    # delete once it has been fetched.
    "BulkGetAsyncStatus": {"BulkStatus"},
    # The prose of Part 2 lets the query give the descriptors or only their
    # identifiers, but the OpenAPI lists only the descriptors in the result.
    "QueryAssetAdministrationShellDescriptors": {"IdsResult"},
}


@dataclasses.dataclass(frozen=True)
class Implementation:
    """Represent a public function which implements an operation."""

    #: Name of the module, such as ``submodel_repository``
    module: str

    #: Name of the function
    name: str

    #: The function itself
    function: Callable[..., Any]

    #: Operation ID stated in the docstring
    operation_id: str

    #: Method stated in the docstring
    method: str

    #: Path stated in the docstring
    path: str


@dataclasses.dataclass(frozen=True)
class Recording:
    """Represent the request which a function sent, or why it sent none."""

    implementation: Implementation

    #: The recorded request, or None if the function failed before sending
    request: Optional[http.Request]

    #: Description of the failure, if the function failed before sending
    error: Optional[str]

    #: Path template derived from the recorded path
    path_template: Optional[str]

    #: Path parameters, from their names to whether they were base64url-encoded
    path_parameters_encoded: Mapping[str, bool]

    #: Prefix which the function leaves to the endpoint, such as ``/aas``, or empty
    endpoint_prefix: str = ""


@dataclasses.dataclass(frozen=True)
class Parameter:
    """Represent a parameter of an operation in the OpenAPI."""

    name: str

    #: ``path``, ``query`` or ``header``
    location: str

    #: Whether the description asks for UTF-8 base64url encoding
    base64url: bool

    #: Schema of the parameter, as given in the OpenAPI
    schema: Mapping[str, Any]


@dataclasses.dataclass(frozen=True)
class Operation:
    """Represent an operation of the OpenAPI."""

    operation_id: str
    method: str
    path: str
    parameters: Mapping[str, Parameter]

    #: Content types of the request body, or None if there is no body
    request_content_types: Optional[Set[str]]

    #: Names of the fields of a multipart request body, empty if there is none
    multipart_fields: Set[str]

    #: Media types of all the responses, including the errors
    response_media_types: Set[str]

    #: Descriptions of the schemas of the success responses, None if no content
    success_schemas: List[Optional[str]]

    #: API group of the operation, the tag in the OpenAPI, such as ``Submodel API``
    tag: str

    #: Descriptions of the return types which fit the success responses, as given
    #: by :py:func:`describe_annotation`
    return_types: Set[str]


class _Recorded(Exception):  # noqa: N818
    """Stop the execution of a function once its request is recorded."""

    def __init__(self, request: http.Request) -> None:
        super().__init__("The request has been recorded")
        self.request = request


class RecordingTransport(http.Transport):
    """Record the request, and stop the execution by raising."""

    def send(self, request: http.Request) -> ContextManager[http.StreamedResponse]:
        """Record :paramref:`request`, and raise."""
        raise _Recorded(request)


# region Examples


def camel_case(name: str) -> str:
    """Convert the snake-case name of a Python parameter to camel case."""
    head, *tail = name.split("_")
    return head + "".join(word.capitalize() for word in tail)


def sentinel(parameter_name: str) -> str:
    """Give the sentinel string of the Python parameter :paramref:`parameter_name`."""
    camel = camel_case(parameter_name)
    return "Sentinel" + camel[0].upper() + camel[1:]


def _concrete_class(cls: type) -> type:
    """Pick the concrete class of :paramref:`cls`, the first by name if abstract."""
    if not inspect.isabstract(cls):
        return cls

    candidates: List[type] = []
    stack: List[type] = list(cls.__subclasses__())
    while stack:
        subclass = stack.pop()
        stack.extend(subclass.__subclasses__())
        if not inspect.isabstract(subclass):
            candidates.append(subclass)

    if len(candidates) == 0:
        raise TypeError(f"No concrete class of {cls}")

    return min(candidates, key=lambda candidate: candidate.__name__)


def _example_query(select_ids: bool) -> aas_types.Query:
    # NOTE (mristin):
    # The logical expressions are recursive, so we give the simplest one.
    return aas_types.Query(
        condition=aas_types.BooleanLiteral(boolean=True),
        select=aas_types.QuerySelect.ID if select_ids else None,
    )


def _example_instance(cls: type, function_name: str) -> object:
    """Construct an instance of :paramref:`cls` with only its required arguments."""
    if cls is aas_types.Query:
        return _example_query(select_ids=function_name.endswith("_ids"))

    concrete = _concrete_class(cls)

    # NOTE (mristin):
    # The signature of a class gives the parameters of its constructor.
    hints = typing.get_type_hints(vars(concrete)["__init__"])
    arguments: Dict[str, object] = {}
    for name, parameter in inspect.signature(concrete).parameters.items():
        if parameter.default is not inspect.Parameter.empty:
            continue
        arguments[name] = example(hints[name], name, function_name)

    return concrete(**arguments)


def example(annotation: Any, parameter_name: str, function_name: str) -> object:
    """
    Give an example value of the type :paramref:`annotation`.

    The strings are the sentinels of the parameters (see :py:func:`sentinel`), so
    that we can recognize them in the recorded request.
    """
    origin = typing.get_origin(annotation)
    arguments = typing.get_args(annotation)

    if origin is typing.Union:
        # NOTE (mristin):
        # We set all the optional arguments, and take the first arm of the other
        # unions, such as ``bytes`` of ``Union[bytes, IO[bytes]]``.
        arms = [arm for arm in arguments if arm is not type(None)]
        return example(arms[0], parameter_name, function_name)

    if origin in (collections.abc.Sequence, list):
        return [example(arguments[0], parameter_name, function_name)]

    if annotation is str:
        return sentinel(parameter_name)

    if annotation is bool:
        return True

    if annotation is int:
        return 1

    if annotation is bytes:
        return b"sentinel content"

    if annotation is datetime.datetime:
        return datetime.datetime(2020, 1, 2, 3, 4, 5, tzinfo=datetime.timezone.utc)

    if isinstance(annotation, type) and issubclass(annotation, enum.Enum):
        return next(iter(annotation))

    if isinstance(annotation, type):
        return _example_instance(annotation, function_name)

    raise TypeError(f"No example for the parameter {parameter_name}: {annotation}")


# endregion

# region Recording


def api_modules() -> List[types.ModuleType]:
    """List the public modules of the client which implement operations."""
    modules: List[types.ModuleType] = []
    for module_info in pkgutil.iter_modules(aas_client3_2.__path__):
        if module_info.name.startswith("_"):
            continue

        module = importlib.import_module(f"aas_client3_2.{module_info.name}")
        if any(True for _ in implementations_of(module)):
            modules.append(module)

    return modules


def implementations_of(module: types.ModuleType) -> List[Implementation]:
    """List the public functions of :paramref:`module` which implement operations."""
    result: List[Implementation] = []
    for name, function in inspect.getmembers(module, inspect.isfunction):
        if name.startswith("_") or function.__module__ != module.__name__:
            continue

        match = IMPLEMENTS_RE.search(inspect.getdoc(function) or "")
        if match is None:
            continue

        result.append(
            Implementation(
                module=module.__name__.split(".")[-1],
                name=name,
                function=function,
                operation_id=match.group("operation_id"),
                method=match.group("method"),
                path=match.group("path"),
            )
        )

    return result


def _encode_base64url(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode("utf-8")).decode("ascii").rstrip("=")


def _derive_path_template(
    path: str, sentinels: Mapping[str, str]
) -> Tuple[str, Mapping[str, bool]]:
    """
    Replace the encoded sentinels in :paramref:`path` with the names of parameters.

    :param path: the recorded path, relative to the base URL
    :param sentinels: from the sentinels to the camel-case names of the parameters
    :returns: the template, and whether each parameter was base64url-encoded
    """
    by_encoded: Dict[str, Tuple[str, bool]] = {}
    for value, name in sentinels.items():
        by_encoded[_encode_base64url(value)] = (name, True)
        by_encoded[urllib.parse.quote(value, safe="")] = (name, False)

    encoded: Dict[str, bool] = {}
    segments: List[str] = []
    for segment in path.split("/"):
        if segment in by_encoded:
            name, is_base64url = by_encoded[segment]
            segments.append("{" + name + "}")
            encoded[name] = is_base64url
        else:
            segments.append(urllib.parse.unquote(segment))

    return "/".join(segments), encoded


def _endpoint_prefix(declared_path: str, recorded_path: str) -> str:
    """
    Infer the prefix which a function leaves to the endpoint.

    The prefix is what the declared path of the operation (``/aas/asset-information``)
    has before the recorded one (``/asset-information``). It is inferred only if it
    is a single literal segment, so that a wrong path can not be explained away as
    a prefix; :py:func:`check_all` checks that all the functions of a module share
    the same prefix.
    """
    if recorded_path == declared_path or not declared_path.endswith(recorded_path):
        return ""

    prefix = declared_path[: len(declared_path) - len(recorded_path)]
    if _ENDPOINT_PREFIX_RE.match(prefix) is None:
        return ""
    if recorded_path != "" and not recorded_path.startswith("/"):
        return ""

    return prefix


def record(implementation: Implementation) -> Recording:
    """Call :paramref:`implementation` on a recording transport."""
    server = http.Server(transport=RecordingTransport(), base_url=BASE_URL)

    signature = inspect.signature(implementation.function)
    hints = typing.get_type_hints(implementation.function)

    arguments: Dict[str, object] = {}
    sentinels: Dict[str, str] = {}
    for name in list(signature.parameters)[1:]:
        value = example(hints[name], name, implementation.name)
        arguments[name] = value
        if isinstance(value, str):
            sentinels[value] = camel_case(name)

    request: Optional[http.Request] = None
    error: Optional[str] = None
    try:
        result = implementation.function(server, **arguments)

        # NOTE (mristin):
        # The downloads send the request only once their context is entered.
        if hasattr(result, "__enter__"):
            with result:
                pass
            error = "The context of the download was entered without a request"
        else:
            error = "The function returned without sending a request"
    except _Recorded as recorded:
        request = recorded.request
    except Exception as exception:
        error = f"The function failed before sending: {exception!r}"

    path_template: Optional[str] = None
    path_parameters_encoded: Mapping[str, bool] = {}
    endpoint_prefix = ""
    if request is not None and request.url.startswith(BASE_URL):
        path = urllib.parse.urlsplit(request.url[len(BASE_URL) :]).path
        path_template, path_parameters_encoded = _derive_path_template(path, sentinels)
        endpoint_prefix = _endpoint_prefix(implementation.path, path_template)
        path_template = endpoint_prefix + path_template
    elif request is not None:
        error = f"The request is not relative to the base URL: {request.url}"

    return Recording(
        implementation=implementation,
        request=request,
        error=error,
        path_template=path_template,
        path_parameters_encoded=path_parameters_encoded,
        endpoint_prefix=endpoint_prefix,
    )


def record_all() -> List[Recording]:
    """Record the requests of all the public functions of the API modules."""
    return [
        record(implementation)
        for module in api_modules()
        for implementation in implementations_of(module)
    ]


# endregion

# region OpenAPI


def _describe_schema(schema: Mapping[str, Any]) -> str:
    """Describe :paramref:`schema` of a response briefly, such as ``array of X``."""
    if "$ref" in schema:
        return str(schema["$ref"]).split("/")[-1]

    if schema.get("type") == "array":
        return "array of " + _describe_schema(schema.get("items", {}))

    if "allOf" in schema:
        # NOTE (mristin):
        # The pages of the identifiers are given inline as the paged result with
        # the result of the type string.
        parts = list(schema["allOf"])
        if any(str(part.get("$ref", "")).endswith("/PagedResult") for part in parts):
            for part in parts:
                result = part.get("properties", {}).get("result")
                if result is not None:
                    return "page of " + _describe_schema(result.get("items", {}))

    if schema.get("type") == "string" and schema.get("format") == "binary":
        return "binary"

    return str(schema.get("type", "unknown"))


def _class_names() -> Mapping[str, str]:
    """Map the lower-case names of the classes of aas-core3.2 to the names."""
    return {
        name.lower(): name
        for name, cls in inspect.getmembers(aas_types, inspect.isclass)
        if cls.__module__ == aas_types.__name__
    }


def _page_classes() -> List[type]:
    """List the classes of the pages, the paged results with an item type."""
    candidates = [
        cls
        for _, cls in inspect.getmembers(aas_types, inspect.isclass)
        if cls.__module__ == aas_types.__name__
    ] + [query_results.IdsResult]

    return [
        cls
        for cls in candidates
        if "__init__" in cls.__dict__
        and {"paging_metadata", "result"}
        <= set(typing.get_type_hints(cls.__dict__["__init__"]))
    ]


def _item_type_of_page(cls: type) -> str:
    """Describe the type of the items in :paramref:`cls`, a page."""
    result = typing.get_type_hints(cls.__dict__["__init__"])["result"]

    # NOTE (mristin):
    # The result is given as ``Optional[List[T]]``.
    (items,) = [
        argument for argument in typing.get_args(result) if argument is not type(None)
    ]
    (item,) = typing.get_args(items)
    return describe_annotation(item)


def _properties_of(
    schema: Mapping[str, Any], components: Mapping[str, Any]
) -> Mapping[str, Any]:
    """Collect the properties of :paramref:`schema`, also of its ``allOf``."""
    properties: Dict[str, Any] = dict(schema.get("properties", {}))
    for part in schema.get("allOf", []):
        properties.update(_properties_of(_resolve_schema(part, components), components))
    return properties


def _resolve_schema(
    schema: Mapping[str, Any], components: Mapping[str, Any]
) -> Mapping[str, Any]:
    """Resolve the reference :paramref:`schema` to a schema of Part 2, if it is one."""
    if _is_reference_to_part2(schema):
        name = str(schema["$ref"]).split("/")[-1]
        resolved: Mapping[str, Any] = components["schemas"][name]
        return resolved
    return schema


def _is_reference_to_part2(schema: Mapping[str, Any]) -> bool:
    """
    Check that :paramref:`schema` refers to a schema of the Part 2 schemas.

    The entire API collection refers to them by the relative path of the file,
    ``../Part2-API-Schemas/openapi.yaml#/...``, and the Part 2 schemas refer to
    each other locally, ``#/...``.
    """
    reference = str(schema.get("$ref", ""))
    document, _, pointer = reference.partition("#")
    return pointer.startswith("/components/schemas/") and (
        document == "" or document.endswith("Part2-API-Schemas/openapi.yaml")
    )


def return_types_of(
    schema: Mapping[str, Any], components: Mapping[str, Any]
) -> Set[str]:
    """
    Derive the return types which fit the JSON :paramref:`schema` of a response.

    The rules follow how the client gives the payloads:

    * a schema with the name of a class of aas-core3.2 (ignoring the case) is given
      as that class,
    * a string as ``str``,
    * an array as a ``List`` of its items,
    * a paged result as any page class (of aas-core3.2, or
      :py:class:`aas_client3_2.query_results.IdsResult`) whose items fit,
    * ``oneOf`` and ``anyOf`` as any of the alternatives, and
    * everything else, which aas-core3.2 does not model, such as the value-only
      serializations, as the JSON (``JsonObject`` for an object, ``JsonValue``
      otherwise).

    The deliberate deviations of :py:data:`RETURN_TYPE_DEVIATIONS` are added by
    the operation, not here.
    """
    class_names = _class_names()

    def derive(schema: Mapping[str, Any], seen: FrozenSet[str]) -> Set[str]:
        reference = str(schema.get("$ref", ""))
        if reference != "":
            name = reference.rsplit("/", maxsplit=1)[-1]
            result: Set[str] = set()
            if name.lower() in class_names:
                result.add(class_names[name.lower()])
                return result

            if name in seen or not _is_reference_to_part2(schema):
                return result | {"JsonValue"}

            return result | derive(_resolve_schema(schema, components), seen | {name})

        alternatives = list(schema.get("oneOf", [])) + list(schema.get("anyOf", []))
        if len(alternatives) > 0:
            result = set()
            for alternative in alternatives:
                result.update(derive(alternative, seen))

            # NOTE (mristin):
            # Alternatives which aas-core3.2 does not model as a whole are given as
            # the JSON value.
            if not any(
                str(alternative.get("$ref", "")).split("/")[-1].lower() in class_names
                for alternative in alternatives
            ):
                result.add("JsonValue")
            return result

        properties = _properties_of(schema, components)
        if "paging_metadata" in properties:
            items = properties.get("result", {}).get("items", {})
            item_types = derive(items, seen)
            return {
                cls.__name__
                for cls in _page_classes()
                if _item_type_of_page(cls) in item_types
            }

        if schema.get("type") == "string":
            return {"str"}

        if schema.get("type") == "array":
            return {f"List[{item}]" for item in derive(schema.get("items", {}), seen)}

        if schema.get("type") == "object" or len(properties) > 0:
            return {"JsonObject"}

        return {"JsonValue"}

    return derive(schema, frozenset())


def load_operations() -> Dict[str, Operation]:
    """Load the operations of the vendored OpenAPI."""
    with dev_scripts_common.ENTIRE_API_COLLECTION_PATH.open(encoding="utf-8") as fid:
        spec = yaml.safe_load(fid)
    with dev_scripts_common.PART2_API_SCHEMAS_PATH.open(encoding="utf-8") as fid:
        components = yaml.safe_load(fid)["components"]

    def resolve(item: Mapping[str, Any], kind: str) -> Mapping[str, Any]:
        if "$ref" in item:
            resolved: Mapping[str, Any] = components[kind][
                str(item["$ref"]).split("/")[-1]
            ]
            return resolved
        return item

    operations: Dict[str, Operation] = {}
    for path, path_item in spec["paths"].items():
        shared = [resolve(p, "parameters") for p in path_item.get("parameters", [])]

        for method, operation in path_item.items():
            if method not in ("get", "post", "put", "patch", "delete"):
                continue

            parameters: Dict[str, Parameter] = {}
            for parameter in shared + [
                resolve(p, "parameters") for p in operation.get("parameters", [])
            ]:
                parameters[parameter["name"]] = Parameter(
                    name=parameter["name"],
                    location=parameter["in"],
                    base64url="BASE64-URL" in parameter.get("description", "").upper(),
                    schema=parameter.get("schema", {}),
                )

            request_content_types: Optional[Set[str]] = None
            multipart_fields: Set[str] = set()
            if "requestBody" in operation:
                content = resolve(operation["requestBody"], "requestBodies").get(
                    "content", {}
                )
                request_content_types = set(content)
                if "multipart/form-data" in content:
                    multipart_fields = set(
                        content["multipart/form-data"]
                        .get("schema", {})
                        .get("properties", {})
                    )

            response_media_types: Set[str] = set()
            success_schemas: List[Optional[str]] = []
            return_types: Set[str] = set()
            for code, response in operation.get("responses", {}).items():
                content = resolve(response, "responses").get("content") or {}
                response_media_types.update(content)

                if not str(code).startswith("2"):
                    continue

                if len(content) == 0:
                    success_schemas.append(None)
                    # NOTE (mristin):
                    # The handle of an asynchronous operation is given in
                    # ``Location``, without a body.
                    return_types.update({"None", "OperationHandle"})
                elif len(content) > 1 or any(
                    media_type != "application/json" for media_type in content
                ):
                    # NOTE (mristin):
                    # A response in other media types than JSON, or in several, is
                    # streamed, since it can be large, or given as text.
                    if set(content) == {"text/plain"}:
                        success_schemas.append("text")
                        return_types.add("str")
                    else:
                        success_schemas.append("binary")
                        return_types.add("ContextManager[Download]")
                else:
                    schema = content["application/json"].get("schema", {})
                    success_schemas.append(_describe_schema(schema))
                    return_types.update(return_types_of(schema, components))

            operations[operation["operationId"]] = Operation(
                operation_id=operation["operationId"],
                method=method.upper(),
                path=path,
                parameters=parameters,
                request_content_types=request_content_types,
                multipart_fields=multipart_fields,
                response_media_types=response_media_types,
                success_schemas=success_schemas,
                tag=", ".join(operation.get("tags", [])),
                return_types=return_types
                | RETURN_TYPE_DEVIATIONS.get(operation["operationId"], set()),
            )

    return operations


# endregion

# region Checks


#: Origin of ``typing.ContextManager``, as :py:func:`typing.get_origin` gives it
_CONTEXT_MANAGER_ORIGIN: Final[object] = typing.get_origin(ContextManager[int])

#: Names of the generic origins in the descriptions of the annotations
_ORIGIN_NAMES: Final[Mapping[object, str]] = {
    list: "List",
    collections.abc.Sequence: "Sequence",
    collections.abc.Mapping: "Mapping",
    _CONTEXT_MANAGER_ORIGIN: "ContextManager",
}


def describe_annotation(annotation: Any) -> str:
    """
    Describe the return type :paramref:`annotation` briefly, such as ``List[str]``.
    """
    if annotation is type(None) or annotation is None:
        return "None"

    if annotation is aas_types.JsonObject:
        return "JsonObject"

    if annotation is aas_types.JsonValue:
        return "JsonValue"

    origin = typing.get_origin(annotation)
    if origin is not None:
        name = _ORIGIN_NAMES.get(origin, getattr(origin, "__name__", str(origin)))

        type_arguments = typing.get_args(annotation)
        if origin is _CONTEXT_MANAGER_ORIGIN:
            # NOTE (mristin):
            # From Python 3.13 on, ``ContextManager`` has a second type parameter,
            # the return type of ``__exit__``, which defaults to ``bool | None``.
            # We describe only the yielded type so that the description is the
            # same across the Python versions.
            type_arguments = type_arguments[:1]

        arguments = ", ".join(
            describe_annotation(argument) for argument in type_arguments
        )
        return f"{name}[{arguments}]"

    return str(getattr(annotation, "__name__", annotation))


_DATE_TIME_RE: Final[re.Pattern[str]] = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$"
)


def _check_query_value(parameter: Parameter, value: str) -> Optional[str]:
    """Check :paramref:`value` of the query parameter, and give the error if any."""
    if parameter.base64url:
        try:
            decoded = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
            decoded.decode("utf-8")
        except (binascii.Error, UnicodeDecodeError, ValueError):
            return f"expected UTF-8 base64url, but got {value!r}"

        if "=" in value or value != base64.urlsafe_b64encode(decoded).decode(
            "ascii"
        ).rstrip("="):
            return f"expected base64url without padding, but got {value!r}"

        return None

    schema = parameter.schema
    if "enum" in schema and value not in schema["enum"]:
        return f"expected one of {schema['enum']}, but got {value!r}"

    if schema.get("format") == "date-time" and _DATE_TIME_RE.match(value) is None:
        return f"expected a date-time, but got {value!r}"

    if schema.get("type") == "integer" and re.fullmatch(r"-?\d+", value) is None:
        return f"expected an integer, but got {value!r}"

    if schema.get("type") == "boolean" and value not in ("true", "false"):
        return f"expected a boolean, but got {value!r}"

    return None


def _media_types(header: Optional[str]) -> List[str]:
    if header is None:
        return []
    return [
        part.split(";")[0].strip().lower() for part in header.split(",") if part.strip()
    ]


def check(recording: Recording, operations: Mapping[str, Operation]) -> List[str]:
    """Check :paramref:`recording` against :paramref:`operations`, and list errors."""
    implementation = recording.implementation
    errors: List[str] = []

    operation = operations.get(implementation.operation_id)
    if operation is None:
        return [f"The operation {implementation.operation_id} is not in the OpenAPI"]

    if recording.request is None or recording.path_template is None:
        return [recording.error or "No request was recorded"]

    request = recording.request

    # region Method and path

    if request.method != operation.method:
        errors.append(
            f"Expected the method {operation.method}, but got {request.method}"
        )

    if recording.path_template != operation.path:
        errors.append(
            f"Expected the path {operation.path}, but got {recording.path_template}"
        )

    if implementation.path != operation.path or implementation.method != (
        operation.method
    ):
        errors.append(
            f"The docstring states {implementation.method} {implementation.path}, "
            f"but the OpenAPI gives {operation.method} {operation.path}"
        )

    as_given = _PATH_PARAMETERS_AS_GIVEN.get(operation.operation_id, set())
    for name, is_base64url in recording.path_parameters_encoded.items():
        parameter = operation.parameters.get(name)
        if parameter is None:
            continue

        expected = parameter.base64url and name not in as_given
        if expected != is_base64url:
            errors.append(
                f"Expected the path parameter {name} "
                + ("base64url-encoded" if expected else "as it is")
                + ", but got it "
                + ("base64url-encoded" if is_base64url else "as it is")
            )

    # endregion

    # region Query

    query = urllib.parse.urlsplit(request.url).query
    for name, value in urllib.parse.parse_qsl(query, keep_blank_values=True):
        parameter = operation.parameters.get(name)
        if parameter is None or parameter.location != "query":
            errors.append(f"The query parameter {name} is not in the OpenAPI")
            continue

        error = _check_query_value(parameter, value)
        if error is not None:
            errors.append(f"Query parameter {name}: {error}")

    # endregion

    # region Body

    content_type = http.find_header(request.headers, "Content-Type")
    if operation.request_content_types is None:
        if request.body is not None:
            errors.append("The OpenAPI defines no request body, but we sent one")
    elif request.body is None:
        errors.append("The OpenAPI defines a request body, but we sent none")
    else:
        media_type = next(iter(_media_types(content_type)), None)
        if media_type not in operation.request_content_types:
            errors.append(
                f"Expected the Content-Type in "
                f"{sorted(operation.request_content_types)}, but got {content_type!r}"
            )

    # endregion

    # region Accept

    for media_type in _media_types(http.find_header(request.headers, "Accept")):
        if media_type == "*/*":
            continue
        if media_type not in operation.response_media_types:
            errors.append(
                f"Accept gives {media_type}, which is not among the media types "
                f"of the responses {sorted(operation.response_media_types)}"
            )

    # endregion

    # region Return type

    returned = describe_annotation(
        typing.get_type_hints(implementation.function)["return"]
    )
    acceptable = operation.return_types
    if returned not in acceptable:
        errors.append(
            f"Expected the return type in {sorted(acceptable)} for the success "
            f"responses {operation.success_schemas}, but got {returned}"
        )

    # endregion

    return errors


def check_all(
    recordings: Sequence[Recording], operations: Mapping[str, Operation]
) -> List[str]:
    """Check all :paramref:`recordings`, and list the errors with their functions."""
    errors: List[str] = []
    for recording in recordings:
        implementation = recording.implementation
        errors.extend(
            f"{implementation.module}.{implementation.name}: {error}"
            for error in check(recording, operations)
        )

    # NOTE (mristin):
    # All the functions of a module are relative to the same endpoint, or to none.
    prefixes: MutableMapping[str, Set[str]] = collections.defaultdict(set)
    for recording in recordings:
        if recording.request is not None:
            prefixes[recording.implementation.module].add(recording.endpoint_prefix)
    for module, module_prefixes in sorted(prefixes.items()):
        if len(module_prefixes) > 1:
            errors.append(
                f"The functions of the module {module} are relative to different "
                f"endpoints: {sorted(module_prefixes)}"
            )

    # NOTE (mristin):
    # A module implements the operations of whole API groups, so all
    # the operations with the same tag need to be in the same module.
    by_tag: MutableMapping[str, Set[str]] = collections.defaultdict(set)
    for recording in recordings:
        operation = operations.get(recording.implementation.operation_id)
        if operation is not None:
            by_tag[operation.tag].add(recording.implementation.module)
    for tag, modules in sorted(by_tag.items()):
        if len(modules) > 1:
            errors.append(
                f"The operations of the API {tag!r} are implemented in more than one "
                f"module: {sorted(modules)}"
            )

    by_operation: MutableMapping[str, Set[str]] = collections.defaultdict(set)
    for recording in recordings:
        by_operation[recording.implementation.operation_id].add(
            recording.implementation.module
        )
    for operation_id, modules in sorted(by_operation.items()):
        if len(modules) > 1:
            errors.append(
                f"The operation {operation_id} is implemented in more than one "
                f"module: {sorted(modules)}"
            )

    return errors


def missing_operations(
    recordings: Sequence[Recording], operations: Mapping[str, Operation]
) -> List[Operation]:
    """List the operations of the OpenAPI which no function implements."""
    implemented = {recording.implementation.operation_id for recording in recordings}
    return [
        operation
        for operation_id, operation in sorted(operations.items())
        if operation_id not in implemented
    ]


# endregion


def produce_openapi(recordings: Sequence[Recording]) -> Mapping[str, Any]:
    """Produce the OpenAPI of the recorded requests, for manual inspection."""
    paths: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for recording in recordings:
        implementation = recording.implementation
        request = recording.request
        if request is None or recording.path_template is None:
            continue

        operation = paths.setdefault(recording.path_template, {}).setdefault(
            request.method.lower(),
            {"operationId": implementation.operation_id, "x-python-functions": []},
        )
        operation["x-python-functions"].append(
            {
                "name": f"{implementation.module}.{implementation.name}",
                "returns": describe_annotation(
                    typing.get_type_hints(implementation.function)["return"]
                ),
            }
        )

        parameters = [
            {
                "name": name,
                "in": "path",
                "x-encoding": "base64url" if encoded else "as it is",
            }
            for name, encoded in recording.path_parameters_encoded.items()
        ]
        query = urllib.parse.urlsplit(request.url).query
        parameters.extend(
            {"name": name, "in": "query"}
            for name in dict.fromkeys(name for name, _ in urllib.parse.parse_qsl(query))
        )
        operation["parameters"] = parameters

        content_type = http.find_header(request.headers, "Content-Type")
        if request.body is not None:
            operation["requestBody"] = {
                "content": {(_media_types(content_type) or ["unknown"])[0]: {}}
            }

        accept = _media_types(http.find_header(request.headers, "Accept"))
        operation["x-accept"] = accept

    return {
        "openapi": "3.0.3",
        "info": {
            "title": "Produced from the requests of aas-client3.2",
            "version": aas_client3_2.__version__,
        },
        "paths": {path: paths[path] for path in sorted(paths)},
    }


def main() -> int:
    """Execute the main routine."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        help="If set, write the produced OpenAPI to this file",
        type=pathlib.Path,
    )
    args = parser.parse_args()

    operations = load_operations()
    recordings = record_all()

    if args.output is not None:
        with args.output.open("wt", encoding="utf-8") as fid:
            yaml.safe_dump(produce_openapi(recordings), fid, sort_keys=False)
        print(f"Wrote the produced OpenAPI to {args.output}")

    missing = missing_operations(recordings, operations)
    print(f"{len(missing)} operation(s) of the OpenAPI are not implemented:")
    for operation in missing:
        print(f"  {operation.operation_id}: {operation.method} {operation.path}")

    errors = check_all(recordings, operations)
    if errors:
        print(
            f"{len(errors)} error(s) in {len(recordings)} function(s):", file=sys.stderr
        )
        for error in errors:
            print(f"  {error}", file=sys.stderr)
        return 1

    print(
        f"The requests of all the {len(recordings)} functions agree with the OpenAPI."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
