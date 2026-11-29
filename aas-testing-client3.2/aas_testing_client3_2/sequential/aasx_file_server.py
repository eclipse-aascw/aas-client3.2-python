# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the AASX File Server API one call after another.

This module mirrors :py:mod:`aas_testing_client3_2.aasx_file_server`, and checks
the effect of the operations which change the server (see
:py:mod:`aas_testing_client3_2.sequential`). The operations which only read are
the same as there.

The packages are compared by their bytes. Part 2 does not require the server to
parse a package, so we do not compare the identifiers of the shells which the
server lists for it.
"""

from typing import IO, Callable, Optional, Sequence, Set, Union

import aas_core3_2.types as aas_types
import icontract

from aas_client3_2 import aasx_file_server as _client
from aas_client3_2 import http
from aas_client3_2 import pagination

from aas_testing_client3_2 import _progress
from aas_testing_client3_2 import _snapshots
from aas_testing_client3_2 import aasx_file_server as _base


def _stored_package(server: http.Server, package_id: str) -> Callable[[], bytes]:
    """Give the function which reads the content of the package as stored."""
    return lambda: _snapshots.downloaded(
        _client.get_aasx_by_package_id(server, package_id)
    )


# region Operations which only read

get_all_aasx_package_ids = _base.get_all_aasx_package_ids
get_aasx_by_package_id = _base.get_aasx_by_package_id

get_aasx_async_status = _progress.tracked("aasx", _progress.of_operation_result)(
    _base.get_aasx_async_status
)
get_aasx_async_result = _progress.tracked("aasx", _progress.of_operation_result)(
    _base.get_aasx_async_result
)

# endregion

# region Asynchronous upload


def _package_ids(server: http.Server) -> Set[str]:
    """List the identifiers of all the packages on the server."""
    package_ids: Set[str] = set()
    for description in pagination.iterate(
        lambda cursor: _client.get_all_aasx_package_ids(server, cursor=cursor)
    ):
        package_ids.add(description.package_id)
    return package_ids


def _uploaded(server: http.Server, file: Union[bytes, IO[bytes]]) -> _progress.Effect:
    """
    Give the effect of an asynchronous upload of :paramref:`file`.

    The result of the upload does not tell the identifier of the new package, so we
    list the packages before the upload, and look for the new ones afterwards.
    """
    before = _package_ids(server)

    def succeeded() -> Optional[str]:
        new_package_ids = _package_ids(server) - before
        if len(new_package_ids) == 0:
            return "the server lists no new package"

        if not isinstance(file, bytes):
            # NOTE (mristin):
            # The content of a stream has already been consumed by the upload, so
            # we can not compare it.
            return None

        for package_id in sorted(new_package_ids):
            if _snapshots.read(_stored_package(server, package_id)).value == file:
                return None

        return (
            f"none of the new packages {sorted(new_package_ids)!r} gives back "
            f"the uploaded content"
        )

    def failed() -> Optional[str]:
        new_package_ids = _package_ids(server) - before
        if len(new_package_ids) > 0:
            return f"the server lists the new packages {sorted(new_package_ids)!r}"
        return None

    return _progress.Effect(succeeded=succeeded, failed=failed)


# NOTE (mristin):
# The asynchronous upload is processed after the call, so a snapshot after the call
# would see an arbitrary intermediate state. Hence we list the packages before
# the call, and check them once the outcome is known (see _progress.submitted).
post_async_aasx_package = _progress.submitted("aasx", _uploaded)(
    _base.post_async_aasx_package
)

# endregion


# fmt: off
@icontract.ensure(
    lambda server, file, result: _snapshots.uploaded_content(
        file, _snapshots.Later(_stored_package(server, result.package_id))
    ),
    "The server gives back the uploaded package",
)
# fmt: on
def post_aasx_package(
    server: http.Server,
    file: Union[bytes, IO[bytes]],
    *,
    aas_ids: Optional[Sequence[str]] = None,
    file_name: Optional[str] = None,
) -> aas_types.PackageDescription:
    """
    Upload a new package, and check that the server gives it back.

    The identifier of the new package is known only after the call, so we can not
    check that a rejected upload has no effect.

    See :py:func:`aas_testing_client3_2.aasx_file_server.post_aasx_package`.
    """
    return _base.post_aasx_package(server, file, aas_ids=aas_ids, file_name=file_name)


# fmt: off
@icontract.snapshot(
    lambda server, package_id: _snapshots.read(
        _stored_package(server, package_id)
    ),
    name="before",
)
@icontract.snapshot(
    lambda server, package_id: _snapshots.Later(
        _stored_package(server, package_id)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD, result: (result.status_code == 201) == (not OLD.before.exists),
    "The server responds with 201 if it created the package, "
    "and with 204 if it replaced it",
)
@icontract.ensure(
    lambda OLD, file: _snapshots.uploaded_content(file, OLD.after),
    "The server gives back the uploaded package",
)
# fmt: on
def _put_aasx_by_package_id(
    server: http.Server,
    package_id: str,
    file: Union[bytes, IO[bytes]],
    *,
    aas_ids: Optional[Sequence[str]],
    file_name: Optional[str],
) -> _snapshots.Outcome[None]:
    return _snapshots.call(
        server,
        lambda recorded: _base.put_aasx_by_package_id(
            recorded, package_id, file, aas_ids=aas_ids, file_name=file_name
        ),
    )


@_snapshots.unchanged_if_rejected(
    lambda server, package_id: _stored_package(server, package_id)
)
def put_aasx_by_package_id(
    server: http.Server,
    package_id: str,
    file: Union[bytes, IO[bytes]],
    *,
    aas_ids: Optional[Sequence[str]] = None,
    file_name: Optional[str] = None,
) -> None:
    """
    Create or replace the package, and check that the server gives it back.

    See :py:func:`aas_testing_client3_2.aasx_file_server.put_aasx_by_package_id`.
    """
    _put_aasx_by_package_id(
        server, package_id, file, aas_ids=aas_ids, file_name=file_name
    )


# fmt: off
@_snapshots.unchanged_if_rejected(
    lambda server, package_id: _stored_package(server, package_id)
)
@icontract.snapshot(
    lambda server, package_id: _snapshots.Later(
        _stored_package(server, package_id)
    ),
    name="after",
)
@icontract.ensure(
    lambda OLD: not OLD.after.state.exists, "The deleted package is gone"
)
# fmt: on
def delete_aasx_by_package_id(server: http.Server, package_id: str) -> None:
    """
    Delete the package, and check that it is gone.

    See :py:func:`aas_testing_client3_2.aasx_file_server.delete_aasx_by_package_id`.
    """
    _base.delete_aasx_by_package_id(server, package_id)
