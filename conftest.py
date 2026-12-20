"""Clear the git variables a parent git process exports, for every test.

`git rebase --exec script/test` runs the suite with GIT_DIR set, so a
git call a test makes in a temporary directory finds the outer repo
instead of none. Many tests shell out to git (directly, through bd, or
through the code under test), some from session fixtures and setUpClass,
so the variables are cleared once here, when pytest loads this file and
before any fixture or test runs, rather than in each test.
"""

import os

import pytest

GIT_REPO_VARIABLES = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX")

for name in GIT_REPO_VARIABLES:
    os.environ.pop(name, None)


def pytest_collection_modifyitems(config, items):
    """Skip every real_claude test unless -m names real_claude (decision wf-hvf).

    script/test --full runs `-m slow`, which selects them too; they need real
    Claude Code state or make real model calls, so they run only when asked.
    """
    if "real_claude" in config.getoption("-m"):
        return
    skip = pytest.mark.skip(reason="needs real Claude Code; run with -m real_claude")
    for item in items:
        if "real_claude" in item.keywords:
            item.add_marker(skip)
