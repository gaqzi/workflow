"""script/bootstrap, black-box: the real script run by sh from outside the repo.

The script is glue (find nix, re-run through the dev shell, check bd, sync
uv), so its cases live here: there is no logic beneath them to unit-test.
Each test copies it into a temporary repo and runs it with a PATH of stub
tools and a real dirname. A stub logs its cwd and arguments, one line per
call, and exits 0 only for the one call the test allowed; any other call
exits 99. Each test compares one value: the exit code, stderr and the log.
"""

import os
import shutil
import subprocess
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "script" / "bootstrap"
NO_NIX = (
    "bootstrap: nix not found; install it from https://nixos.org/download"
    " and enable flakes\n"
)
NO_BD = "bootstrap: bd not found; install it (https://github.com/steveyegge/beads)\n"


@dataclass(frozen=True)
class Run:
    code: int = 0
    stderr: str = ""
    calls: tuple = ("<root> uv sync --locked",)


def run(**overrides):
    return replace(Run(), **overrides)


def bootstrap(tmp_path, tools, env):
    """Run the script with these stub tools ({name: allowed args}) on PATH."""
    root = tmp_path / "repo"
    (root / "script").mkdir(parents=True)
    shutil.copy(SCRIPT, root / "script" / "bootstrap")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    os.symlink(shutil.which("dirname"), bin_dir / "dirname")
    log = tmp_path / "calls"
    log.touch()
    for name, allowed in tools.items():
        stub = bin_dir / name
        stub.write_text(
            "#!/bin/sh\n"
            f'echo "$(pwd -P) {name} $*" >>"{log}"\n'
            f'[ "$*" = "{allowed}" ] || exit 99\n'
        )
        stub.chmod(0o755)
    done = subprocess.run(
        ["/bin/sh", str(root / "script" / "bootstrap")],
        cwd=tmp_path,
        env={"PATH": str(bin_dir), **env},
        capture_output=True,
        text=True,
        check=False,
    )
    real_root = str(root.resolve())
    calls = tuple(
        line.replace(real_root, "<root>", 1) for line in log.read_text().splitlines()
    )
    return Run(code=done.returncode, stderr=done.stderr, calls=calls)


IN_SHELL = {"FLAKE_DEV_SHELL": "skills-private", "IN_NIX_SHELL": "impure"}
ALL_TOOLS = {"nix": "develop -c script/bootstrap", "bd": "", "uv": "sync --locked"}


def test_inside_the_shell_it_syncs_the_locked_dependencies_from_the_root(tmp_path):
    assert bootstrap(tmp_path, ALL_TOOLS, IN_SHELL) == run()


def test_without_nix_it_prints_the_install_hint_and_calls_nothing(tmp_path):
    assert bootstrap(tmp_path, {}, {}) == run(code=1, stderr=NO_NIX, calls=())


@pytest.mark.parametrize(
    "env",
    [
        pytest.param({"IN_NIX_SHELL": "impure"}, id="outside any project's shell"),
        pytest.param(
            {"IN_NIX_SHELL": "impure", "FLAKE_DEV_SHELL": "bjornstack"},
            id="inside another project's shell",
        ),
    ],
)
def test_outside_its_shell_it_reruns_itself_through_nix_develop(tmp_path, env):
    want = run(calls=("<root> nix develop -c script/bootstrap",))

    assert bootstrap(tmp_path, ALL_TOOLS, env) == want


def test_inside_the_shell_without_bd_it_prints_the_install_hint(tmp_path):
    tools = {"nix": "develop -c script/bootstrap", "uv": "sync --locked"}

    assert bootstrap(tmp_path, tools, IN_SHELL) == run(code=1, stderr=NO_BD, calls=())
