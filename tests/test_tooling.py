"""The toolchain the suite runs on."""

import sys


def test_the_pytest_session_runs_python_3_9_6():
    assert sys.version_info[:3] == (3, 9, 6)
