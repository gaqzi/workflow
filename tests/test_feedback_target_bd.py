"""The feedback skill's target-bd wrapper: bd run in the target repo, as nobody.

Black-box and slow: each test runs scripts/target-bd as a subprocess with a
fake `bd` first on PATH. The fake prints its working directory, its arguments
and its environment as JSON. The wrapper holds only glue (cd, unset, exec), so
the cases live here and not in a unit layer: there is no logic beneath them.
Each test compares one value: the fake's report, cut down to the cwd, the
args and the environment variables the test names.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow

WRAPPER = (
    Path(__file__).resolve().parent.parent
    / "workflow/skills/feedback/scripts/target-bd"
)

IDENTITY = {
    "BEADS_ACTOR": "quinn",
    "BD_ACTOR": "quinn",
    "GIT_AUTHOR_NAME": "Quinn Marlowe",
    "GIT_AUTHOR_EMAIL": "quinn@home.example",
    "GIT_AUTHOR_DATE": "2020-01-01T00:00:00",
    "GIT_COMMITTER_NAME": "Quinn Marlowe",
    "GIT_COMMITTER_EMAIL": "quinn@home.example",
    "GIT_COMMITTER_DATE": "2020-01-01T00:00:00",
    "EMAIL": "quinn@home.example",
    "GIT_CONFIG_COUNT": "1",
    "GIT_CONFIG_KEY_0": "user.name",
    "GIT_CONFIG_VALUE_0": "Quinn Marlowe",
    "GIT_CONFIG_GLOBAL": "/home/quinn/.gitconfig",
    "GIT_CONFIG_SYSTEM": "/etc/gitconfig",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_PARAMETERS": "'user.name=Quinn Marlowe'",
    "GIT_DIR": "/home/quinn/.git",
    "GIT_WORK_TREE": "/home/quinn",
    "GIT_COMMON_DIR": "/home/quinn/.git",
    "BEADS_DIR": "/home/quinn/.beads",
    "BEADS_DB": "/home/quinn/.beads/quinn.db",
    "BD_DB": "/home/quinn/.beads/quinn.db",
    "BD_SOCKET": "/home/quinn/.beads/bd.sock",
    "BEADS_DOLT_PORT": "3307",
}


def target_bd(tmp_path, args=("list",), env=None, repo=None, cwd=None):
    """Run the wrapper and report what the fake bd saw: cwd, args, env."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "bd"
    fake.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "print(json.dumps({'cwd': os.path.realpath(os.getcwd()),"
        " 'args': sys.argv[1:], 'env': dict(os.environ)}))\n"
    )
    fake.chmod(0o755)
    target = tmp_path / "target"
    target.mkdir()
    full_env = {
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(tmp_path / "home"),
        "FEEDBACK_REPO": str(target if repo is None else repo),
        **(env or {}),
    }
    return subprocess.run(
        ["sh", str(WRAPPER), *args],
        env=full_env,
        capture_output=True,
        text=True,
        cwd=cwd,
        check=False,
    ), target


def report(tmp_path, names=(), **kwargs):
    done, target = target_bd(tmp_path, **kwargs)
    seen = json.loads(done.stdout)
    return {
        "cwd": seen["cwd"],
        "args": seen["args"],
        "env": {n: seen["env"].get(n) for n in names},
    }, target


def test_a_plain_call_runs_bd_in_the_target_with_its_arguments(tmp_path):
    seen, target = report(tmp_path, args=("list", "--json"))

    assert seen == {
        "cwd": os.path.realpath(target),
        "args": ["list", "--json"],
        "env": {},
    }


def test_the_wrapper_is_executable(tmp_path):
    assert os.access(WRAPPER, os.X_OK)


@pytest.mark.parametrize("name", sorted(IDENTITY))
def test_an_identity_variable_does_not_reach_bd(tmp_path, name):
    seen, _ = report(tmp_path, names=[name], env=IDENTITY)

    assert seen["env"] == {name: None}


@pytest.mark.parametrize(
    "name",
    [
        "GIT_CONFIG_KEY_7",
        "GIT_FUTURE_SETTING",
        "BEADS_FUTURE_SETTING",
        "BD_FUTURE_SETTING",
    ],
)
def test_an_unlisted_variable_with_a_git_beads_or_bd_prefix_does_not_reach_bd(
    tmp_path, name
):
    seen, _ = report(tmp_path, names=[name], env={name: "set"})

    assert seen["env"] == {name: None}


def test_other_variables_pass_through_to_bd(tmp_path):
    seen, target = report(
        tmp_path,
        names=["HOME", "FEEDBACK_REPO", "USER", "BDX_KEEP", "MY_GIT_X"],
        env={"USER": "quinn", "BDX_KEEP": "kept", "MY_GIT_X": "also kept"},
    )

    assert seen["env"] == {
        "HOME": str(tmp_path / "home"),
        "FEEDBACK_REPO": str(target),
        "USER": "quinn",
        "BDX_KEEP": "kept",
        "MY_GIT_X": "also kept",
    }


def target_bd_by_default(tmp_path):
    """Run the wrapper with FEEDBACK_REPO unset and HOME under tmp_path.

    The fake bd prints its working directory, so no output means no bd run.
    """
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "bd"
    fake.write_text(
        f"#!{sys.executable}\nimport os\nprint(os.path.realpath(os.getcwd()))\n"
    )
    fake.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if k != "FEEDBACK_REPO"}
    env.update(PATH=f"{bin_dir}{os.pathsep}{env['PATH']}", HOME=str(tmp_path / "home"))

    return subprocess.run(
        ["sh", str(WRAPPER)], env=env, capture_output=True, text=True, check=False
    )


def test_the_target_defaults_to_the_workflow_repo_under_home(tmp_path):
    repo = tmp_path / "home" / "workspace" / "workflow"
    repo.mkdir(parents=True)

    done = target_bd_by_default(tmp_path)

    assert done.stdout.strip() == os.path.realpath(repo)


def test_only_the_old_checkout_exits_non_zero_naming_the_new_one(tmp_path):
    workspace = tmp_path / "home" / "workspace"
    (workspace / "skills--private").mkdir(parents=True)

    done = target_bd_by_default(tmp_path)

    assert (
        done.returncode != 0,
        done.stdout,
        str(workspace / "workflow") in done.stderr,
    ) == (True, "", True)


def test_a_missing_target_directory_exits_non_zero_without_running_bd(tmp_path):
    done, _ = target_bd(tmp_path, repo=tmp_path / "nowhere")

    assert (done.returncode != 0, done.stdout, "nowhere" in done.stderr) == (
        True,
        "",
        True,
    )


def test_cdpath_does_not_add_output_when_the_target_is_relative(tmp_path):
    done, _ = target_bd(
        tmp_path,
        repo="target",
        env={"CDPATH": str(tmp_path)},
        cwd=tmp_path,
    )

    assert (
        len(done.stdout.splitlines()),
        json.loads(done.stdout.splitlines()[-1])["cwd"],
    ) == (
        1,
        os.path.realpath(tmp_path / "target"),
    )
