"""Solitary unit tests of the rule that decides which scripts ruff skips.

uncovered_scripts(scripts, ruff_files) is pure: `scripts` maps the path of
each regular file directly in script/ to its first line, and
`ruff_files` is the paths ruff reports for the project. It returns the
paths of Python scripts (no extension, a python shebang) that ruff does not
list, sorted.
The state under test is the pair of arguments; a call spreads it.
"""

import pytest

from project_setup.ruff_coverage import uncovered_scripts


def inputs(**overrides):
    clean = {
        "scripts": {"script/newtool": "#!/usr/bin/env python3"},
        "ruff_files": ["script/newtool"],
    }
    return {**clean, **overrides}


def test_a_python_script_that_ruff_lists_is_not_reported():
    assert uncovered_scripts(**inputs()) == []


@pytest.mark.parametrize(
    "arguments, want",
    [
        pytest.param(
            inputs(ruff_files=[]),
            ["script/newtool"],
            id="an unlisted env python3 script is reported",
        ),
        pytest.param(
            inputs(
                scripts={"script/newtool": "#!/usr/bin/env python"},
                ruff_files=[],
            ),
            ["script/newtool"],
            id="an unlisted env python script is reported",
        ),
        pytest.param(
            inputs(
                scripts={"script/newtool": "#!/usr/bin/python3"},
                ruff_files=[],
            ),
            ["script/newtool"],
            id="an unlisted absolute-path python3 script is reported",
        ),
        pytest.param(
            inputs(
                scripts={"script/newtool": "#!/bin/sh"},
                ruff_files=[],
            ),
            [],
            id="an unlisted shell script is not reported",
        ),
        pytest.param(
            inputs(
                scripts={"script/helper.py": "#!/usr/bin/env python3"},
                ruff_files=[],
            ),
            [],
            id="an unlisted script with an extension is not reported",
        ),
        pytest.param(
            inputs(ruff_files=["script/context", "tests/test_tooling.py"]),
            ["script/newtool"],
            id="a python script missing from a non-empty ruff list is reported (as when extend-exclude drops it)",
        ),
    ],
)
def test_reports_the_python_scripts_missing_from_ruffs_files(arguments, want):
    assert uncovered_scripts(**arguments) == want
