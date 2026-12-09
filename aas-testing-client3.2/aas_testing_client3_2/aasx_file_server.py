# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the AASX File Server API.

This module mirrors :py:mod:`aas_client3_2.aasx_file_server` with the same function
names and signatures. The preconditions check the arguments, so that a failure is
due to the server, not the test. The postconditions check the responses of
the server against the specification.

An unexpected status code raises the errors of :py:mod:`aas_client3_2.errors`, as
in the client, since the client already accepts exactly the status codes of
the specification.
"""

import contextlib
from typing import IO, Iterator, Optional, Sequence, Union

import aas_core3_2.types as aas_types
import icontract

from aas_client3_2 import aasx_file_server
from aas_client3_2 import http

from aas_testing_client3_2 import _checks


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda limit, result:
    _checks.at_most(list(result.value.over_result_or_empty()), limit)
)
@icontract.ensure(
    lambda aas_id, result:
    aas_id is None
    or all(
        aas_id in description.aas_ids
        for description in result.value.over_result_or_empty()
        if description.aas_ids is not None
    )
)
# fmt: on
def _get_all_aasx_package_ids(
    server: http.Server,
    *,
    aas_id: Optional[str],
    limit: Optional[int],
    cursor: Optional[str],
) -> _checks.Exchange[aas_types.GetPackageDescriptionsResult]:
    return _checks.exchange(
        server,
        aasx_file_server._build_get_all_aasx_package_ids(
            server.base_url, aas_id=aas_id, limit=limit, cursor=cursor
        ),
        aasx_file_server._parse_get_all_aasx_package_ids,
    )


@icontract.require(lambda aas_id: aas_id is None or _checks.are_identifiers([aas_id]))
@icontract.require(lambda limit: limit is None or limit >= 1)
@_checks.checked_errors
def get_all_aasx_package_ids(
    server: http.Server,
    *,
    aas_id: Optional[str] = None,
    limit: Optional[int] = None,
    cursor: Optional[str] = None,
) -> aas_types.GetPackageDescriptionsResult:
    """
    List a page of the descriptions of the AASX packages on the server.

    :param server: where to send the request
    :param aas_id: if set, only the packages which contain this shell
    :param limit: maximum number of the descriptions in the page
    :param cursor: where to continue the listing from
    :returns: a page of the descriptions of the packages
    :implements GetAllAASXPackageIds: ``GET /packages``
    """
    return _get_all_aasx_package_ids(
        server, aas_id=aas_id, limit=limit, cursor=cursor
    ).value


# fmt: off
@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(
    lambda result:
    result.value.package_id is not None and len(result.value.package_id) > 0,
    "The server assigns an ID to the new package"
)
@icontract.ensure(
    lambda aas_ids, result:
    aas_ids is None
    or sorted(aas_ids) == sorted(result.value.over_aas_ids_or_empty())
)
# fmt: on
def _post_aasx_package(
    server: http.Server,
    file: Union[bytes, IO[bytes]],
    *,
    aas_ids: Optional[Sequence[str]],
    file_name: Optional[str],
) -> _checks.Exchange[aas_types.PackageDescription]:
    return _checks.exchange(
        server,
        aasx_file_server._build_post_aasx_package(
            server.base_url, file, aas_ids=aas_ids, file_name=file_name
        ),
        aasx_file_server._parse_post_aasx_package,
    )


@icontract.require(lambda aas_ids: aas_ids is None or _checks.are_identifiers(aas_ids))
@_checks.checked_errors
def post_aasx_package(
    server: http.Server,
    file: Union[bytes, IO[bytes]],
    *,
    aas_ids: Optional[Sequence[str]] = None,
    file_name: Optional[str] = None,
) -> aas_types.PackageDescription:
    """
    Upload a new AASX package.

    :param server: where to send the request
    :param file: the content of the package
    :param aas_ids: if set, the identifiers of the shells which the package contains
    :param file_name: if set, the name of the file of the package
    :returns: the description of the package
    :implements PostAASXPackage: ``POST /packages``
    """
    return _post_aasx_package(server, file, aas_ids=aas_ids, file_name=file_name).value


@icontract.require(lambda package_id: len(package_id) > 0)
@contextlib.contextmanager
@_checks.checked_errors
def get_aasx_by_package_id(
    server: http.Server, package_id: str
) -> Iterator[http.Download]:
    """
    Download the AASX package with the given ID.

    The download is checked before it is given, since its content is streamed: it
    must be of the content type of the AASX packages.

    :param server: where to send the request
    :param package_id: ID of the package
    :yields: the download, valid only within the context
    :implements GetAASXByPackageId: ``GET /packages/{packageId}``
    """
    with aasx_file_server.get_aasx_by_package_id(server, package_id) as download:
        yield _checks.checked_download_of_media_type(
            download, aasx_file_server.CONTENT_TYPE
        )


def _put_aasx_by_package_id(
    server: http.Server,
    package_id: str,
    file: Union[bytes, IO[bytes]],
    *,
    aas_ids: Optional[Sequence[str]],
    file_name: Optional[str],
) -> _checks.Exchange[None]:
    return _checks.exchange(
        server,
        aasx_file_server._build_put_aasx_by_package_id(
            server.base_url, package_id, file, aas_ids=aas_ids, file_name=file_name
        ),
        aasx_file_server._parse_put_aasx_by_package_id,
    )


@icontract.require(lambda package_id: len(package_id) > 0)
@icontract.require(lambda aas_ids: aas_ids is None or _checks.are_identifiers(aas_ids))
@_checks.checked_errors
def put_aasx_by_package_id(
    server: http.Server,
    package_id: str,
    file: Union[bytes, IO[bytes]],
    *,
    aas_ids: Optional[Sequence[str]] = None,
    file_name: Optional[str] = None,
) -> None:
    """
    Create or replace the AASX package with the given ID.

    :param server: where to send the request
    :param package_id: ID of the package
    :param file: the content of the package
    :param aas_ids: if set, the identifiers of the shells which the package contains
    :param file_name: if set, the name of the file of the package
    :implements PutAASXByPackageId: ``PUT /packages/{packageId}``
    """
    _put_aasx_by_package_id(
        server, package_id, file, aas_ids=aas_ids, file_name=file_name
    )


@icontract.require(lambda package_id: len(package_id) > 0)
@_checks.checked_errors
def delete_aasx_by_package_id(server: http.Server, package_id: str) -> None:
    """
    Delete the AASX package with the given ID.

    :param server: where to send the request
    :param package_id: ID of the package
    :implements DeleteAASXByPackageId: ``DELETE /packages/{packageId}``
    """
    _checks.exchange(
        server,
        aasx_file_server._build_delete_aasx_by_package_id(server.base_url, package_id),
        aasx_file_server._parse_delete_aasx_by_package_id,
    )


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
def _post_async_aasx_package(
    server: http.Server,
    file: Union[bytes, IO[bytes]],
    *,
    aas_ids: Optional[Sequence[str]],
    file_name: Optional[str],
) -> _checks.Exchange[aas_types.OperationHandle]:
    return _checks.exchange(
        server,
        aasx_file_server._build_post_async_aasx_package(
            server.base_url, file, aas_ids=aas_ids, file_name=file_name
        ),
        aasx_file_server._parse_post_async_aasx_package,
    )


@icontract.require(lambda aas_ids: aas_ids is None or _checks.are_identifiers(aas_ids))
@_checks.checked_errors
def post_async_aasx_package(
    server: http.Server,
    file: Union[bytes, IO[bytes]],
    *,
    aas_ids: Optional[Sequence[str]] = None,
    file_name: Optional[str] = None,
) -> aas_types.OperationHandle:
    """
    Start uploading a new AASX package, and return at once.

    :param server: where to send the request
    :param file: the content of the package
    :param aas_ids: if set, the identifiers of the shells which the package contains
    :param file_name: if set, the name of the file of the package
    :returns: the handle of the upload
    :implements PostAsyncAASXPackage: ``POST /packages-async``
    """
    return _post_async_aasx_package(
        server, file, aas_ids=aas_ids, file_name=file_name
    ).value


@icontract.require(lambda handle_id: handle_id not in ("", ".", ".."))
@icontract.ensure(lambda result: _checks.verifies(result))
@_checks.checked_errors
def get_aasx_async_status(
    server: http.Server, handle_id: str
) -> aas_types.BaseOperationResult:
    """
    Get the status of the asynchronous upload with the given handle.

    The status is checked as it is given by the client, which follows the redirect
    to the result once the upload is finished.

    :param server: where to send the request
    :param handle_id: handle as given by :py:func:`post_async_aasx_package`
    :returns: the status of the upload
    :implements GetAasxAsyncStatus: ``GET /packages-async/status/{handleId}``
    """
    return aasx_file_server.get_aasx_async_status(server, handle_id)


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
@icontract.ensure(lambda result: _checks.is_finished(result.value.execution_state))
def _get_aasx_async_result(
    server: http.Server, handle_id: str
) -> _checks.Exchange[aas_types.BaseOperationResult]:
    return _checks.exchange(
        server,
        aasx_file_server._build_get_aasx_async_result(server.base_url, handle_id),
        aasx_file_server._parse_get_aasx_async_result,
    )


@icontract.require(lambda handle_id: handle_id not in ("", ".", ".."))
@_checks.checked_errors
def get_aasx_async_result(
    server: http.Server, handle_id: str
) -> aas_types.BaseOperationResult:
    """
    Get the result of the finished asynchronous upload with the given handle.

    :param server: where to send the request
    :param handle_id: handle as given by :py:func:`post_async_aasx_package`
    :returns: the result of the upload
    :implements GetAasxAsyncResult: ``GET /packages-async/result/{handleId}``
    """
    return _get_aasx_async_result(server, handle_id).value
