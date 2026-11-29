# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Test the Asset Administration Shell API and the Submodel API against a live server.

These APIs are relative to the endpoint of a single shell or submodel, as
a registry lists it. Eclipse BaSyx Go serves them through its repositories, and
registers the endpoints as ``{externalUrl}/shells/{aasIdentifier}`` and
``{externalUrl}/submodels/{submodelIdentifier}``, with the identifiers in
base64url. We construct the endpoints the same way, and check the results against
the repositories.
"""

import contextlib
import io
import unittest
import uuid
from typing import Optional

import aas_core3_2.jsonization as aas_jsonization
import aas_core3_2.types as aas_types

import live_tests.common as live_tests_common
from aas_client3_2 import errors
from aas_client3_2 import http
from aas_testing_client3_2 import aas
from aas_testing_client3_2 import aas_repository
from aas_testing_client3_2 import submodel
from aas_testing_client3_2 import submodel_repository


def _int_property(id_short: Optional[str], value: str) -> aas_types.Property:
    return aas_types.Property(
        id_short=id_short, value_type=aas_types.DataTypeDefXSD.INT, value=value
    )


def _submodel_reference(submodel_identifier: str) -> aas_types.Reference:
    return aas_types.Reference(
        type=aas_types.ReferenceTypes.MODEL_REFERENCE,
        keys=[
            aas_types.Key(type=aas_types.KeyTypes.SUBMODEL, value=submodel_identifier)
        ],
    )


def _endpoint(server: http.Server, segment: str, identifier: str) -> http.Server:
    """Give the server of the endpoint as BaSyx Go registers it."""
    return http.Server(
        transport=server.transport,
        base_url=(
            server.base_url.rstrip("/")
            + f"/{segment}/"
            + http.encode_base64url(identifier)
        ),
    )


def _jsonable(instance: aas_types.Class) -> aas_jsonization.Jsonable:
    return aas_jsonization.to_jsonable(instance)


class _Case(unittest.TestCase):
    def setUp(self) -> None:
        self.aas_repository_server = live_tests_common.server_from_environment(
            self, live_tests_common.AAS_REPOSITORY_URL_VARIABLE
        )
        self.submodel_repository_server = live_tests_common.server_from_environment(
            self, live_tests_common.SUBMODEL_REPOSITORY_URL_VARIABLE
        )

        self.submodel_identifier = live_tests_common.unique_identifier("sm")
        self.submodel_instance = aas_types.Submodel(
            id=self.submodel_identifier,
            id_short="submodel_" + uuid.uuid4().hex,
            submodel_elements=[
                _int_property("speed", "1"),
                aas_types.SubmodelElementCollection(
                    id_short="motor", value=[_int_property("temperature", "20")]
                ),
                aas_types.File(id_short="manual", content_type="text/plain"),
            ],
        )
        submodel_repository.post_submodel(
            self.submodel_repository_server, self.submodel_instance
        )
        self.addCleanup(self._delete_submodel_if_exists)

        self.submodel_server = _endpoint(
            self.submodel_repository_server, "submodels", self.submodel_identifier
        )

    def _delete_submodel_if_exists(self) -> None:
        with contextlib.suppress(errors.NotFound):
            submodel_repository.delete_submodel_by_id(
                self.submodel_repository_server, self.submodel_identifier
            )

    def value_of(self, id_short_path: str) -> aas_types.JsonValue:
        """Read the value directly from the Submodel Repository."""
        return submodel_repository.get_submodel_element_by_path_value_only(
            self.submodel_repository_server, self.submodel_identifier, id_short_path
        )


class TestSubmodelAPI(_Case):
    def test_reads_give_the_same_as_the_repository(self) -> None:
        repository, identifier = (
            self.submodel_repository_server,
            self.submodel_identifier,
        )

        self.assertEqual(
            _jsonable(submodel_repository.get_submodel_by_id(repository, identifier)),
            _jsonable(submodel.get_submodel(self.submodel_server)),
        )
        self.assertEqual(
            _jsonable(
                submodel_repository.get_submodel_by_id_metadata(repository, identifier)
            ),
            _jsonable(submodel.get_submodel_metadata(self.submodel_server)),
        )
        self.assertEqual(
            submodel_repository.get_submodel_by_id_value_only(repository, identifier),
            submodel.get_submodel_value_only(self.submodel_server),
        )
        self.assertEqual(
            _jsonable(
                submodel_repository.get_submodel_by_id_reference(repository, identifier)
            ),
            _jsonable(submodel.get_submodel_reference(self.submodel_server)),
        )
        self.assertEqual(
            submodel_repository.get_submodel_by_id_path(repository, identifier),
            submodel.get_submodel_path(self.submodel_server),
        )
        self.assertEqual(
            _jsonable(
                submodel_repository.get_all_submodel_elements(repository, identifier)
            ),
            _jsonable(submodel.get_all_submodel_elements(self.submodel_server)),
        )
        self.assertEqual(
            _jsonable(
                submodel_repository.get_submodel_element_by_path(
                    repository, identifier, "motor.temperature"
                )
            ),
            _jsonable(
                submodel.get_submodel_element_by_path(
                    self.submodel_server, "motor.temperature"
                )
            ),
        )

    def test_put_replaces_the_submodel(self) -> None:
        submodel.put_submodel(
            self.submodel_server,
            aas_types.Submodel(
                id=self.submodel_identifier,
                id_short=self.submodel_instance.id_short,
                submodel_elements=[_int_property("speed", "8")],
            ),
        )
        self.assertEqual(8.0, self.value_of("speed"))
        with self.assertRaises(errors.NotFound):
            self.value_of("motor")

    def test_patches(self) -> None:
        submodel.patch_submodel_value_only(
            self.submodel_server,
            aas_types.Submodel(
                id=self.submodel_identifier,
                submodel_elements=[_int_property("speed", "2")],
            ),
        )
        self.assertEqual(2.0, self.value_of("speed"))

        submodel.patch_submodel_element_by_path_value_only(
            self.submodel_server, "speed", _int_property("speed", "3")
        )
        self.assertEqual(3.0, self.value_of("speed"))

        submodel.patch_submodel_metadata(
            self.submodel_server,
            aas_types.SubmodelMetadata(
                id=self.submodel_identifier,
                id_short=self.submodel_instance.id_short,
                category="PARAMETER",
            ),
        )
        self.assertEqual(
            "PARAMETER", submodel.get_submodel_metadata(self.submodel_server).category
        )

    def test_writes_of_the_elements(self) -> None:
        submodel.post_submodel_element(
            self.submodel_server, _int_property("pressure", "7")
        )
        self.assertEqual(7.0, self.value_of("pressure"))

        submodel.post_submodel_element_by_path(
            self.submodel_server, "motor", _int_property("rpm", "900")
        )
        self.assertEqual(900.0, self.value_of("motor.rpm"))

        submodel.put_submodel_element_by_path(
            self.submodel_server, "pressure", _int_property("pressure", "8")
        )
        self.assertEqual(8.0, self.value_of("pressure"))

        submodel.delete_submodel_element_by_path(self.submodel_server, "pressure")
        with self.assertRaises(errors.NotFound):
            self.value_of("pressure")

    def test_attachment(self) -> None:
        submodel.put_file_by_path(
            self.submodel_server,
            "manual",
            b"Read me.",
            file_name="manual.txt",
            content_type="text/plain",
        )
        with submodel.get_file_by_path(self.submodel_server, "manual") as download:
            destination = io.BytesIO()
            download.write_to(destination)
        self.assertEqual(b"Read me.", destination.getvalue())

        submodel.delete_file_by_path(self.submodel_server, "manual")
        with (
            self.assertRaises(errors.NotFound),
            submodel.get_file_by_path(self.submodel_server, "manual"),
        ):
            pass

    def test_endpoint_of_an_unknown_submodel_is_not_found(self) -> None:
        unknown = _endpoint(
            self.submodel_repository_server,
            "submodels",
            live_tests_common.unique_identifier("sm"),
        )
        with self.assertRaises(errors.NotFound):
            submodel.get_submodel(unknown)


class TestAssetAdministrationShellAPI(_Case):
    def setUp(self) -> None:
        super().setUp()

        self.aas_identifier = live_tests_common.unique_identifier("aas")
        self.shell = aas_types.AssetAdministrationShell(
            id=self.aas_identifier,
            asset_information=aas_types.AssetInformation(
                asset_kind=aas_types.AssetKind.INSTANCE,
                global_asset_id=f"urn:example:asset:{uuid.uuid4()}",
            ),
            submodels=[_submodel_reference(self.submodel_identifier)],
        )
        aas_repository.post_asset_administration_shell(
            self.aas_repository_server, self.shell
        )
        self.addCleanup(self._delete_shell_if_exists)

        self.aas_server = _endpoint(
            self.aas_repository_server, "shells", self.aas_identifier
        )

    def _delete_shell_if_exists(self) -> None:
        with contextlib.suppress(errors.NotFound):
            aas_repository.delete_asset_administration_shell_by_id(
                self.aas_repository_server, self.aas_identifier
            )

    def test_the_shell(self) -> None:
        self.assertEqual(
            _jsonable(self.shell),
            _jsonable(aas.get_asset_administration_shell(self.aas_server)),
        )
        self.assertEqual(
            _jsonable(
                aas_repository.get_asset_administration_shell_by_id_reference(
                    self.aas_repository_server, self.aas_identifier
                )
            ),
            _jsonable(aas.get_asset_administration_shell_reference(self.aas_server)),
        )

    def test_put_replaces_the_shell(self) -> None:
        changed = aas_types.AssetAdministrationShell(
            id=self.aas_identifier,
            id_short="changed",
            asset_information=self.shell.asset_information,
            submodels=self.shell.submodels,
        )
        aas.put_asset_administration_shell(self.aas_server, changed)
        self.assertEqual(
            "changed",
            aas_repository.get_asset_administration_shell_by_id(
                self.aas_repository_server, self.aas_identifier
            ).id_short,
        )

    def test_asset_information(self) -> None:
        changed = aas_types.AssetInformation(
            asset_kind=aas_types.AssetKind.INSTANCE,
            global_asset_id=f"urn:example:asset:{uuid.uuid4()}",
        )
        aas.put_asset_information(self.aas_server, changed)
        self.assertEqual(
            changed.global_asset_id,
            aas.get_asset_information(self.aas_server).global_asset_id,
        )

    def test_submodel_references(self) -> None:
        page = aas.get_all_submodel_references(self.aas_server)
        self.assertEqual(
            [_jsonable(_submodel_reference(self.submodel_identifier))],
            [_jsonable(reference) for reference in page.over_result_or_empty()],
        )

        other = live_tests_common.unique_identifier("sm")
        aas.post_submodel_reference(self.aas_server, _submodel_reference(other))
        self.assertEqual(
            2,
            len(
                list(
                    aas.get_all_submodel_references(
                        self.aas_server
                    ).over_result_or_empty()
                )
            ),
        )

        aas.delete_submodel_reference(self.aas_server, other)
        self.assertEqual(
            1,
            len(
                list(
                    aas.get_all_submodel_references(
                        self.aas_server
                    ).over_result_or_empty()
                )
            ),
        )

    def test_thumbnail(self) -> None:
        content = b"\x89PNG\r\n\x1a\nthumbnail"
        aas.put_thumbnail(
            self.aas_server,
            content,
            file_name="thumbnail.png",
            content_type="image/png",
        )
        with aas.get_thumbnail(self.aas_server) as download:
            self.assertEqual(content, b"".join(download.iter_chunks()))

        aas.delete_thumbnail(self.aas_server)
        with self.assertRaises(errors.NotFound), aas.get_thumbnail(self.aas_server):
            pass

    def test_reads_of_the_submodel_give_the_same_as_the_submodel_api(self) -> None:
        self.assertEqual(
            _jsonable(submodel.get_submodel(self.submodel_server)),
            _jsonable(
                aas.get_submodel_by_id(self.aas_server, self.submodel_identifier)
            ),
        )
        self.assertEqual(
            submodel.get_submodel_value_only(self.submodel_server),
            aas.get_submodel_by_id_value_only(
                self.aas_server, self.submodel_identifier
            ),
        )
        self.assertEqual(
            _jsonable(submodel.get_all_submodel_elements(self.submodel_server)),
            _jsonable(
                aas.get_all_submodel_elements(self.aas_server, self.submodel_identifier)
            ),
        )

    def test_writes_of_the_submodel(self) -> None:
        aas.put_submodel_by_id(
            self.aas_server,
            self.submodel_identifier,
            aas_types.Submodel(
                id=self.submodel_identifier,
                id_short=self.submodel_instance.id_short,
                submodel_elements=[_int_property("speed", "8")],
            ),
        )
        self.assertEqual(8.0, self.value_of("speed"))

        aas.patch_submodel_element_value_by_path_value_only(
            self.aas_server,
            self.submodel_identifier,
            "speed",
            _int_property("speed", "9"),
        )
        self.assertEqual(9.0, self.value_of("speed"))

        aas.post_submodel_element(
            self.aas_server, self.submodel_identifier, _int_property("pressure", "7")
        )
        self.assertEqual(7.0, self.value_of("pressure"))

        aas.delete_submodel_element_by_path(
            self.aas_server, self.submodel_identifier, "pressure"
        )
        with self.assertRaises(errors.NotFound):
            self.value_of("pressure")

    def test_endpoint_of_an_unknown_shell_is_not_found(self) -> None:
        unknown = _endpoint(
            self.aas_repository_server,
            "shells",
            live_tests_common.unique_identifier("aas"),
        )
        with self.assertRaises(errors.NotFound):
            aas.get_asset_administration_shell(unknown)


if __name__ == "__main__":
    unittest.main()
