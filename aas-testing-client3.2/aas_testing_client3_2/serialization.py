# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the operation of the Serialization API.

This module mirrors :py:mod:`aas_client3_2.serialization` with the same function
names and signatures. The download is checked before it is given, since its content
is streamed.
"""

import contextlib
from typing import Iterator, Optional, Sequence

import icontract

from aas_client3_2 import _files
from aas_client3_2 import http
from aas_client3_2 import serialization

from aas_testing_client3_2 import _checks

# fmt: off
@icontract.require(
    lambda aas_ids: aas_ids is None or _checks.are_identifiers(aas_ids)
)
@icontract.require(
    lambda submodel_ids: submodel_ids is None or _checks.are_identifiers(submodel_ids)
)
# fmt: on
@contextlib.contextmanager
@_checks.checked_errors
def generate_serialization_by_ids(
    server: http.Server,
    *,
    aas_ids: Optional[Sequence[str]] = None,
    submodel_ids: Optional[Sequence[str]] = None,
    include_concept_descriptions: Optional[bool] = None,
    serialization_format: serialization.SerializationFormat = (
        serialization.SerializationFormat.XML
    ),
) -> Iterator[http.Download]:
    """
    Download the serialization of the given shells and submodels as an environment.

    The download must be in the requested format.

    :param server: where to send the request
    :param aas_ids: if set, the identifiers of the shells to be included
    :param submodel_ids: if set, the identifiers of the submodels to be included
    :param include_concept_descriptions:
        if set, whether to include the concept descriptions which the submodels
        refer to
    :param serialization_format: the format of the serialization
    :yields: the download, valid only within the context
    :implements GenerateSerializationByIds: ``GET /serialization``
    """
    request = serialization._build_generate_serialization_by_ids(
        server.base_url,
        aas_ids=aas_ids,
        submodel_ids=submodel_ids,
        include_concept_descriptions=include_concept_descriptions,
        serialization_format=serialization_format,
    )
    with _files.download(server, request, {200}) as download:
        yield _checks.checked_download_of_media_type(
            download, serialization_format.value
        )
