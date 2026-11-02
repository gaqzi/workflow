"""Resources only: the fake bd, a repo to run a script in, a real bd database.

Requesting real_bd_template or real_bd_dir is the only way into the real-bd
run: the `real_bd` marker is set automatically on every case that uses
either, never by hand.
"""

import json
import shutil
import subprocess
import sys

import pytest

from project_setup import a, fake_bd
from project_setup.scripts import real_bd_env


@pytest.fixture(scope="session")
def fake_bin(tmp_path_factory):
    bin_dir = tmp_path_factory.mktemp("fake-bin")
    bd = bin_dir / "bd"
    with open(fake_bd.__file__) as source:
        bd.write_text(f"#!{sys.executable}\n" + source.read())
    bd.chmod(0o755)
    # pins the copied script's `#!/usr/bin/env python3` to the session's interpreter
    (bin_dir / "python3").symlink_to(sys.executable)
    return bin_dir


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    (root / "script").mkdir(parents=True)
    (root / ".beads").mkdir()
    (root / ".beads" / "workflow-project-areas.json").write_text(
        a.areas_file("api", "web")
    )
    return root


def pytest_collection_modifyitems(items):
    # every case that uses a real bd database is marked, so the suite can split on it
    for item in items:
        if "real_bd_template" in item.fixturenames:
            item.add_marker(pytest.mark.real_bd)


@pytest.fixture(scope="session")
def real_bd_template(tmp_path_factory):
    """One embedded `bd init` per session (so per xdist worker), copied for every case.

    Requesting this fixture, directly or through real_bd_dir, is the only way
    into the real-bd run: it marks the case `real_bd` automatically.
    """
    if shutil.which("bd") is None:
        pytest.fail("a real bd is required on PATH for the contract suite")
    directory = tmp_path_factory.mktemp("real-bd-template")
    subprocess.run(
        ["bd", "init", "--non-interactive"],
        cwd=directory,
        env=real_bd_env(directory),
        check=True,
        capture_output=True,
        text=True,
    )
    metadata = json.loads((directory / ".beads" / "metadata.json").read_text())
    assert metadata["dolt_mode"] == "embedded"
    assert (directory / ".beads" / "embeddeddolt" / metadata["dolt_database"]).is_dir()
    return directory


@pytest.fixture
def real_bd_dir(real_bd_template, tmp_path):
    """A copy of the initialised database for the case alone: cases share nothing and may run in parallel.

    Requesting this fixture is the only way into the real-bd run: it marks the
    case `real_bd` automatically.
    """
    directory = tmp_path / "real-bd"
    shutil.copytree(real_bd_template, directory)
    return directory


@pytest.fixture
def real_bd_empty_export(real_bd_dir):
    done = subprocess.run(
        ["bd", "export"],
        cwd=real_bd_dir,
        env=real_bd_env(real_bd_dir),
        check=True,
        capture_output=True,
        text=True,
    )
    return done.stdout
