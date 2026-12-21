"""script/test's quick and full modes, black-box: the real scripts, a stubbed uv.

The mode decides whether the slow tests run and whether their failure fails
the script; --include=<marker> runs the slow tests carrying a marker after
the quick run, as full mode runs its slow stage, and a name pytest does not
list under --markers is refused. Every case is one run compared as one
Outcome: the exit code, the pytest invocations the fake uv saw (the
third-party boundary, so reading its log is the only way to see them),
whether the skip line was printed, and stderr. The file is small because
script/test is a /bin/sh coordinator with no lower layer.
"""

import os
import subprocess
from dataclasses import dataclass, replace

import pytest

from project_setup import a
from project_setup.a.fmt_repo import PYTEST_CALLS

pytestmark = pytest.mark.slow

SKIP_LINE = "quick mode: skipped the slow tests"
FAST_RUN = "-m not slow"
SLOW_RUN = "-m slow -n 2"
MARKERS_QUERY = "--markers"
# what the fake pytest lists under --markers
REGISTERED = ("slow", "project_setup", "other_group")
USAGE = "usage: script/test [--quick|--full] [--include=<marker>]...\n"


@dataclass(frozen=True)
class Outcome:
    exit_code: int
    pytest_runs: list
    skipped_slow: bool
    error_output: str


def outcome(**overrides):
    full_and_green = Outcome(
        exit_code=0,
        pytest_runs=[FAST_RUN, SLOW_RUN],
        skipped_slow=False,
        error_output="",
    )
    return replace(full_and_green, **overrides)


def quick(**overrides):
    return outcome(**{"pytest_runs": [FAST_RUN], "skipped_slow": True, **overrides})


def refused(**overrides):
    return outcome(**{"exit_code": 2, "pytest_runs": [], **overrides})


def observe(*, slow_fails, args, ci, tmp_path):
    root = tmp_path / "repo"
    fake_bin = (
        a.fmt_repo()
        .with_recorded_pytest(slow_fails=slow_fails, markers=REGISTERED)
        .build(root)
    )
    env = {k: v for k, v in os.environ.items() if k != "CI"}
    env["PATH"] = f"{fake_bin}{os.pathsep}{env['PATH']}"
    env["FLAKE_DEV_SHELL"] = "skills-private"
    if ci:
        env["CI"] = "true"
    done = subprocess.run(
        ["sh", "script/test", *args],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    calls = root / PYTEST_CALLS
    return Outcome(
        exit_code=done.returncode,
        pytest_runs=calls.read_text().splitlines() if calls.exists() else [],
        skipped_slow=SKIP_LINE in done.stdout,
        error_output=done.stderr,
    )


CASES = [
    ("full mode, slow failing", True, ["--full"], False, outcome(exit_code=1)),
    ("CI with no argument, slow failing", True, [], True, outcome(exit_code=1)),
    ("full mode, slow passing", False, ["--full"], False, outcome()),
    ("quick flag under CI, slow failing", True, ["--quick"], True, quick()),
]


@pytest.mark.parametrize(
    "slow_fails, args, ci, want",
    [case[1:] for case in CASES],
    ids=[case[0] for case in CASES],
)
def test_the_mode_decides_whether_the_slow_tests_run(
    slow_fails, args, ci, want, tmp_path
):
    got = observe(slow_fails=slow_fails, args=args, ci=ci, tmp_path=tmp_path)

    assert got == want


def test_quick_mode_by_default_skips_the_slow_tests_so_their_failure_cannot_fail_it(
    tmp_path,
):
    got = observe(slow_fails=True, args=[], ci=False, tmp_path=tmp_path)

    assert got == quick()


INCLUDE_CASES = [
    pytest.param(
        False,
        ["--include=project_setup"],
        outcome(
            pytest_runs=[MARKERS_QUERY, FAST_RUN, "-m slow and (project_setup) -n 2"]
        ),
        id="quick mode then runs the slow tests carrying the included marker",
    ),
    pytest.param(
        False,
        ["--include=project_setup", "--include=other_group"],
        outcome(
            pytest_runs=[
                MARKERS_QUERY,
                FAST_RUN,
                "-m slow and (project_setup or other_group) -n 2",
            ]
        ),
        id="a repeated include adds each marker to the slow run",
    ),
    pytest.param(
        True,
        ["--include=project_setup"],
        outcome(
            exit_code=1,
            pytest_runs=[MARKERS_QUERY, FAST_RUN, "-m slow and (project_setup) -n 2"],
        ),
        id="an included slow test that fails fails the quick run",
    ),
    pytest.param(
        False,
        ["--full", "--include=project_setup"],
        outcome(pytest_runs=[MARKERS_QUERY, FAST_RUN, SLOW_RUN]),
        id="full mode checks the included marker and runs as without it",
    ),
    pytest.param(
        False,
        ["--include=no_such_group"],
        refused(
            pytest_runs=[MARKERS_QUERY],
            error_output="script/test: unknown marker: no_such_group"
            " (register it in pyproject.toml)\n",
        ),
        id="a marker pytest does not list is refused before any test runs",
    ),
    pytest.param(
        False,
        ["--include=other-group"],
        outcome(
            pytest_runs=[MARKERS_QUERY, FAST_RUN, "-m slow and (other_group) -n 2"]
        ),
        id="a hyphenated area name selects the slow tests of its underscore marker",
    ),
    pytest.param(
        False,
        ["--include=no-such-group"],
        refused(
            pytest_runs=[MARKERS_QUERY],
            error_output="script/test: unknown marker: no_such_group"
            " (register it in pyproject.toml)\n",
        ),
        id="a hyphenated name with no registered marker is refused before any test runs",
    ),
    pytest.param(
        False,
        ["--include=other-group;slow"],
        refused(error_output=USAGE),
        id="a hyphenated name carrying a piece of an expression is refused as usage",
    ),
    pytest.param(
        False,
        ["--include=not slow"],
        refused(error_output=USAGE),
        id="an include that is not a marker name is refused as usage",
    ),
    pytest.param(
        False,
        ["--quick", "--full"],
        refused(error_output=USAGE),
        id="two modes are refused as usage",
    ),
]


@pytest.mark.parametrize("slow_fails, args, want", INCLUDE_CASES)
def test_include_runs_the_registered_slow_groups_after_the_quick_run(
    slow_fails, args, want, tmp_path
):
    got = observe(slow_fails=slow_fails, args=args, ci=False, tmp_path=tmp_path)

    assert got == want
