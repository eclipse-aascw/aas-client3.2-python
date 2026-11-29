# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Submodel API one call after another.

This module mirrors :py:mod:`aas_testing_client3_2.submodel`, and checks the effect
of the operations which change the server (see
:py:mod:`aas_testing_client3_2.sequential`). The operations which only read are
the same as there.
"""

from typing import IO, Callable, Optional, Union

import aas_core3_2.types as aas_types
import icontract

from aas_client3_2 import http
from aas_client3_2 import submodel as _client

from aas_testing_client3_2 import _progress
from aas_testing_client3_2 import _snapshots
from aas_testing_client3_2 import submodel as _base


def _stored_submodel(server: http.Server) -> Callable[[], aas_types.Submodel]:
    """
    Give the function which reads the submodel as stored by the server.

    We read the values of the blobs as well, so that we can compare the stored
    submodel with the one which was sent.
    """
    return lambda: _client.get_submodel(server, extent=aas_types.Extent.WITH_BLOB_VALUE)


def _stored_file(server: http.Server, id_short_path: str) -> Callable[[], bytes]:
    """Give the function which reads the content of the file element."""
    return lambda: _snapshots.downloaded(
        _client.get_file_by_path(server, id_short_path)
    )


# region Operations which only read

get_submodel = _base.get_submodel
get_submodel_metadata = _base.get_submodel_metadata
get_submodel_value_only = _base.get_submodel_value_only
get_submodel_reference = _base.get_submodel_reference
get_submodel_path = _base.get_submodel_path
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
invoke_operation = _base.invoke_operation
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

# region Submodel


@_snapshots.unchanged_if_rejected(lambda server: _stored_submodel(server))
@icontract.snapshot(
    lambda server: _snapshots.Later(_stored_submodel(server)), name="after"
)
@icontract.ensure(
    lambda OLD, submodel: _snapshots.same(submodel, OLD.after.value),
    "The server stores the submodel as sent",
)
def put_submodel(server: http.Server, submodel: aas_types.Submodel) -> None:
    """
    Replace the submodel, and check that the server stores it.

    The OpenAPI gives only 204 to ``PutSubmodel``, so the submodel at the endpoint
    is always replaced, never created, and there is no status code to check.

    See :py:func:`aas_testing_client3_2.submodel.put_submodel`.
    """
    _base.put_submodel(server, submodel)


@_snapshots.unchanged_if_rejected(lambda server: _stored_submodel(server))
@icontract.snapshot(
    lambda server: _snapshots.Later(_stored_submodel(server)), name="after"
)
@icontract.ensure(
    lambda OLD: OLD.after.state.exists, "The patched submodel still exists"
)
def patch_submodel(server: http.Server, submodel: aas_types.Submodel) -> None:
    """
    Update the submodel, and check that it still exists.

    Part 2 does not say how a patch merges with the stored submodel, so we check
    nothing more.

    See :py:func:`aas_testing_client3_2.submodel.patch_submodel`.
    """
    _base.patch_submodel(server, submodel)


@_snapshots.unchanged_if_rejected(lambda server: _stored_submodel(server))
@icontract.snapshot(
    lambda server: _snapshots.read(_stored_submodel(server)), name="before"
)
@icontract.snapshot(
    lambda server: _snapshots.Later(_stored_submodel(server)), name="after"
)
@icontract.ensure(
    lambda OLD: _snapshots.metadata_patched(OLD.before.value, OLD.after.value, None),
    "The patch of the metadata leaves the submodel elements as they were",
)
def patch_submodel_metadata(
    server: http.Server, submodel_metadata: aas_types.SubmodelMetadata
) -> None:
    """
    Update the metadata of the submodel, and check that the elements stay.

    See :py:func:`aas_testing_client3_2.submodel.patch_submodel_metadata`.
    """
    _base.patch_submodel_metadata(server, submodel_metadata)


@_snapshots.unchanged_if_rejected(lambda server: _stored_submodel(server))
@icontract.snapshot(
    lambda server: _snapshots.read(_stored_submodel(server)), name="before"
)
@icontract.snapshot(
    lambda server: _snapshots.Later(_stored_submodel(server)), name="after"
)
@icontract.ensure(
    lambda OLD: _snapshots.values_patched(OLD.before.value, OLD.after.value, None),
    "The patch of the values changes nothing but the values",
)
@icontract.ensure(
    lambda OLD, submodel: _snapshots.values_stored(submodel, OLD.after.value, None),
    "The normal view of the submodel gives back the values which were patched",
)
def patch_submodel_value_only(
    server: http.Server, submodel: aas_types.Submodel
) -> None:
    """
    Update the values of the submodel, and check that they are stored, and nothing else.

    The submodel read back in the normal view must give the values which were sent.

    See :py:func:`aas_testing_client3_2.submodel.patch_submodel_value_only`.
    """
    _base.patch_submodel_value_only(server, submodel)


# endregion

# region Submodel elements


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server: _stored_submodel(server)
)
@icontract.snapshot(
    lambda server: _snapshots.read(
        _stored_submodel(server)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server: _snapshots.Later(
        _stored_submodel(server)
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
    submodel_element: aas_types.SubmodelElement,
) -> aas_types.SubmodelElement:
    """
    Add a new top-level submodel element, and check that nothing else changes.

    See :py:func:`aas_testing_client3_2.submodel.post_submodel_element`.
    """
    return _base.post_submodel_element(server, submodel_element)


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server: _stored_submodel(server)
)
@icontract.snapshot(
    lambda server: _snapshots.read(
        _stored_submodel(server)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server: _snapshots.Later(
        _stored_submodel(server)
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
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> aas_types.SubmodelElement:
    """
    Add a new child to the element at the path, and check that nothing else changes.

    See :py:func:`aas_testing_client3_2.submodel.post_submodel_element_by_path`.
    """
    return _base.post_submodel_element_by_path(server, id_short_path, submodel_element)


# fmt: off
@icontract.snapshot(
    lambda server: _snapshots.read(
        _stored_submodel(server)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server: _snapshots.Later(
        _stored_submodel(server)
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
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> _snapshots.Outcome[None]:
    return _snapshots.call(
        server,
        lambda recorded: _base.put_submodel_element_by_path(
            recorded, id_short_path, submodel_element
        ),
    )


@_snapshots.unchanged_if_rejected(lambda server: _stored_submodel(server))
def put_submodel_element_by_path(
    server: http.Server,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> None:
    """
    Create or replace the element at the path, and check that nothing else changes.

    See :py:func:`aas_testing_client3_2.submodel.put_submodel_element_by_path`.
    """
    _put_submodel_element_by_path(server, id_short_path, submodel_element)


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server: _stored_submodel(server)
)
@icontract.snapshot(
    lambda server: _snapshots.read(
        _stored_submodel(server)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server: _snapshots.Later(
        _stored_submodel(server)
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
def patch_submodel_element_by_path(
    server: http.Server,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> None:
    """
    Update the element at the path, and check that nothing else changes.

    Part 2 does not say how a patch merges with the stored element, so we check
    only that the rest of the submodel stays as it was.

    See :py:func:`aas_testing_client3_2.submodel.patch_submodel_element_by_path`.
    """
    _base.patch_submodel_element_by_path(server, id_short_path, submodel_element)


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server: _stored_submodel(server)
)
@icontract.snapshot(
    lambda server: _snapshots.read(
        _stored_submodel(server)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server: _snapshots.Later(
        _stored_submodel(server)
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
def delete_submodel_element_by_path(server: http.Server, id_short_path: str) -> None:
    """
    Delete the element at the path, and check that nothing else changes.

    See :py:func:`aas_testing_client3_2.submodel.delete_submodel_element_by_path`.
    """
    _base.delete_submodel_element_by_path(server, id_short_path)


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server: _stored_submodel(server)
)
@icontract.snapshot(
    lambda server: _snapshots.read(
        _stored_submodel(server)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server: _snapshots.Later(
        _stored_submodel(server)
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
def patch_submodel_element_by_path_metadata(
    server: http.Server,
    id_short_path: str,
    submodel_element_metadata: aas_types.SubmodelElementMetadata,
) -> None:
    """
    Update the metadata of the element at the path, and check that nothing else changes.

    See :py:func:`aas_testing_client3_2.submodel.patch_submodel_element_by_path_metadata`.
    """
    _base.patch_submodel_element_by_path_metadata(
        server, id_short_path, submodel_element_metadata
    )


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server: _stored_submodel(server)
)
@icontract.snapshot(
    lambda server: _snapshots.read(
        _stored_submodel(server)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server: _snapshots.Later(
        _stored_submodel(server)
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
def patch_submodel_element_by_path_value_only(
    server: http.Server,
    id_short_path: str,
    submodel_element: aas_types.SubmodelElement,
) -> None:
    """
    Update the values of the element, and check that they are stored, and nothing else.

    The element read back in the normal view must give the values which were sent.

    See :py:func:`aas_testing_client3_2.submodel.patch_submodel_element_by_path_value_only`.
    """
    _base.patch_submodel_element_by_path_value_only(
        server, id_short_path, submodel_element
    )


# endregion

# region Attachments


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server: _stored_submodel(server)
)
@icontract.snapshot(
    lambda server: _snapshots.read(
        _stored_submodel(server)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server: _snapshots.Later(
        _stored_submodel(server)
    ),
    name="after",
)
@icontract.snapshot(
    lambda server, id_short_path: _snapshots.Later(
        _stored_file(server, id_short_path)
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
    id_short_path: str,
    content: Union[bytes, IO[bytes]],
    *,
    file_name: Optional[str] = None,
    content_type: Optional[str] = None,
) -> None:
    """
    Upload the content of the file element, and check that the server gives it back.

    See :py:func:`aas_testing_client3_2.submodel.put_file_by_path`.
    """
    _base.put_file_by_path(
        server,
        id_short_path,
        content,
        file_name=file_name,
        content_type=content_type,
    )


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server: _stored_submodel(server)
)
@icontract.snapshot(
    lambda server: _snapshots.read(
        _stored_submodel(server)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server: _snapshots.Later(
        _stored_submodel(server)
    ),
    name="after",
)
@icontract.snapshot(
    lambda server, id_short_path: _snapshots.Later(
        _stored_file(server, id_short_path)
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
def delete_file_by_path(server: http.Server, id_short_path: str) -> None:
    """
    Delete the content of the file element, and check that it is gone.

    See :py:func:`aas_testing_client3_2.submodel.delete_file_by_path`.
    """
    _base.delete_file_by_path(server, id_short_path)


# endregion
