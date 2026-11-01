"""Resources only: the fake bd, a repo to run a script in, a real bd database."""
import json
import os
import shutil
import subprocess
import sys

import pytest

from project_setup import fake_bd


@pytest.fixture(scope="session")
def fake_bin(tmp_path_factory):
    bin_dir = tmp_path_factory.mktemp("fake-bin")
    bd = bin_dir / "bd"
    with open(fake_bd.__file__) as source:
        bd.write_text(f"#!{sys.executable}\n" + source.read())
    bd.chmod(0o755)
    (bin_dir / "python3").symlink_to(sys.executable)
    return bin_dir


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    (root / "script").mkdir(parents=True)
    (root / ".beads").mkdir()
    (root / ".beads" / "workflow-project-areas.json").write_text(
        json.dumps({"api": ["api"], "web": ["web"]}) + "\n"
    )
    return root


@pytest.fixture(scope="session")
def real_bd_dir(tmp_path_factory):
    if shutil.which("bd") is None:
        pytest.fail("a real bd is required on PATH for the contract suite")
    directory = tmp_path_factory.mktemp("real-bd")
    env = {k: v for k, v in os.environ.items() if not k.startswith("BEADS_")}
    subprocess.run(
        ["bd", "init", "--non-interactive"],
        cwd=directory, env=env, check=True, capture_output=True, text=True,
    )
    metadata = json.loads((directory / ".beads" / "metadata.json").read_text())
    assert metadata["dolt_mode"] == "embedded"
    return directory
