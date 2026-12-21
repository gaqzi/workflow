"""The flake guard of script/bump, session-cost, weekly-review and test, black-box.

Each guard is one line of glue that re-runs the script through nix develop
unless FLAKE_DEV_SHELL is skills-private, so there is no logic beneath it to
unit-test and its cases live here: the real script, copied into a temporary
repo, run as a process with a fake nix as the only tool on PATH, as
tests/test_bootstrap_blackbox.py does for script/bootstrap. The fake logs
its working directory and arguments, one line per call, and exits 0. Each
test compares one whole Run: exit code, stderr and the log.
"""

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
PLUGIN = "workflow/.claude-plugin/plugin.json"
MARKETPLACE = ".claude-plugin/marketplace.json"
PLUGIN_1_6_0 = '{\n  "name": "workflow",\n  "version": "1.6.0"\n}\n'
MARKETPLACE_1_6_0 = (
    '{\n  "name": "gaqzi--private",\n  "plugins": [\n    {\n'
    '      "name": "workflow",\n      "version": "1.6.0"\n    }\n  ]\n}\n'
)
IN_SHELL = {"FLAKE_DEV_SHELL": "skills-private", "IN_NIX_SHELL": "impure"}
OTHER_SHELL = {"FLAKE_DEV_SHELL": "bjornstack", "IN_NIX_SHELL": "impure"}


@dataclass(frozen=True)
class Run:
    code: int = 0
    stderr: str = ""
    calls: tuple = ()


def run(**overrides):
    return replace(Run(), **overrides)


def no_nix(script):
    return (
        f"{script}: nix not found; install it from https://nixos.org/download"
        " and enable flakes\n"
    )


def launch(tmp_path, script, args, *, env, nix_installed=True, from_root=False):
    """Run the real script from a copy in a temp repo; PATH holds only the fake nix."""
    root = (tmp_path / "repo").resolve()
    (root / "script").mkdir(parents=True)
    name = script.split("/")[-1]
    shutil.copy2(REPO / script, root / script)
    if env.get("FLAKE_DEV_SHELL") == "skills-private":
        (root / "tools").symlink_to(REPO / "tools")
    for path, text in ((PLUGIN, PLUGIN_1_6_0), (MARKETPLACE, MARKETPLACE_1_6_0)):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text)
    somewhere = (tmp_path / "somewhere").resolve()
    somewhere.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    os.symlink(shutil.which("dirname"), bin_dir / "dirname")
    log = tmp_path / "calls"
    log.touch()
    if nix_installed:
        nix = bin_dir / "nix"
        nix.write_text(
            "#!/bin/sh\n"
            f'printf "%s" "$(pwd -P)" >>"{log}"\n'
            f'for a in "$@"; do printf " %s" "$a" >>"{log}"; done\n'
            f'echo >>"{log}"\n'
        )
        nix.chmod(0o755)
    command = ["/bin/sh"] if name == "test" else [sys.executable]
    done = subprocess.run(
        [*command, str(root / script), *args],
        cwd=root if from_root else somewhere,
        env={"PATH": str(bin_dir), **env},
        capture_output=True,
        text=True,
        check=False,
    )

    def named(text):
        return text.replace(str(root), "<root>").replace(str(somewhere), "<somewhere>")

    calls = tuple(named(line) for line in log.read_text().splitlines())
    return root, Run(done.returncode, named(done.stderr), calls)


@pytest.mark.parametrize(
    ("script", "env", "args", "from_root", "want"),
    [
        pytest.param(
            "script/bump",
            {},
            ["patch"],
            False,
            "<somewhere> develop <root> -c <root>/script/bump patch",
            id="bump with the shell unset",
        ),
        pytest.param(
            "script/session-cost",
            OTHER_SHELL,
            ["--help", "a b"],
            False,
            "<somewhere> develop <root> -c <root>/script/session-cost --help a b",
            id="session-cost from another project's shell",
        ),
        pytest.param(
            "script/weekly-review",
            {},
            ["--help"],
            False,
            "<somewhere> develop <root> -c <root>/script/weekly-review --help",
            id="weekly-review with the shell unset",
        ),
        pytest.param(
            "script/test",
            {},
            ["--include=project_setup"],
            False,
            "<root> develop -c script/test --include=project_setup",
            id="test with the shell unset runs from the root",
        ),
        pytest.param(
            "script/test",
            OTHER_SHELL,
            ["--quick"],
            True,
            "<root> develop -c script/test --quick",
            id="test from another project's shell",
        ),
    ],
)
def test_outside_the_shell_a_script_reruns_through_nix_develop(
    tmp_path, script, env, args, from_root, want
):
    _, got = launch(tmp_path, script, args, env=env, from_root=from_root)

    assert got == run(calls=(want,))


@pytest.mark.parametrize(
    ("script", "args", "status", "stderr"),
    [
        pytest.param(
            "script/bump",
            [],
            2,
            "usage: script/bump major|minor|patch\n",
            id="bump without a part",
        ),
        pytest.param("script/session-cost", ["--help"], 0, "", id="session-cost help"),
        pytest.param(
            "script/weekly-review", ["--help"], 0, "", id="weekly-review help"
        ),
        pytest.param(
            "script/test",
            ["--bogus"],
            2,
            "usage: script/test [--quick|--full] [--include=<marker>]...\n",
            id="test with a bad flag",
        ),
    ],
)
def test_inside_the_shell_a_script_runs_directly_without_nix(
    tmp_path, script, args, status, stderr
):
    _, got = launch(tmp_path, script, args, env=IN_SHELL)

    assert got == run(code=status, stderr=stderr)


@pytest.mark.parametrize(
    ("script", "args"),
    [
        pytest.param("script/bump", ["patch"], id="bump"),
        pytest.param("script/session-cost", ["--help"], id="session-cost"),
        pytest.param("script/weekly-review", ["--help"], id="weekly-review"),
        pytest.param("script/test", ["--quick"], id="test"),
    ],
)
def test_outside_the_shell_without_nix_a_script_refuses_before_doing_anything(
    tmp_path, script, args
):
    _, got = launch(
        tmp_path, script, args, env={"IN_NIX_SHELL": "impure"}, nix_installed=False
    )

    assert got == run(code=1, stderr=no_nix(script))


def test_inside_the_shell_without_nix_bump_moves_both_manifests_to_the_next_patch(
    tmp_path,
):
    root, done = launch(
        tmp_path, "script/bump", ["patch"], env=IN_SHELL, nix_installed=False
    )
    got = (
        done,
        json.loads((root / PLUGIN).read_text())["version"],
        json.loads((root / MARKETPLACE).read_text())["plugins"][0]["version"],
    )
    assert got == (run(), "1.6.1", "1.6.1")
