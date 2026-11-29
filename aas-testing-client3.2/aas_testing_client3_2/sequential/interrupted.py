# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Drop the connection in the middle of a request, and check that nothing is stored in
part.

Part 2 states that the server is always consistent after each operation. A request
whose connection drops in the middle of the body is not complete, so the server
must keep the resource exactly as it was. Only if the whole body arrived, and
merely the response got lost, may the server store the new resource, and then it
must store it completely. A mix of the old and the new resource, or a truncated
attachment, is never conformant. This checks the atomicity under a failure of
the client, which no test of complete requests reaches.

Each function builds the same request as the client, sends the first part of its
body, as given by the argument ``fraction``, over a connection of its own, and drops
it (see
:py:mod:`aas_testing_client3_2._interruption`). The connection bypasses the transport
of the server, so pass the headers which the transport would add, such as
``Authorization``, in the argument ``headers``. Afterwards, the postconditions read
the resource through the transport, and check that it is either the old or the new
one.

As the rest of :py:mod:`aas_testing_client3_2.sequential`, the functions hold only if
nobody else changes the resource meanwhile.

The functions cover the operations with large bodies: the identifiables, the
submodel elements, and the uploads of the attachments and the packages.
"""

from typing import Callable, Final, Mapping, Optional

import aas_core3_2.types as aas_types
import icontract

from aas_client3_2 import aas_repository as _aas_repository
from aas_client3_2 import aasx_file_server as _aasx_file_server
from aas_client3_2 import concept_description_repository as _cd_repository
from aas_client3_2 import http
from aas_client3_2 import submodel_repository as _submodel_repository

from aas_testing_client3_2 import _interruption
from aas_testing_client3_2 import _snapshots


def _stored_submodel(
    server: http.Server, submodel_identifier: str
) -> Callable[[], aas_types.Submodel]:
    return lambda: _submodel_repository.get_submodel_by_id(
        server, submodel_identifier, extent=aas_types.Extent.WITH_BLOB_VALUE
    )


def _stored_shell(
    server: http.Server, aas_identifier: str
) -> Callable[[], aas_types.AssetAdministrationShell]:
    return lambda: _aas_repository.get_asset_administration_shell_by_id(
        server, aas_identifier
    )


def _stored_concept_description(
    server: http.Server, cd_identifier: str
) -> Callable[[], aas_types.ConceptDescription]:
    return lambda: _cd_repository.get_concept_description_by_id(server, cd_identifier)


def _stored_file(
    server: http.Server, submodel_identifier: str, id_short_path: str
) -> Callable[[], bytes]:
    return lambda: _snapshots.downloaded(
        _submodel_repository.get_file_by_path(
            server, submodel_identifier, id_short_path
        )
    )


def _stored_thumbnail(server: http.Server, aas_identifier: str) -> Callable[[], bytes]:
    return lambda: _snapshots.downloaded(
        _aas_repository.get_thumbnail(server, aas_identifier)
    )


def _stored_package(server: http.Server, package_id: str) -> Callable[[], bytes]:
    return lambda: _snapshots.downloaded(
        _aasx_file_server.get_aasx_by_package_id(server, package_id)
    )


def old_or_new(
    before: _snapshots.State[aas_types.Class],
    after: _snapshots.State[aas_types.Class],
    new: Optional[aas_types.Class],
) -> bool:
    """
    Check that :paramref:`after` is :paramref:`before`, or completely :paramref:`new`.
    """
    return _snapshots.same_state(before, after) or _snapshots.same(new, after.value)


def old_or_new_bytes(
    before: _snapshots.State[bytes], after: _snapshots.State[bytes], new: bytes
) -> bool:
    """
    Check that the content :paramref:`after` is :paramref:`before`, or all of
    :paramref:`new`.
    """
    return after.value == before.value or after.value == new


_FRACTION_IN_RANGE: Final[icontract.require] = icontract.require(
    lambda fraction: 0.0 <= fraction <= 1.0, "The fraction of the body is in [0, 1]"
)

_MESSAGE: Final[str] = (
    "After the connection dropped in the middle of the request, the server stores "
    "either the old or the complete new resource, never a part of the new one"
)


# fmt: off
@_FRACTION_IN_RANGE
@icontract.snapshot(
    lambda server, submodel:
    _snapshots.read(_stored_submodel(server, submodel.id)),
    name="before",
)
@icontract.snapshot(
    lambda server, submodel:
    _snapshots.Later(_stored_submodel(server, submodel.id)),
    name="after",
)
@icontract.ensure(
    lambda OLD, submodel: old_or_new(OLD.before, OLD.after.state, submodel),
    _MESSAGE,
)
# fmt: on
def post_submodel(
    server: http.Server,
    submodel: aas_types.Submodel,
    *,
    fraction: float = 0.5,
    headers: Optional[Mapping[str, str]] = None,
) -> None:
    """
    Drop the connection while posting the submodel, and check what is stored.

    :param server: where to send the request
    :param submodel: submodel to be posted
    :param fraction: part of the body which is sent before the connection drops
    :param headers: headers which the transport of :paramref:`server` would add
    """
    _interruption.send_cut(
        _submodel_repository._build_post_submodel(server.base_url, submodel),
        fraction,
        headers,
    )


# fmt: off
@_FRACTION_IN_RANGE
@icontract.snapshot(
    lambda server, submodel_identifier:
    _snapshots.read(_stored_submodel(server, submodel_identifier)),
    name="before",
)
@icontract.snapshot(
    lambda server, submodel_identifier:
    _snapshots.Later(_stored_submodel(server, submodel_identifier)),
    name="after",
)
@icontract.ensure(
    lambda OLD, submodel: old_or_new(OLD.before, OLD.after.state, submodel),
    _MESSAGE,
)
# fmt: on
def put_submodel_by_id(
    server: http.Server,
    submodel_identifier: str,
    submodel: aas_types.Submodel,
    *,
    fraction: float = 0.5,
    headers: Optional[Mapping[str, str]] = None,
) -> None:
    """
    Drop the connection while putting the submodel, and check what is stored.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param submodel: submodel to be put
    :param fraction: part of the body which is sent before the connection drops
    :param headers: headers which the transport of :paramref:`server` would add
    """
    _interruption.send_cut(
        _submodel_repository._build_put_submodel_by_id(
            server.base_url, submodel_identifier, submodel
        ),
        fraction,
        headers,
    )


# fmt: off
@_FRACTION_IN_RANGE
@icontract.snapshot(
    lambda server, submodel_identifier:
    _snapshots.read(_stored_submodel(server, submodel_identifier)),
    name="before",
)
@icontract.snapshot(
    lambda server, submodel_identifier:
    _snapshots.Later(_stored_submodel(server, submodel_identifier)),
    name="after",
)
@icontract.ensure(
    lambda OLD, id_short_path, submodel_element: old_or_new(
        OLD.before,
        OLD.after.state,
        _snapshots.with_element(OLD.before.value, id_short_path, submodel_element),
    ),
    _MESSAGE,
)
# fmt: on
def put_submodel_element_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
    *,
    fraction: float = 0.5,
    headers: Optional[Mapping[str, str]] = None,
) -> None:
    """
    Drop the connection while putting the element, and check the submodel.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the element
    :param submodel_element: element to be put
    :param fraction: part of the body which is sent before the connection drops
    :param headers: headers which the transport of :paramref:`server` would add
    """
    _interruption.send_cut(
        _submodel_repository._build_put_submodel_element_by_path(
            server.base_url, submodel_identifier, id_short_path, submodel_element
        ),
        fraction,
        headers,
    )


# fmt: off
@_FRACTION_IN_RANGE
@icontract.snapshot(
    lambda server, submodel_identifier, id_short_path:
    _snapshots.read(_stored_file(server, submodel_identifier, id_short_path)),
    name="before",
)
@icontract.snapshot(
    lambda server, submodel_identifier, id_short_path:
    _snapshots.Later(_stored_file(server, submodel_identifier, id_short_path)),
    name="after",
)
@icontract.ensure(
    lambda OLD, content: old_or_new_bytes(OLD.before, OLD.after.state, content),
    _MESSAGE,
)
# fmt: on
def put_file_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    content: bytes,
    *,
    file_name: Optional[str] = None,
    content_type: Optional[str] = None,
    fraction: float = 0.5,
    headers: Optional[Mapping[str, str]] = None,
) -> None:
    """
    Drop the connection while uploading the attachment, and check what is stored.

    The content is given as bytes, so that it can be compared afterwards.

    :param server: where to send the request
    :param submodel_identifier: identifier of the submodel
    :param id_short_path: ID-short path of the file element
    :param content: content of the attachment
    :param file_name: if set, the name of the file
    :param content_type: if set, the content type of the file
    :param fraction: part of the body which is sent before the connection drops
    :param headers: headers which the transport of :paramref:`server` would add
    """
    _interruption.send_cut(
        _submodel_repository._build_put_file_by_path(
            server.base_url,
            submodel_identifier,
            id_short_path,
            content,
            file_name=file_name,
            content_type=content_type,
        ),
        fraction,
        headers,
    )


# fmt: off
@_FRACTION_IN_RANGE
@icontract.snapshot(
    lambda server, aas_identifier:
    _snapshots.read(_stored_shell(server, aas_identifier)),
    name="before",
)
@icontract.snapshot(
    lambda server, aas_identifier:
    _snapshots.Later(_stored_shell(server, aas_identifier)),
    name="after",
)
@icontract.ensure(
    lambda OLD, asset_administration_shell:
    old_or_new(OLD.before, OLD.after.state, asset_administration_shell),
    _MESSAGE,
)
# fmt: on
def put_asset_administration_shell_by_id(
    server: http.Server,
    aas_identifier: str,
    asset_administration_shell: aas_types.AssetAdministrationShell,
    *,
    fraction: float = 0.5,
    headers: Optional[Mapping[str, str]] = None,
) -> None:
    """
    Drop the connection while putting the shell, and check what is stored.

    :param server: where to send the request
    :param aas_identifier: identifier of the shell
    :param asset_administration_shell: shell to be put
    :param fraction: part of the body which is sent before the connection drops
    :param headers: headers which the transport of :paramref:`server` would add
    """
    _interruption.send_cut(
        _aas_repository._build_put_asset_administration_shell_by_id(
            server.base_url, aas_identifier, asset_administration_shell
        ),
        fraction,
        headers,
    )


# fmt: off
@_FRACTION_IN_RANGE
@icontract.snapshot(
    lambda server, aas_identifier:
    _snapshots.read(_stored_thumbnail(server, aas_identifier)),
    name="before",
)
@icontract.snapshot(
    lambda server, aas_identifier:
    _snapshots.Later(_stored_thumbnail(server, aas_identifier)),
    name="after",
)
@icontract.ensure(
    lambda OLD, content: old_or_new_bytes(OLD.before, OLD.after.state, content),
    _MESSAGE,
)
# fmt: on
def put_thumbnail(
    server: http.Server,
    aas_identifier: str,
    content: bytes,
    *,
    file_name: Optional[str] = None,
    content_type: Optional[str] = None,
    fraction: float = 0.5,
    headers: Optional[Mapping[str, str]] = None,
) -> None:
    """
    Drop the connection while uploading the thumbnail, and check what is stored.

    :param server: where to send the request
    :param aas_identifier: identifier of the shell
    :param content: content of the thumbnail
    :param file_name: if set, the name of the file
    :param content_type: if set, the content type of the file
    :param fraction: part of the body which is sent before the connection drops
    :param headers: headers which the transport of :paramref:`server` would add
    """
    _interruption.send_cut(
        _aas_repository._build_put_thumbnail(
            server.base_url,
            aas_identifier,
            content,
            file_name=file_name,
            content_type=content_type,
        ),
        fraction,
        headers,
    )


# fmt: off
@_FRACTION_IN_RANGE
@icontract.snapshot(
    lambda server, cd_identifier:
    _snapshots.read(_stored_concept_description(server, cd_identifier)),
    name="before",
)
@icontract.snapshot(
    lambda server, cd_identifier:
    _snapshots.Later(_stored_concept_description(server, cd_identifier)),
    name="after",
)
@icontract.ensure(
    lambda OLD, concept_description:
    old_or_new(OLD.before, OLD.after.state, concept_description),
    _MESSAGE,
)
# fmt: on
def put_concept_description_by_id(
    server: http.Server,
    cd_identifier: str,
    concept_description: aas_types.ConceptDescription,
    *,
    fraction: float = 0.5,
    headers: Optional[Mapping[str, str]] = None,
) -> None:
    """
    Drop the connection while putting the concept description, and check what is stored.

    :param server: where to send the request
    :param cd_identifier: identifier of the concept description
    :param concept_description: concept description to be put
    :param fraction: part of the body which is sent before the connection drops
    :param headers: headers which the transport of :paramref:`server` would add
    """
    _interruption.send_cut(
        _cd_repository._build_put_concept_description_by_id(
            server.base_url, cd_identifier, concept_description
        ),
        fraction,
        headers,
    )


# fmt: off
@_FRACTION_IN_RANGE
@icontract.snapshot(
    lambda server, package_id:
    _snapshots.read(_stored_package(server, package_id)),
    name="before",
)
@icontract.snapshot(
    lambda server, package_id:
    _snapshots.Later(_stored_package(server, package_id)),
    name="after",
)
@icontract.ensure(
    lambda OLD, file: old_or_new_bytes(OLD.before, OLD.after.state, file),
    _MESSAGE,
)
# fmt: on
def put_aasx_by_package_id(
    server: http.Server,
    package_id: str,
    file: bytes,
    *,
    file_name: Optional[str] = None,
    fraction: float = 0.5,
    headers: Optional[Mapping[str, str]] = None,
) -> None:
    """
    Drop the connection while uploading the package, and check what is stored.

    :param server: where to send the request
    :param package_id: identifier of the package
    :param file: content of the package
    :param file_name: if set, the name of the file of the package
    :param fraction: part of the body which is sent before the connection drops
    :param headers: headers which the transport of :paramref:`server` would add
    """
    _interruption.send_cut(
        _aasx_file_server._build_put_aasx_by_package_id(
            server.base_url, package_id, file, file_name=file_name
        ),
        fraction,
        headers,
    )
