#!/usr/bin/env python3

# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""
Start the servers with Docker Compose, run the live tests, and stop the servers.

Choose the target, the server under test, with ``--target``:

* ``basyx-go``, the Eclipse BaSyx Go components, which implement the API version 3.2,
  one service per API (default),
* ``faaast-3.1``, FA³ST Service of Fraunhofer IOSB, which implements the API
  version 3.1, all the APIs in one service, and
* ``aasx-server-3.1``, the Eclipse AASX Server, which implements the API version
  3.1, all the APIs in one service.

The tests of the APIs which a target does not serve are skipped, and so are
the tests of the features which are newer than the version of the API which
the target implements. The known bugs of the target are expected failures.
"""

import argparse
import os
import pathlib
import subprocess
import sys
import time
from typing import Final, Mapping, Sequence, Tuple

import requests

import dev_scripts.common as dev_scripts_common

_DOCKER_DIR: Final[pathlib.Path] = (
    dev_scripts_common.REPO_ROOT / "dev" / "live_tests" / "docker"
)

#: Docker Compose file which defines the servers of the BaSyx Go components
COMPOSE_FILE: Final[pathlib.Path] = _DOCKER_DIR / "docker-compose.yml"

#: Docker Compose file which defines FA³ST Service
FAAAST_COMPOSE_FILE: Final[pathlib.Path] = _DOCKER_DIR / "docker-compose.faaast.yml"

#: Docker Compose file which defines the AASX Server
AASX_SERVER_COMPOSE_FILE: Final[pathlib.Path] = (
    _DOCKER_DIR / "docker-compose.aasx-server.yml"
)

#: Environment variables with the base URLs of the services, as the live tests
#: read them
_URL_VARIABLES: Final[Tuple[str, ...]] = (
    "AAS_CLIENT3_2_LIVE_AAS_REPOSITORY_URL",
    "AAS_CLIENT3_2_LIVE_SUBMODEL_REPOSITORY_URL",
    "AAS_CLIENT3_2_LIVE_CONCEPT_DESCRIPTION_REPOSITORY_URL",
    "AAS_CLIENT3_2_LIVE_AAS_REGISTRY_URL",
    "AAS_CLIENT3_2_LIVE_SUBMODEL_REGISTRY_URL",
    "AAS_CLIENT3_2_LIVE_DISCOVERY_URL",
    "AAS_CLIENT3_2_LIVE_AASX_FILE_SERVER_URL",
    "AAS_CLIENT3_2_LIVE_AAS_ENVIRONMENT_URL",
)


def _wait_until_ready(url: str, timeout: float) -> None:
    """Poll :paramref:`url` until the server responds with 200."""
    deadline = time.monotonic() + timeout
    last_problem = "no attempt yet"

    while time.monotonic() < deadline:
        try:
            response = requests.get(url, timeout=5.0)
            if response.status_code == 200:
                return
            last_problem = f"status code {response.status_code}"
        except requests.RequestException as exception:
            last_problem = str(exception)

        time.sleep(1.0)

    raise TimeoutError(
        f"The server at {url} was not ready after {timeout} seconds: {last_problem}"
    )


def _run_tests(env: Mapping[str, str], repo_root: pathlib.Path) -> int:
    """Run the live tests with the base URLs and the target in :paramref:`env`."""
    print(f"Running the live tests against {env['AAS_CLIENT3_2_LIVE_TARGET']}...")
    return subprocess.call(
        [
            sys.executable,
            "-m",
            "unittest",
            "discover",
            "--start-directory",
            str(pathlib.Path("dev") / "live_tests"),
            "--verbose",
        ],
        env=env,
        cwd=repo_root,
    )


def _run_single_service(
    compose_file: pathlib.Path,
    port_variable: str,
    port: int,
    base_url: str,
    url_variables: Sequence[str],
    server: str,
    keep: bool,
    timeout: float,
) -> int:
    """
    Run the live tests against a server which serves all its APIs in one service.

    The base URLs of :paramref:`url_variables`, the APIs which the server serves,
    point to the same service; the tests of the other APIs are skipped.
    """
    repo_root = dev_scripts_common.REPO_ROOT
    compose = ["docker", "compose", "--file", str(compose_file)]

    env = os.environ.copy()
    env[port_variable] = str(port)
    env["AAS_CLIENT3_2_LIVE_TARGET"] = server
    for variable in _URL_VARIABLES:
        env.pop(variable, None)

    print(f"Starting {server}...")
    subprocess.check_call([*compose, "up", "--detach"], env=env, cwd=repo_root)

    try:
        print(f"Waiting for {server} at {base_url}...")
        _wait_until_ready(f"{base_url}/description", timeout)

        for variable in url_variables:
            env[variable] = base_url

        exit_code = _run_tests(env, repo_root)
    except Exception:
        subprocess.call([*compose, "logs", "--tail", "100"], env=env, cwd=repo_root)
        raise
    finally:
        if keep:
            print(
                f"Keeping {server} running; stop it with: "
                f"docker compose --file {compose_file} down --volumes"
            )
        else:
            print(f"Stopping {server}...")
            subprocess.call([*compose, "down", "--volumes"], env=env, cwd=repo_root)

    return exit_code


def main() -> int:
    """Execute the main routine."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--target",
        help="Target, the server under test",
        choices=["basyx-go", "faaast-3.1", "aasx-server-3.1"],
        default="basyx-go",
    )
    parser.add_argument(
        "--faaast_port",
        help="Port on the host where FA³ST Service is served",
        type=int,
        default=5020,
    )
    parser.add_argument(
        "--aasx_server_port",
        help="Port on the host where the AASX Server is served",
        type=int,
        default=5030,
    )
    parser.add_argument(
        "--port",
        help="Port on the host where the AAS Repository of BaSyx Go is served",
        type=int,
        default=5004,
    )
    parser.add_argument(
        "--submodel_repository_port",
        help="Port on the host where the Submodel Repository is served",
        type=int,
        default=5005,
    )
    parser.add_argument(
        "--concept_description_repository_port",
        help="Port on the host where the Concept Description Repository is served",
        type=int,
        default=5006,
    )
    parser.add_argument(
        "--aas_registry_port",
        help="Port on the host where the AAS Registry is served",
        type=int,
        default=5007,
    )
    parser.add_argument(
        "--submodel_registry_port",
        help="Port on the host where the Submodel Registry is served",
        type=int,
        default=5008,
    )
    parser.add_argument(
        "--discovery_port",
        help="Port on the host where the Discovery is served",
        type=int,
        default=5009,
    )
    parser.add_argument(
        "--aasx_file_server_port",
        help="Port on the host where the AASX File Server is served",
        type=int,
        default=5010,
    )
    parser.add_argument(
        "--aas_environment_port",
        help="Port on the host where the AAS Environment is served",
        type=int,
        default=5011,
    )
    parser.add_argument(
        "--keep",
        help="Keep the servers running after the tests, for example, for debugging",
        action="store_true",
    )
    parser.add_argument(
        "--timeout",
        help="Seconds to wait for the servers to become ready",
        type=float,
        default=180.0,
    )
    args = parser.parse_args()

    repo_root = dev_scripts_common.REPO_ROOT

    if args.target == "faaast-3.1":
        return _run_single_service(
            compose_file=FAAAST_COMPOSE_FILE,
            port_variable="FAAAST_PORT",
            port=args.faaast_port,
            base_url=f"http://localhost:{args.faaast_port}/api/v3.1",
            # NOTE (mristin):
            # FA³ST Service announces the profiles of the registries and of
            # the AASX File Server in its description, but does not serve their
            # paths ("no matching request mapper found"), so we do not test them.
            url_variables=[
                "AAS_CLIENT3_2_LIVE_AAS_REPOSITORY_URL",
                "AAS_CLIENT3_2_LIVE_SUBMODEL_REPOSITORY_URL",
                "AAS_CLIENT3_2_LIVE_CONCEPT_DESCRIPTION_REPOSITORY_URL",
                "AAS_CLIENT3_2_LIVE_DISCOVERY_URL",
                "AAS_CLIENT3_2_LIVE_AAS_ENVIRONMENT_URL",
            ],
            server=args.target,
            keep=args.keep,
            timeout=args.timeout,
        )

    if args.target == "aasx-server-3.1":
        return _run_single_service(
            compose_file=AASX_SERVER_COMPOSE_FILE,
            port_variable="AASX_SERVER_PORT",
            port=args.aasx_server_port,
            base_url=f"http://localhost:{args.aasx_server_port}",
            url_variables=_URL_VARIABLES,
            server=args.target,
            keep=args.keep,
            timeout=args.timeout,
        )

    compose = ["docker", "compose", "--file", str(COMPOSE_FILE)]

    env = os.environ.copy()
    env["AAS_CLIENT3_2_LIVE_TARGET"] = args.target
    env["AAS_REPOSITORY_PORT"] = str(args.port)
    env["SUBMODEL_REPOSITORY_PORT"] = str(args.submodel_repository_port)
    env["CONCEPT_DESCRIPTION_REPOSITORY_PORT"] = str(
        args.concept_description_repository_port
    )
    env["AAS_REGISTRY_PORT"] = str(args.aas_registry_port)
    env["SUBMODEL_REGISTRY_PORT"] = str(args.submodel_registry_port)
    env["DISCOVERY_PORT"] = str(args.discovery_port)
    env["AASX_FILE_SERVER_PORT"] = str(args.aasx_file_server_port)
    env["AAS_ENVIRONMENT_PORT"] = str(args.aas_environment_port)

    print("Starting the servers...")
    subprocess.check_call([*compose, "up", "--detach"], env=env, cwd=repo_root)

    try:
        aas_repository_url = f"http://localhost:{args.port}"
        submodel_repository_url = f"http://localhost:{args.submodel_repository_port}"
        concept_description_repository_url = (
            f"http://localhost:{args.concept_description_repository_port}"
        )
        aas_registry_url = f"http://localhost:{args.aas_registry_port}"
        submodel_registry_url = f"http://localhost:{args.submodel_registry_port}"
        discovery_url = f"http://localhost:{args.discovery_port}"
        aasx_file_server_url = f"http://localhost:{args.aasx_file_server_port}"
        aas_environment_url = f"http://localhost:{args.aas_environment_port}"

        print(f"Waiting for the AAS Repository at {aas_repository_url}...")
        _wait_until_ready(f"{aas_repository_url}/shells?limit=1", args.timeout)

        print(f"Waiting for the Submodel Repository at {submodel_repository_url}...")
        _wait_until_ready(f"{submodel_repository_url}/submodels?limit=1", args.timeout)

        print(
            f"Waiting for the Concept Description Repository "
            f"at {concept_description_repository_url}..."
        )
        _wait_until_ready(
            f"{concept_description_repository_url}/concept-descriptions?limit=1",
            args.timeout,
        )

        print(f"Waiting for the AAS Registry at {aas_registry_url}...")
        _wait_until_ready(f"{aas_registry_url}/shell-descriptors?limit=1", args.timeout)

        print(f"Waiting for the Submodel Registry at {submodel_registry_url}...")
        _wait_until_ready(
            f"{submodel_registry_url}/submodel-descriptors?limit=1", args.timeout
        )

        print(f"Waiting for the Discovery at {discovery_url}...")
        _wait_until_ready(f"{discovery_url}/lookup/shells?limit=1", args.timeout)

        print(f"Waiting for the AASX File Server at {aasx_file_server_url}...")
        _wait_until_ready(f"{aasx_file_server_url}/packages?limit=1", args.timeout)

        print(f"Waiting for the AAS Environment at {aas_environment_url}...")
        _wait_until_ready(f"{aas_environment_url}/description", args.timeout)

        env["AAS_CLIENT3_2_LIVE_AAS_REPOSITORY_URL"] = aas_repository_url
        env["AAS_CLIENT3_2_LIVE_SUBMODEL_REPOSITORY_URL"] = submodel_repository_url
        env["AAS_CLIENT3_2_LIVE_CONCEPT_DESCRIPTION_REPOSITORY_URL"] = (
            concept_description_repository_url
        )
        env["AAS_CLIENT3_2_LIVE_AAS_REGISTRY_URL"] = aas_registry_url
        env["AAS_CLIENT3_2_LIVE_SUBMODEL_REGISTRY_URL"] = submodel_registry_url
        env["AAS_CLIENT3_2_LIVE_DISCOVERY_URL"] = discovery_url
        env["AAS_CLIENT3_2_LIVE_AASX_FILE_SERVER_URL"] = aasx_file_server_url
        env["AAS_CLIENT3_2_LIVE_AAS_ENVIRONMENT_URL"] = aas_environment_url

        exit_code = _run_tests(env, repo_root)
    except Exception:
        subprocess.call([*compose, "logs", "--tail", "100"], env=env, cwd=repo_root)
        raise
    finally:
        if args.keep:
            print(
                f"Keeping the servers running; stop them with: "
                f"docker compose --file {COMPOSE_FILE} down --volumes"
            )
        else:
            print("Stopping the servers...")
            subprocess.call([*compose, "down", "--volumes"], env=env, cwd=repo_root)

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
