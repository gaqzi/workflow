"""Resources only: the fake bd, a repo to run a script in, a real bd database."""
import json
import shutil
import subprocess
import sys

import pytest

from project_setup import fake_bd
from project_setup.scripts import env_without_beads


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
        json.dumps({"areas": {
            "api": {"loads": ["repo"], "rules": [], "dirs": ["api/"]},
            "web": {"loads": ["repo"], "rules": [], "dirs": ["web/"]},
        }}) + "\n"
    )
    return root


@pytest.fixture(scope="session")
def real_bd_initialised(tmp_path_factory):
    if shutil.which("bd") is None:
        pytest.fail("a real bd is required on PATH for the contract suite")
    directory = tmp_path_factory.mktemp("real-bd")
    subprocess.run(
        ["bd", "init", "--non-interactive"],
        cwd=directory, env=env_without_beads(), check=True, capture_output=True, text=True,
    )
    metadata = json.loads((directory / ".beads" / "metadata.json").read_text())
    assert metadata["dolt_mode"] == "embedded"
    return directory


@pytest.fixture(scope="session")
def real_bd_empty_export(real_bd_initialised):
    done = subprocess.run(
        ["bd", "export"],
        cwd=real_bd_initialised, env=env_without_beads(), check=True, capture_output=True, text=True,
    )
    return done.stdout


@pytest.fixture(scope="session")
def real_bd_dir(real_bd_initialised, real_bd_empty_export):
    # depends on the empty export so it is captured before any case creates a bead
    return real_bd_initialised
