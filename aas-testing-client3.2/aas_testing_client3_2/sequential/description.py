# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Description API one call after another.

The operations do not change the stored shells and submodels, so they are the same
as in :py:mod:`aas_testing_client3_2.description`.
"""

from aas_testing_client3_2 import description as _base

get_self_description = _base.get_self_description
get_self_description_profiles = _base.get_self_description_profiles
