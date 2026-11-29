# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operation of the Description API.

This module mirrors :py:mod:`aas_client3_2.description` with the same function
names and signatures. The postconditions check the responses of the server against
the specification.
"""

from typing import List

import aas_core3_2.types as aas_types
import icontract

from aas_client3_2 import description
from aas_client3_2 import http

from aas_testing_client3_2 import _checks


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
@icontract.ensure(lambda result: _checks.verifies(result.value))
def _get_self_description(
    server: http.Server,
) -> _checks.Exchange[aas_types.ServiceDescription]:
    return _checks.exchange(
        server,
        description._build_get_self_description(server.base_url),
        description._parse_get_self_description,
    )


@_checks.checked_errors
def get_self_description(server: http.Server) -> aas_types.ServiceDescription:
    """
    Get the description of the service, which lists the profiles it implements.

    :param server: the service to be described
    :returns: the description of the service
    :implements GetSelfDescription: ``GET /description``
    """
    return _get_self_description(server).value


@icontract.ensure(lambda result: _checks.has_json_content_type(result.response))
def _get_self_description_profiles(
    server: http.Server,
) -> _checks.Exchange[List[str]]:
    return _checks.exchange(
        server,
        description._build_get_self_description(server.base_url),
        description._parse_get_self_description_profiles,
    )


@_checks.checked_errors
def get_self_description_profiles(server: http.Server) -> List[str]:
    """
    Get all the profiles which the service lists in its description, as strings.

    :param server: the service to be described
    :returns: the profiles in the order of the server
    :implements GetSelfDescription: ``GET /description``
    """
    return _get_self_description_profiles(server).value
