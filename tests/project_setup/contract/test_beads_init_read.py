"""What the real bd does with a prefix and with config keys, which the shim in shims.py mirrors.

The install tests run against a shim bd (shims.FAKE_BD). These cases fail
when the real bd stops behaving as the shim assumes: `bd init --prefix`
keeps the prefix out of config.yaml (it lives in metadata.json),
`bd config set dolt.K` writes K nested under dolt:, and the prefix cannot
be set through `bd config set`. Never run with --shared-server: the shared
dolt server is the user's.
"""

import json
import subprocess
from dataclasses import dataclass

from project_setup.scripts import real_bd_env


@dataclass(frozen=True)
class Initialised:
    uncommented_issue_prefix: bool
    dolt_database: str


def real_bd(directory, *args):
    return subprocess.run(
        ["bd", *args],
        cwd=directory,
        env=real_bd_env(directory),
        capture_output=True,
        text=True,
        check=False,
    )


def fresh_dir(tmp_path):
    directory = tmp_path / "fresh"
    directory.mkdir()
    done = real_bd(directory, "init", "--prefix", "sh", "--non-interactive")
    assert done.returncode == 0, done.stderr
    return directory


def test_bd_init_with_a_prefix_keeps_it_out_of_config_yaml_and_names_the_database_after_it(
    real_bd_template, tmp_path
):
    directory = fresh_dir(tmp_path)
    config = (directory / ".beads" / "config.yaml").read_text()
    metadata = json.loads((directory / ".beads" / "metadata.json").read_text())

    got = Initialised(
        uncommented_issue_prefix=any(
            line.startswith("issue-prefix:") for line in config.splitlines()
        ),
        dolt_database=metadata["dolt_database"],
    )

    assert got == Initialised(uncommented_issue_prefix=False, dolt_database="sh")


def test_bd_config_set_of_a_dolt_key_writes_it_nested_under_dolt(
    real_bd_template, tmp_path
):
    directory = fresh_dir(tmp_path)

    real_bd(directory, "config", "set", "dolt.auto-commit", "on")

    config = (directory / ".beads" / "config.yaml").read_text()
    assert 'dolt:\n    auto-commit: "on"\n' in config


def test_bd_config_set_of_the_issue_prefix_is_refused(real_bd_template, tmp_path):
    directory = fresh_dir(tmp_path)

    done = real_bd(directory, "config", "set", "issue-prefix", "sh")

    assert done.returncode != 0
