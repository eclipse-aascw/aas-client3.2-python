# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Async Bulk Status API and the Async Bulk Result API, from
several threads at once.

This module mirrors :py:mod:`aas_testing_client3_2.async_bulk`, with the same contracts
of each single call, which hold also when the calls overlap. The resources of this API
are not tracked in a history, so the operations are the same as there.
"""

from aas_testing_client3_2 import async_bulk as _base

# region Operations which are the same as in the testing client

bulk_get_async_status = _base.bulk_get_async_status
bulk_get_async_result = _base.bulk_get_async_result

# endregion
