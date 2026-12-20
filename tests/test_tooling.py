"""The toolchain the suite runs on."""

import sys


def test_the_pytest_session_runs_python_3_15():
    assert sys.version_info[:2] == (3, 15)
