# SPDX-FileCopyrightText: 2026 aas-client3.2-python AUTHORS
#
# SPDX-License-Identifier: MIT

"""Run all tests and re-record the golden data."""

import argparse
import os
import pathlib
import shutil
import subprocess
import sys

import dev_scripts.common as dev_scripts_common


def main() -> int:
    """Execute the main routine."""
    parser = argparse.ArgumentParser(description=__doc__)
    _ = parser.parse_args()

    repo_root = pathlib.Path(os.path.realpath(__file__)).parent.parent.parent

    env = os.environ.copy()
    env[dev_scripts_common.record_mode_variable()] = "1"

    test_data_dir = dev_scripts_common.TEST_DATA_DIR
    if test_data_dir.exists():
        for path in test_data_dir.iterdir():
            if (
                path.is_dir()
                and path.name not in dev_scripts_common.NON_RECORDED_TEST_DATA_DIRS
            ):
                print(f"Deleting {path} ...")
                shutil.rmtree(path)

    print("Running and re-recording all tests...")
    subprocess.check_call(
        [
            sys.executable,
            "-m",
            "coverage",
            "run",
            "--source",
            str(dev_scripts_common.MODULE_DIR),
            "-m",
            "unittest",
            "discover",
            "--start-directory",
            "dev/tests",
        ],
        cwd=repo_root,
        env=env,
    )
    print("Re-recorded.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
