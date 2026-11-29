# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operations of the Serialization API one call after another.

The operations do not change the stored shells and submodels, so they are the same
as in :py:mod:`aas_testing_client3_2.serialization`.
"""

from aas_testing_client3_2 import serialization as _base

generate_serialization_by_ids = _base.generate_serialization_by_ids
