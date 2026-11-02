"""Every Python script in script/ is in the files ruff checks, black-box.

found_scripts and ruff_files are the real wiring: they list the regular
files directly in script/ and run the real ruff binary (`ruff check
--show-files`) from the root. Nothing is replaced. The rule itself is
tabled in test_ruff_coverage_unit.py, so this file holds only the two runs
that prove the wiring: the real repo, and copies of its pyproject.toml with
a script/newtool that no extend-include lists (the
"#!/usr/bin/env python3" row of the story), and with a script/newtool that
extend-include and extend-exclude both list (real ruff omits it, because
exclude wins). The file is small because the shebang, extension and exclude
cases are rows in the unit table.

Every test here runs the real ruff over files, so the whole module is marked
slow: it runs only in full mode (script/test --full, CI), not by default.
"""

import pytest

from project_setup.ruff_coverage import found_scripts, ruff_files, uncovered_scripts
from project_setup.scripts import REPO_ROOT

pytestmark = pytest.mark.slow


def uncovered_in(root):
    return uncovered_scripts(found_scripts(root), ruff_files(root))


def test_every_python_script_in_the_repo_is_in_ruffs_files():
    assert uncovered_in(REPO_ROOT) == []


def repo_with_newtool(tmp_path, pyproject_edit=lambda text: text):
    pyproject = (REPO_ROOT / "pyproject.toml").read_text()
    (tmp_path / "pyproject.toml").write_text(pyproject_edit(pyproject))
    (tmp_path / "script").mkdir()
    newtool = tmp_path / "script" / "newtool"
    newtool.write_text("#!/usr/bin/env python3\nx = 1\n")
    newtool.chmod(0o755)
    return tmp_path


def listing_newtool_in_include_and_exclude(pyproject):
    return pyproject.replace(
        'extend-include = ["script/context", "script/decisions"]',
        'extend-include = ["script/context", "script/decisions", "script/newtool"]',
    ).replace(
        'extend-exclude = [".claude", ',
        'extend-exclude = [".claude", "script/newtool", ',
    )


def test_an_unlisted_python_script_is_reported_by_its_path(tmp_path):
    repo = repo_with_newtool(tmp_path)

    assert uncovered_in(repo) == ["script/newtool"]


def test_a_script_both_included_and_excluded_is_reported_by_its_path(tmp_path):
    repo = repo_with_newtool(tmp_path, listing_newtool_in_include_and_exclude)

    assert uncovered_in(repo) == ["script/newtool"]
