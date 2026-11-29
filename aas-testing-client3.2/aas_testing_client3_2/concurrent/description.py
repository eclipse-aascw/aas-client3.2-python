# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operation of the Description API, from several threads at once.

This module mirrors :py:mod:`aas_testing_client3_2.description`, with the same contracts
of each single call, which hold also when the calls overlap. The resources of this API
are not tracked in a history, so the operations are the same as there.
"""

from aas_testing_client3_2 import description as _base

# region Operations which are the same as in the testing client

get_self_description = _base.get_self_description
get_self_description_profiles = _base.get_self_description_profiles

# endregion
