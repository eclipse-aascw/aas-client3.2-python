# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Bulk API one call after another.

The operations do not change the stored shells and submodels, so they check the same
as in :py:mod:`aas_testing_client3_2.async_bulk`. On top, the answers about the same
bulk request must be consistent across the calls: the status moves only forward,
and the outcome of a finished request does not change. Once the status or the result
first tells the outcome of a bulk request submitted through the sequential testing
client, the effect of the request on the descriptors is checked as well (see
:py:mod:`aas_testing_client3_2._progress`).
"""

from aas_testing_client3_2 import _progress
from aas_testing_client3_2 import async_bulk as _base

bulk_get_async_status = _progress.tracked("bulk", _progress.of_bulk_status)(
    _base.bulk_get_async_status
)
bulk_get_async_result = _progress.tracked(
    "bulk", _progress.of_bulk_result, failure_is_a_result=True
)(_base.bulk_get_async_result)
