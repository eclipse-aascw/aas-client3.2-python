# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the AAS API one call after another.

This module mirrors :py:mod:`aas_testing_client3_2.aas`, and checks the effect of
the operations which change the server (see :py:mod:`aas_testing_client3_2.sequential`).
The operations which only read are the same as there.
"""

from typing import IO, Callable, Optional, Union

import aas_core3_2.types as aas_types
import icontract

from aas_client3_2 import aas as _client
from aas_client3_2 import http

from aas_testing_client3_2 import _progress
from aas_testing_client3_2 import _snapshots
from aas_testing_client3_2 import aas as _base


def _stored_shell(
    server: http.Server,
) -> Callable[[], aas_types.AssetAdministrationShell]:
    """Give the function which reads the shell as stored by the server."""
    return lambda: _client.get_asset_administration_shell(server)


def _stored_thumbnail(server: http.Server) -> Callable[[], bytes]:
    """Give the function which reads the content of the thumbnail."""
    return lambda: _snapshots.downloaded(_client.get_thumbnail(server))


def _stored_submodel(
    server: http.Server, submodel_identifier: str
) -> Callable[[], aas_types.Submodel]:
    """
    Give the function which reads the submodel as stored by the server.

    We read the values of the blobs as well, so that we can compare the stored
    submodel with the one which was sent.
    """
    return lambda: _client.get_submodel_by_id(
        server, submodel_identifier, extent=aas_types.Extent.WITH_BLOB_VALUE
    )


def _stored_file(
    server: http.Server, submodel_identifier: str, id_short_path: str
) -> Callable[[], bytes]:
    """Give the function which reads the content of the file element."""
    return lambda: _snapshots.downloaded(
        _client.get_file_by_path(server, submodel_identifier, id_short_path)
    )


def _only_the_thumbnail_changed(
    before: Optional[aas_types.AssetAdministrationShell],
    after: Optional[aas_types.AssetAdministrationShell],
) -> bool:
    """
    Check that the shell changed at most in the default thumbnail.

    Part 2 does not say whether the server updates ``defaultThumbnail`` of the asset
    information when the thumbnail is uploaded or deleted, so it may change.
    """
    return (
        before is not None
        and after is not None
        and _snapshots.same_except(before, after, ["asset_information"])
        and _snapshots.same_except(
            before.asset_information, after.asset_information, ["default_thumbnail"]
        )
    )


# region Operations which only read

get_asset_administration_shell = _base.get_asset_administration_shell
get_asset_administration_shell_reference = (
    _base.get_asset_administration_shell_reference
)
get_asset_information = _base.get_asset_information
get_thumbnail = _base.get_thumbnail
get_all_submodel_references = _base.get_all_submodel_references
get_submodel_by_id = _base.get_submodel_by_id
get_submodel_by_id_metadata = _base.get_submodel_by_id_metadata
get_submodel_by_id_value_only = _base.get_submodel_by_id_value_only
get_submodel_by_id_reference = _base.get_submodel_by_id_reference
get_submodel_by_id_path = _base.get_submodel_by_id_path
get_all_submodel_elements = _base.get_all_submodel_elements
get_all_submodel_elements_metadata = _base.get_all_submodel_elements_metadata
get_all_submodel_elements_value_only = _base.get_all_submodel_elements_value_only
get_all_submodel_elements_reference = _base.get_all_submodel_elements_reference
get_all_submodel_elements_path = _base.get_all_submodel_elements_path
get_submodel_element_by_path = _base.get_submodel_element_by_path
get_submodel_element_by_path_metadata = _base.get_submodel_element_by_path_metadata
get_submodel_element_by_path_value_only = _base.get_submodel_element_by_path_value_only
get_submodel_element_by_path_reference = _base.get_submodel_element_by_path_reference
get_submodel_element_by_path_path = _base.get_submodel_element_by_path_path
get_file_by_path = _base.get_file_by_path

# NOTE (mristin):
# The invocations do not change the stored submodel, and what an operation does
# beyond it is up to the operation. We only check that the progress of
# the asynchronous invocations moves forward (see _progress).
invoke_operation_sync = _base.invoke_operation_sync
invoke_operation_sync_value_only = _base.invoke_operation_sync_value_only
invoke_operation_async = _base.invoke_operation_async
invoke_operation_async_value_only = _base.invoke_operation_async_value_only
get_operation_async_status = _progress.tracked(
    "operation", _progress.of_operation_result
)(_base.get_operation_async_status)
get_operation_async_result = _progress.tracked(
    "operation", _progress.of_operation_result
)(_base.get_operation_async_result)
get_operation_async_result_value_only = _progress.tracked(
    "operation", _progress.of_operation_result
)(_base.get_operation_async_result_value_only)

# endregion

# region Shell


# fmt: off
@icontract.snapshot(
    lambda server: _snapshots.read(_stored_shell(server)), name="before"
)
@icontract.snapshot(
    lambda server: _snapshots.Later(_stored_shell(server)), name="after"
)
@icontract.ensure(
    lambda OLD, result: (result.status_code == 201) == (not OLD.before.exists),
    "The server responds with 201 if it created the shell, "
    "and with 204 if it replaced it",
)
@icontract.ensure(
    lambda OLD, asset_administration_shell:
    _snapshots.same(asset_administration_shell, OLD.after.value),
    "The server stores the shell as sent",
)
# fmt: on
def _put_asset_administration_shell(
    server: http.Server, asset_administration_shell: aas_types.AssetAdministrationShell
) -> _snapshots.Outcome[None]:
    return _snapshots.call(
        server,
        lambda recorded: _base.put_asset_administration_shell(
            recorded, asset_administration_shell
        ),
    )


@_snapshots.unchanged_if_rejected(lambda server: _stored_shell(server))
def put_asset_administration_shell(
    server: http.Server, asset_administration_shell: aas_types.AssetAdministrationShell
) -> None:
    """
    Replace the shell, and check that the server stores it.

    See :py:func:`aas_testing_client3_2.aas.put_asset_administration_shell`.
    """
    _put_asset_administration_shell(server, asset_administration_shell)


# fmt: off
@_snapshots.unchanged_if_rejected(lambda server: _stored_shell(server))
@icontract.snapshot(
    lambda server: _snapshots.read(_stored_shell(server)), name="before"
)
@icontract.snapshot(
    lambda server: _snapshots.Later(_stored_shell(server)), name="after"
)
@icontract.ensure(
    lambda OLD, asset_information:
    OLD.after.value is not None
    and _snapshots.same(asset_information, OLD.after.value.asset_information)
    and _snapshots.same_except(
        OLD.before.value, OLD.after.value, ["asset_information"]
    ),
    "The server replaces the asset information, and leaves the rest of the shell "
    "as it was",
)
# fmt: on
def put_asset_information(
    server: http.Server, asset_information: aas_types.AssetInformation
) -> None:
    """
    Replace the asset information, and check that nothing else changes.

    See :py:func:`aas_testing_client3_2.aas.put_asset_information`.
    """
    _base.put_asset_information(server, asset_information)


# fmt: off
@_snapshots.unchanged_if_rejected(lambda server: _stored_shell(server))
@icontract.snapshot(
    lambda server: _snapshots.read(_stored_shell(server)), name="before"
)
@icontract.snapshot(
    lambda server: _snapshots.Later(_stored_shell(server)), name="after"
)
@icontract.ensure(
    lambda OLD, submodel_reference: _snapshots.reference_added(
        OLD.before.value, OLD.after.value, submodel_reference
    ),
    "The server adds the reference, and leaves the rest of the shell as it was",
)
# fmt: on
def post_submodel_reference(
    server: http.Server, submodel_reference: aas_types.Reference
) -> aas_types.Reference:
    """
    Add a reference to a submodel, and check that nothing else changes.

    See :py:func:`aas_testing_client3_2.aas.post_submodel_reference`.
    """
    return _base.post_submodel_reference(server, submodel_reference)


# fmt: off
@_snapshots.unchanged_if_rejected(lambda server: _stored_shell(server))
@icontract.snapshot(
    lambda server: _snapshots.read(_stored_shell(server)), name="before"
)
@icontract.snapshot(
    lambda server: _snapshots.Later(_stored_shell(server)), name="after"
)
@icontract.ensure(
    lambda OLD, submodel_identifier: _snapshots.reference_removed(
        OLD.before.value, OLD.after.value, submodel_identifier
    ),
    "The server removes the references to the submodel, and leaves the rest of "
    "the shell as it was",
)
# fmt: on
def delete_submodel_reference(server: http.Server, submodel_identifier: str) -> None:
    """
    Delete the reference to a submodel, and check that nothing else changes.

    See :py:func:`aas_testing_client3_2.aas.delete_submodel_reference`.
    """
    _base.delete_submodel_reference(server, submodel_identifier)


# fmt: off
@_snapshots.unchanged_if_rejected(lambda server: _stored_shell(server))
@icontract.snapshot(
    lambda server: _snapshots.read(_stored_shell(server)), name="before"
)
@icontract.snapshot(
    lambda server: _snapshots.Later(_stored_shell(server)), name="after"
)
@icontract.snapshot(
    lambda server: _snapshots.Later(_stored_thumbnail(server)), name="thumbnail"
)
@icontract.ensure(
    lambda OLD: _only_the_thumbnail_changed(OLD.before.value, OLD.after.value),
    "The upload changes at most the default thumbnail of the shell",
)
@icontract.ensure(
    lambda OLD, content: _snapshots.uploaded_content(content, OLD.thumbnail),
    "The server gives back the uploaded thumbnail",
)
# fmt: on
def put_thumbnail(
    server: http.Server,
    content: Union[bytes, IO[bytes]],
    *,
    file_name: Optional[str] = None,
    content_type: Optional[str] = None,
) -> None:
    """
    Upload the thumbnail, and check that the server gives it back.

    See :py:func:`aas_testing_client3_2.aas.put_thumbnail`.
    """
    _base.put_thumbnail(server, content, file_name=file_name, content_type=content_type)


# fmt: off
@_snapshots.unchanged_if_rejected(lambda server: _stored_shell(server))
@icontract.snapshot(
    lambda server: _snapshots.read(_stored_shell(server)), name="before"
)
@icontract.snapshot(
    lambda server: _snapshots.Later(_stored_shell(server)), name="after"
)
@icontract.snapshot(
    lambda server: _snapshots.Later(_stored_thumbnail(server)), name="thumbnail"
)
@icontract.ensure(
    lambda OLD: _only_the_thumbnail_changed(OLD.before.value, OLD.after.value),
    "The deletion changes at most the default thumbnail of the shell",
)
@icontract.ensure(
    lambda OLD: not OLD.thumbnail.state.exists, "The deleted thumbnail is gone"
)
# fmt: on
def delete_thumbnail(server: http.Server) -> None:
    """
    Delete the thumbnail, and check that it is gone.

    See :py:func:`aas_testing_client3_2.aas.delete_thumbnail`.
    """
    _base.delete_thumbnail(server)


# endregion

# region Submodels


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server, submodel_identifier: _stored_submodel(server, submodel_identifier)
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.Later(
        _stored_submodel(server, submodel_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD, submodel: _snapshots.same(submodel, OLD.after.value),
    "The server stores the submodel as sent",
)
# fmt: on
def put_submodel_by_id(
    server: http.Server, submodel_identifier: str, submodel: aas_types.Submodel
) -> None:
    """
    Replace the submodel, and check that the server stores it.

    The OpenAPI gives only 204 to this operation, so we do not check whether
    the server created the submodel.

    See :py:func:`aas_testing_client3_2.aas.put_submodel_by_id`.
    """
    _base.put_submodel_by_id(server, submodel_identifier, submodel)


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server, submodel_identifier: _stored_submodel(server, submodel_identifier)
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.read(
        _stored_submodel(server, submodel_identifier)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.Later(
        _stored_submodel(server, submodel_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD: OLD.before.exists,
    "Part 2 updates an existing submodel with a patch, it does not create one",
)
@icontract.ensure(
    lambda OLD: OLD.after.state.exists, "The patched submodel still exists"
)
# fmt: on
def patch_submodel_by_id(
    server: http.Server, submodel_identifier: str, submodel: aas_types.Submodel
) -> None:
    """
    Update the existing submodel, and check that it still exists.

    Part 2 does not say how a patch merges with the stored submodel, so we check
    nothing more.

    See :py:func:`aas_testing_client3_2.aas.patch_submodel_by_id`.
    """
    _base.patch_submodel_by_id(server, submodel_identifier, submodel)


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server, submodel_identifier: _stored_submodel(server, submodel_identifier)
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.Later(
        _stored_submodel(server, submodel_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD: not OLD.after.state.exists, "The deleted submodel is gone"
)
# fmt: on
def delete_submodel_by_id(server: http.Server, submodel_identifier: str) -> None:
    """
    Delete the submodel, and check that it is gone.

    Part 2 does not say whether the reference of the shell to the submodel goes
    as well, so we do not check it.

    See :py:func:`aas_testing_client3_2.aas.delete_submodel_by_id`.
    """
    _base.delete_submodel_by_id(server, submodel_identifier)


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server, submodel_identifier: _stored_submodel(server, submodel_identifier)
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.read(
        _stored_submodel(server, submodel_identifier)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.Later(
        _stored_submodel(server, submodel_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD: _snapshots.metadata_patched(
        OLD.before.value, OLD.after.value, None
    ),
    "The patch of the metadata leaves the submodel elements as they were",
)
# fmt: on
def patch_submode_by_id_metadata(
    server: http.Server,
    submodel_identifier: str,
    submodel_metadata: aas_types.SubmodelMetadata,
) -> None:
    """
    Update the metadata of the submodel, and check that the elements stay.

    See :py:func:`aas_testing_client3_2.aas.patch_submode_by_id_metadata`.
    """
    _base.patch_submode_by_id_metadata(server, submodel_identifier, submodel_metadata)


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server, submodel_identifier: _stored_submodel(server, submodel_identifier)
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.read(
        _stored_submodel(server, submodel_identifier)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.Later(
        _stored_submodel(server, submodel_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD: _snapshots.values_patched(OLD.before.value, OLD.after.value, None),
    "The patch of the values changes nothing but the values",
)
@icontract.ensure(
    lambda OLD, submodel: _snapshots.values_stored(submodel, OLD.after.value, None),
    "The normal view of the submodel gives back the values which were patched",
)
# fmt: on
def patch_submodel_by_id_value_only(
    server: http.Server, submodel_identifier: str, submodel: aas_types.Submodel
) -> None:
    """
    Update the values of the submodel, and check that they are stored, and nothing else.

    The submodel read back in the normal view must give the values which were sent.

    See :py:func:`aas_testing_client3_2.aas.patch_submodel_by_id_value_only`.
    """
    _base.patch_submodel_by_id_value_only(server, submodel_identifier, submodel)


# endregion

# region Submodel elements


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server, submodel_identifier: _stored_submodel(server, submodel_identifier)
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.read(
        _stored_submodel(server, submodel_identifier)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.Later(
        _stored_submodel(server, submodel_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD, submodel_element: _snapshots.added(
        OLD.before.value,
        OLD.after.value,
        None,
        submodel_element,
    ),
    "The server adds the element, and leaves the rest of the submodel as it was",
)
# fmt: on
def post_submodel_element(
    server: http.Server,
    submodel_identifier: str,
    submodel_element: aas_types.SubmodelElement,
) -> aas_types.SubmodelElement:
    """
    Add a new top-level submodel element, and check that nothing else changes.

    See :py:func:`aas_testing_client3_2.aas.post_submodel_element`.
    """
    return _base.post_submodel_element(server, submodel_identifier, submodel_element)


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server, submodel_identifier: _stored_submodel(server, submodel_identifier)
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.read(
        _stored_submodel(server, submodel_identifier)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.Later(
        _stored_submodel(server, submodel_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD, id_short_path, submodel_element:
    _snapshots.added(
        OLD.before.value,
        OLD.after.value,
        id_short_path,
        submodel_element,
    ),
    "The server adds the element to its parent, and leaves the rest of the submodel "
    "as it was",
)
# fmt: on
def post_submodel_element_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> aas_types.SubmodelElement:
    """
    Add a new child to the element at the path, and check that nothing else changes.

    See :py:func:`aas_testing_client3_2.aas.post_submodel_element_by_path`.
    """
    return _base.post_submodel_element_by_path(
        server, submodel_identifier, id_short_path, submodel_element
    )


# fmt: off
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.read(
        _stored_submodel(server, submodel_identifier)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.Later(
        _stored_submodel(server, submodel_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD, id_short_path, result:
    (result.status_code == 201)
    == (_snapshots.find(OLD.before.value, id_short_path) is None),
    "The server responds with 201 if it created the element, "
    "and with 204 if it replaced it",
)
@icontract.ensure(
    lambda OLD, id_short_path, submodel_element:
    _snapshots.same(
        _snapshots.with_element(OLD.before.value, id_short_path, submodel_element),
        OLD.after.value,
    ),
    "The server stores the element as sent, and leaves the rest of the submodel "
    "as it was",
)
# fmt: on
def _put_submodel_element_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> _snapshots.Outcome[None]:
    return _snapshots.call(
        server,
        lambda recorded: _base.put_submodel_element_by_path(
            recorded, submodel_identifier, id_short_path, submodel_element
        ),
    )


@_snapshots.unchanged_if_rejected(
    lambda server, submodel_identifier: _stored_submodel(server, submodel_identifier)
)
def put_submodel_element_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> None:
    """
    Create or replace the element at the path, and check that nothing else changes.

    See :py:func:`aas_testing_client3_2.aas.put_submodel_element_by_path`.
    """
    _put_submodel_element_by_path(
        server, submodel_identifier, id_short_path, submodel_element
    )


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server, submodel_identifier: _stored_submodel(server, submodel_identifier)
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.read(
        _stored_submodel(server, submodel_identifier)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.Later(
        _stored_submodel(server, submodel_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD, id_short_path:
    _snapshots.changed_only_at(
        OLD.before.value, OLD.after.value, id_short_path
    ),
    "The patch changes only the element at the path",
)
# fmt: on
def patch_submodel_element_value_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
    *,
    level: Optional[aas_types.Level] = None,
) -> None:
    """
    Update the element at the path, and check that nothing else changes.

    Part 2 does not say how a patch merges with the stored element, so we check
    only that the rest of the submodel stays as it was.

    See :py:func:`aas_testing_client3_2.aas.patch_submodel_element_value_by_path`.
    """
    _base.patch_submodel_element_value_by_path(
        server, submodel_identifier, id_short_path, submodel_element, level=level
    )


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server, submodel_identifier: _stored_submodel(server, submodel_identifier)
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.read(
        _stored_submodel(server, submodel_identifier)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.Later(
        _stored_submodel(server, submodel_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD, id_short_path:
    _snapshots.same(
        _snapshots.without(OLD.before.value, id_short_path),
        OLD.after.value,
    ),
    "The server removes the element, and leaves the rest of the submodel as it was",
)
# fmt: on
def delete_submodel_element_by_path(
    server: http.Server, submodel_identifier: str, id_short_path: str
) -> None:
    """
    Delete the element at the path, and check that nothing else changes.

    See :py:func:`aas_testing_client3_2.aas.delete_submodel_element_by_path`.
    """
    _base.delete_submodel_element_by_path(server, submodel_identifier, id_short_path)


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server, submodel_identifier: _stored_submodel(server, submodel_identifier)
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.read(
        _stored_submodel(server, submodel_identifier)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.Later(
        _stored_submodel(server, submodel_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD, id_short_path:
    _snapshots.metadata_patched(
        OLD.before.value, OLD.after.value, id_short_path
    ),
    "The patch of the metadata leaves the value and the children of the element, "
    "and the rest of the submodel, as they were",
)
# fmt: on
def patch_submodel_element_value_by_path_metadata(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element_metadata: aas_types.SubmodelElementMetadata,
    *,
    level: Optional[aas_types.Level] = None,
) -> None:
    """
    Update the metadata of the element at the path, and check that nothing else changes.

    See :py:func:`aas_testing_client3_2.aas.patch_submodel_element_value_by_path_metadata`.
    """
    _base.patch_submodel_element_value_by_path_metadata(
        server,
        submodel_identifier,
        id_short_path,
        submodel_element_metadata,
        level=level,
    )


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server, submodel_identifier: _stored_submodel(server, submodel_identifier)
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.read(
        _stored_submodel(server, submodel_identifier)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.Later(
        _stored_submodel(server, submodel_identifier)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD, id_short_path:
    _snapshots.values_patched(
        OLD.before.value, OLD.after.value, id_short_path
    ),
    "The patch of the values changes nothing but the values of the element",
)
@icontract.ensure(
    lambda OLD, id_short_path, submodel_element:
    _snapshots.values_stored(submodel_element, OLD.after.value, id_short_path),
    "The normal view of the element gives back the values which were patched",
)
# fmt: on
def patch_submodel_element_value_by_path_value_only(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
    *,
    level: Optional[aas_types.Level] = None,
) -> None:
    """
    Update the values of the element, and check that they are stored, and nothing else.

    The element read back in the normal view must give the values which were sent.

    See :py:func:`aas_testing_client3_2.aas.patch_submodel_element_value_by_path_value_only`.
    """
    _base.patch_submodel_element_value_by_path_value_only(
        server, submodel_identifier, id_short_path, submodel_element, level=level
    )


# endregion

# region Attachments


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server, submodel_identifier: _stored_submodel(server, submodel_identifier)
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.read(
        _stored_submodel(server, submodel_identifier)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.Later(
        _stored_submodel(server, submodel_identifier)
    ),
    name="after",
)
@icontract.snapshot(
    lambda server, submodel_identifier, id_short_path: _snapshots.Later(
        _stored_file(server, submodel_identifier, id_short_path)
    ),
    name="file",
)
@icontract.ensure(
    lambda OLD, id_short_path:
    _snapshots.changed_only_in_attribute(
        OLD.before.value,
        OLD.after.value,
        id_short_path,
        ["value", "content_type"],
    ),
    "The upload changes at most the path and the content type of the file element",
)
@icontract.ensure(
    lambda OLD, content:
    _snapshots.uploaded_content(content, OLD.file),
    "The server gives back the uploaded content",
)
# fmt: on
def put_file_by_path(
    server: http.Server,
    submodel_identifier: str,
    id_short_path: str,
    content: Union[bytes, IO[bytes]],
    *,
    file_name: Optional[str] = None,
    content_type: Optional[str] = None,
) -> None:
    """
    Upload the content of the file element, and check that the server gives it back.

    See :py:func:`aas_testing_client3_2.aas.put_file_by_path`.
    """
    _base.put_file_by_path(
        server,
        submodel_identifier,
        id_short_path,
        content,
        file_name=file_name,
        content_type=content_type,
    )


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server, submodel_identifier: _stored_submodel(server, submodel_identifier)
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.read(
        _stored_submodel(server, submodel_identifier)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server, submodel_identifier: _snapshots.Later(
        _stored_submodel(server, submodel_identifier)
    ),
    name="after",
)
@icontract.snapshot(
    lambda server, submodel_identifier, id_short_path: _snapshots.Later(
        _stored_file(server, submodel_identifier, id_short_path)
    ),
    name="file",
)
@icontract.ensure(
    lambda OLD, id_short_path:
    _snapshots.changed_only_in_attribute(
        OLD.before.value,
        OLD.after.value,
        id_short_path,
        ["value", "content_type"],
    ),
    "The deletion changes at most the path and the content type of the file element",
)
@icontract.ensure(
    lambda OLD: not OLD.file.state.exists,
    "The deleted file is gone",
)
# fmt: on
def delete_file_by_path(
    server: http.Server, submodel_identifier: str, id_short_path: str
) -> None:
    """
    Delete the content of the file element, and check that it is gone.

    See :py:func:`aas_testing_client3_2.aas.delete_file_by_path`.
    """
    _base.delete_file_by_path(server, submodel_identifier, id_short_path)


# endregion
