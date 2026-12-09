# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Async Bulk Status API and the Async Bulk Result API.

This module mirrors :py:mod:`aas_client3_2.async_bulk` with the same function names
and signatures. The preconditions check the arguments, so that a failure is due to
the server, not the test. The postconditions check the responses of the server
against the specification.

An unexpected status code raises the errors of :py:mod:`aas_client3_2.errors`, as
in the client, since the client already accepts exactly the status codes of
the specification. A failed bulk operation hence raises
:py:class:`aas_client3_2.errors.BadRequest` from :py:func:`bulk_get_async_result`.
"""

import aas_core3_2.types as aas_types
import icontract

from aas_client3_2 import async_bulk
from aas_client3_2 import http

from aas_testing_client3_2 import _checks


# fmt: off
@icontract.ensure(
    lambda result:
    result.value.finished or _checks.has_json_content_type(result.response)
)
@icontract.ensure(lambda result: _checks.verifies(result.value.running))
@icontract.ensure(
    lambda result:
    result.value.running is None
    or result.value.running.execution_state == aas_types.ExecutionState.RUNNING,
    "The status endpoint gives the status only while the bulk operation runs, "
    "and redirects to the result afterwards"
)
@icontract.ensure(
    lambda handle_id, result:
    not result.value.finished
    or _checks.redirects_to_the_bulk_result(result.response, handle_id)
)
# fmt: on
def _bulk_get_async_status(
    server: http.Server, handle_id: str
) -> _checks.Exchange[async_bulk.BulkStatus]:
    return _checks.exchange(
        server,
        async_bulk._build_bulk_get_async_status(server.base_url, handle_id),
        async_bulk._parse_bulk_get_async_status,
    )


@icontract.require(lambda handle_id: http.is_single_segment(handle_id))
@_checks.checked_errors
def bulk_get_async_status(server: http.Server, handle_id: str) -> async_bulk.BulkStatus:
    """
    Get the status of the bulk operation with the given handle.

    :param server: the registry which accepted the bulk request
    :param handle_id: handle as given by the bulk operation
    :returns: the status of the bulk operation
    :implements BulkGetAsyncStatus: ``GET /bulk/status/{handleId}``
    """
    return _bulk_get_async_status(server, handle_id).value


@icontract.require(lambda handle_id: http.is_single_segment(handle_id))
@_checks.checked_errors
def bulk_get_async_result(server: http.Server, handle_id: str) -> None:
    """
    Get the result of the finished bulk operation with the given handle.

    :param server: the registry which accepted the bulk request
    :param handle_id: handle as given by the bulk operation
    :implements BulkGetAsyncResult: ``GET /bulk/result/{handleId}``
    """
    _checks.exchange(
        server,
        async_bulk._build_bulk_get_async_result(server.base_url, handle_id),
        async_bulk._parse_bulk_get_async_result,
    )
