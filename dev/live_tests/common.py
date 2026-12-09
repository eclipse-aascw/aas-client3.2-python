# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Provide the settings and fixtures shared among the live tests."""

import contextlib
import io
import os
import time
import xml.sax.saxutils
import zipfile
import unittest
import uuid
from typing import Callable, Final, Iterator, Mapping, Optional, Tuple, TypeVar

import aas_core3_2.types as aas_types
import requests

from aas_client3_2 import errors
from aas_client3_2 import http
from aas_client3_2 import pagination
from aas_client3_2 import requests_transport
from aas_testing_client3_2.sequential import async_bulk

#: Environment variable with the base URL of the AAS Repository under test
AAS_REPOSITORY_URL_VARIABLE: Final[str] = "AAS_CLIENT3_2_LIVE_AAS_REPOSITORY_URL"

#: Environment variable with the base URL of the Submodel Repository under test
SUBMODEL_REPOSITORY_URL_VARIABLE: Final[str] = (
    "AAS_CLIENT3_2_LIVE_SUBMODEL_REPOSITORY_URL"
)

#: Environment variable with the base URL of the Concept Description Repository
#: under test
CONCEPT_DESCRIPTION_REPOSITORY_URL_VARIABLE: Final[str] = (
    "AAS_CLIENT3_2_LIVE_CONCEPT_DESCRIPTION_REPOSITORY_URL"
)

#: Environment variable with the base URL of the AAS Registry under test
AAS_REGISTRY_URL_VARIABLE: Final[str] = "AAS_CLIENT3_2_LIVE_AAS_REGISTRY_URL"

#: Environment variable with the base URL of the Submodel Registry under test
SUBMODEL_REGISTRY_URL_VARIABLE: Final[str] = "AAS_CLIENT3_2_LIVE_SUBMODEL_REGISTRY_URL"

#: Environment variable with the base URL of the Discovery under test
DISCOVERY_URL_VARIABLE: Final[str] = "AAS_CLIENT3_2_LIVE_DISCOVERY_URL"

#: Environment variable with the base URL of the AASX File Server under test
AASX_FILE_SERVER_URL_VARIABLE: Final[str] = "AAS_CLIENT3_2_LIVE_AASX_FILE_SERVER_URL"

#: Environment variable with the base URL of the AAS Environment under test, which
#: serves the Serialization API
AAS_ENVIRONMENT_URL_VARIABLE: Final[str] = "AAS_CLIENT3_2_LIVE_AAS_ENVIRONMENT_URL"


#: Environment variable with the name of the target, the server under test
#:
#: The target selects the expected failures of the known bugs of that server (see
#: :py:func:`expected_failure_on`), and the version of the API which the server
#: implements (see :py:func:`since_version`). If it is not set, no test is expected
#: to fail, and the server is taken to implement the version of the client.
TARGET_VARIABLE: Final[str] = "AAS_CLIENT3_2_LIVE_TARGET"

#: The Eclipse BaSyx Go components, which implement the API version 3.2
BASYX_GO: Final[str] = "basyx-go"

#: FA³ST Service, in the version which implements the API version 3.1
FAAAST_3_1: Final[str] = "faaast-3.1"

#: The Eclipse AASX Server, in the version which implements the API version 3.1
AASX_SERVER_3_1: Final[str] = "aasx-server-3.1"

#: Versions of the API which the targets implement, as (major, minor)
TARGET_VERSIONS: Final[Mapping[str, Tuple[int, int]]] = {
    BASYX_GO: (3, 2),
    FAAAST_3_1: (3, 1),
    AASX_SERVER_3_1: (3, 1),
}

#: Version of the API which the client implements
CLIENT_VERSION: Final[Tuple[int, int]] = (3, 2)


def target() -> str:
    """Give the name of the target from :py:data:`TARGET_VARIABLE`, or empty."""
    return os.environ.get(TARGET_VARIABLE, "").strip()


def target_version() -> Tuple[int, int]:
    """Give the version of the API which the target implements."""
    return TARGET_VERSIONS.get(target(), CLIENT_VERSION)


CallableT = TypeVar("CallableT", bound=Callable[..., object])


def expected_failure_on(*targets: str) -> Callable[[CallableT], CallableT]:
    """
    Mark the test as expected to fail against :paramref:`targets`, due to a known bug.

    Against the other targets, the test is run as usual, so a known bug of one
    server does not hide a regression of another, and a fix of the server shows up
    as an unexpected success. Explain the bug in a NOTE above the decorator.
    """

    def decorator(test: CallableT) -> CallableT:
        if target() in targets:
            result: CallableT = unittest.expectedFailure(test)
            return result
        return test

    return decorator


#: Number of empty pages in a row after which :py:func:`iterate` gives up
MAX_EMPTY_PAGES_IN_A_ROW: Final[int] = 100

ItemT = TypeVar("ItemT")


def iterate(
    fetch: Callable[[Optional[str]], pagination.Page[ItemT]],
) -> Iterator[ItemT]:
    """
    Iterate over the items of all the pages as :py:func:`pagination.iterate` does,
    but fail after :py:data:`MAX_EMPTY_PAGES_IN_A_ROW` empty pages in a row.

    The client follows the cursors also through empty pages, since a server which
    filters the items after paging them gives empty pages legitimately. A server
    which gives a new cursor on every empty page would keep the live tests running
    forever, though, as the AASX Server does for the shell descriptors.

    :raises: :py:class:`AssertionError` after too many empty pages in a row
    """
    empty_in_a_row = 0
    for page in pagination.iterate_pages(fetch):
        items = list(page.over_result_or_empty())
        empty_in_a_row = 0 if len(items) > 0 else empty_in_a_row + 1
        if empty_in_a_row >= MAX_EMPTY_PAGES_IN_A_ROW:
            raise AssertionError(
                f"The server gave {empty_in_a_row} empty pages in a row, each with "
                f"a new cursor, the last one {page.paging_metadata.cursor!r}"
            )
        yield from items


def since_version(
    major: int, minor: int, feature: str
) -> Callable[[CallableT], CallableT]:
    """
    Skip the test against a target of an earlier version of the API.

    A server of an earlier version is not expected to implement :paramref:`feature`,
    which is new in the version :paramref:`major`.:paramref:`minor`, so there is no
    point in recording the failure. Decorate a test or a whole test case.
    """
    result: Callable[[CallableT], CallableT] = unittest.skipIf(
        target_version() < (major, minor),
        f"{feature} is new in the version {major}.{minor} of the API, but "
        f"the target {target()} implements "
        f"{target_version()[0]}.{target_version()[1]}",
    )
    return result


def server_from_environment(test_case: unittest.TestCase, variable: str) -> http.Server:
    """
    Connect to the server whose base URL is given in the environment
    :paramref:`variable`.

    The test is skipped if the variable is not set, so that the live tests are
    agnostic of the server, and do not fail without one.
    """
    base_url: Optional[str] = os.environ.get(variable, None)
    if base_url is None or len(base_url.strip()) == 0:
        raise unittest.SkipTest(
            f"The environment variable {variable} with the base URL is not set"
        )

    session = requests.Session()
    test_case.addCleanup(session.close)

    return http.Server(
        transport=requests_transport.RequestsTransport(session), base_url=base_url
    )


def unique_identifier(kind: str) -> str:
    """
    Generate an identifier which no other test, nor other run, uses.

    The identifier contains characters which need encoding, so that every test also
    checks the encoding of the identifiers.
    """
    return f"https://example.com/ids/{kind}/{uuid.uuid4()}?lang=de&x=ä"


def submodel_descriptor(
    submodel_identifier: str, id_short: Optional[str] = None
) -> aas_types.SubmodelDescriptor:
    """Make a submodel descriptor with an endpoint of the Submodel Repository."""
    return aas_types.SubmodelDescriptor(
        id=submodel_identifier,
        id_short=id_short,
        endpoints=[
            aas_types.Endpoint(
                interface="SUBMODEL-3.2",
                protocol_information=aas_types.ProtocolInformation(
                    href="http://localhost:5005/submodels/"
                    + http.encode_base64url(submodel_identifier),
                    endpoint_protocol="HTTP",
                ),
            )
        ],
    )


def wait_for_bulk(server: http.Server, handle_id: str, timeout: float = 30.0) -> None:
    """
    Poll the status of the bulk operation until it is finished, and get its result.

    The sequential testing client checks that the answers about the bulk operation
    are consistent across the calls. Hence we ask for the status and the result once
    more after the operation finished: they must tell the same, or that the result
    is gone, since Part 2 lets a server remove the result once it was retrieved.

    :raises: :py:class:`~aas_client3_2.errors.BadRequest` if the bulk operation failed
    """
    deadline = time.monotonic() + timeout
    while True:
        status = async_bulk.bulk_get_async_status(server, handle_id)
        if status.finished:
            break

        if time.monotonic() > deadline:
            raise TimeoutError(
                f"The bulk operation {handle_id!r} did not finish in {timeout} seconds"
            )

        time.sleep(min(status.retry_after or 0.1, 1.0))

    failure: Optional[errors.BadRequest] = None
    try:
        async_bulk.bulk_get_async_result(server, handle_id)
    except errors.BadRequest as exception:
        failure = exception

    with contextlib.suppress(errors.NotFound):
        async_bulk.bulk_get_async_status(server, handle_id)

    with contextlib.suppress(errors.NotFound, errors.BadRequest):
        async_bulk.bulk_get_async_result(server, handle_id)

    if failure is not None:
        raise failure


def minimal_aasx(aas_identifier: str) -> bytes:
    """
    Make an AASX package with a single shell, serialized to XML.

    aas-core3.2 has no XML serialization in Python yet, so we write the environment
    by hand. The parts and the relationships follow Part 5, as the packages which
    the AAS Environment of BaSyx Go generates.
    """
    content = (
        '<environment xmlns="https://admin-shell.io/aas/3/2">'
        "<assetAdministrationShells><assetAdministrationShell>"
        f"<id>{xml.sax.saxutils.escape(aas_identifier)}</id>"
        "<assetInformation><assetKind>Instance</assetKind>"
        "<globalAssetId>urn:example:asset:1</globalAssetId></assetInformation>"
        "</assetAdministrationShell></assetAdministrationShells></environment>"
    )
    relationships = "http://schemas.openxmlformats.org/package/2006/relationships"

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" '
            'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/aasx/aasx-origin" ContentType="text/plain"/>'
            "</Types>",
        )
        archive.writestr(
            "_rels/.rels",
            f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="{relationships}">'
            '<Relationship Id="R1" '
            'Type="http://admin-shell.io/aasx/relationships/aasx-origin" '
            'Target="/aasx/aasx-origin"/></Relationships>',
        )
        archive.writestr("aasx/aasx-origin", "Intentionally empty.")
        archive.writestr(
            "aasx/_rels/aasx-origin.rels",
            f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="{relationships}">'
            '<Relationship Id="R2" '
            'Type="http://admin-shell.io/aasx/relationships/aas-spec" '
            'Target="/aasx/xml/content.xml"/></Relationships>',
        )
        archive.writestr("aasx/xml/content.xml", content)

    return buffer.getvalue()
