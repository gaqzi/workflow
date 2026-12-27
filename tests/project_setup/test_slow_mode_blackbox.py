"""script/test, black-box: the real script, a stand-in script/fmt, a stubbed uv.

script/test runs script/fmt first, with the CI value it was started with, and
a failing fmt fails the run without stopping the suite. The mode decides
whether the slow tests run and whether their failure fails the script;
--include=<marker> runs the slow tests carrying a marker after the quick run,
as full mode runs its slow stage, and a name pytest does not list under
--markers is refused. Every case is one run compared as one Outcome: the exit
code, the script/fmt and pytest invocations in order (both are boundaries, so
reading their shared log is the only way to see them), whether the skip line
and the fmt failure were printed, and stderr. The file is small because
script/test is a /bin/sh coordinator with no lower layer.
"""

import os
import subprocess
from dataclasses import dataclass, replace

import pytest

from project_setup import a
from project_setup.a.fmt_repo import SCRIPT_TEST_RUNS

pytestmark = pytest.mark.slow

SKIP_LINE = "quick mode: skipped the slow tests"
FMT_FAILED = "FAIL fmt"
FMT_RUN = "script/fmt CI=<unset>"
FMT_RUN_CI_TRUE = "script/fmt CI=true"
FMT_RUN_CI_1 = "script/fmt CI=1"
FAST_RUN = "-m not slow"
SLOW_RUN = "-m slow -n 2"
MARKERS_QUERY = "--markers"
# what the fake pytest lists under --markers
REGISTERED = ("slow", "project_setup", "other_group")
USAGE = "usage: script/test [--quick|--full] [--include=<marker>]...\n"


@dataclass(frozen=True)
class Outcome:
    exit_code: int
    runs: list
    skipped_slow: bool
    fmt_failed: bool
    error_output: str


def outcome(**overrides):
    full_and_green = Outcome(
        exit_code=0,
        runs=[FMT_RUN, FAST_RUN, SLOW_RUN],
        skipped_slow=False,
        fmt_failed=False,
        error_output="",
    )
    return replace(full_and_green, **overrides)


def quick(**overrides):
    return outcome(
        **{"runs": [FMT_RUN, FAST_RUN], "skipped_slow": True, **overrides},
    )


def refused(**overrides):
    return outcome(**{"exit_code": 2, "runs": [], **overrides})


def observe(*, args, tmp_path, slow_fails=False, ci=None, fmt_exits=0):
    root = tmp_path / "repo"
    fake_bin = (
        a.fmt_repo()
        .with_stand_in_fmt(exits=fmt_exits)
        .with_recorded_pytest(slow_fails=slow_fails, markers=REGISTERED)
        .build(root)
    )
    env = {k: v for k, v in os.environ.items() if k != "CI"}
    env["PATH"] = f"{fake_bin}{os.pathsep}{env['PATH']}"
    env["FLAKE_DEV_SHELL"] = "skills-private"
    if ci is not None:
        env["CI"] = ci
    done = subprocess.run(
        ["sh", "script/test", *args],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    runs = root / SCRIPT_TEST_RUNS
    return Outcome(
        exit_code=done.returncode,
        runs=runs.read_text().splitlines() if runs.exists() else [],
        skipped_slow=SKIP_LINE in done.stdout,
        fmt_failed=FMT_FAILED in done.stdout.splitlines(),
        error_output=done.stderr,
    )


CASES = [
    ("full mode, slow failing", True, ["--full"], None, outcome(exit_code=1)),
    (
        "CI with no argument, slow failing",
        True,
        [],
        "true",
        outcome(exit_code=1, runs=[FMT_RUN_CI_TRUE, FAST_RUN, SLOW_RUN]),
    ),
    ("full mode, slow passing", False, ["--full"], None, outcome()),
    (
        "quick flag under CI, slow failing",
        True,
        ["--quick"],
        "1",
        quick(runs=[FMT_RUN_CI_1, FAST_RUN]),
    ),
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
    got = observe(slow_fails=True, args=[], tmp_path=tmp_path)

    assert got == quick()


@pytest.mark.parametrize(
    "fmt_exits, ci, want",
    [
        pytest.param(
            1,
            None,
            quick(exit_code=1, fmt_failed=True),
            id="fmt exiting 1 is reported, pytest runs, the run exits 1",
        ),
        pytest.param(
            2,
            None,
            quick(exit_code=1, fmt_failed=True),
            id="fmt exiting 2 is reported, pytest runs, the run exits 1",
        ),
        pytest.param(
            1,
            "true",
            outcome(
                exit_code=1,
                runs=[FMT_RUN_CI_TRUE, FAST_RUN, SLOW_RUN],
                fmt_failed=True,
            ),
            id="under CI a failing fmt alone fails a run whose slow tests pass",
        ),
    ],
)
def test_a_failing_fmt_fails_the_run_after_the_suite(fmt_exits, ci, want, tmp_path):
    got = observe(fmt_exits=fmt_exits, ci=ci, args=[], tmp_path=tmp_path)

    assert got == want


INCLUDE_CASES = [
    pytest.param(
        False,
        ["--include=project_setup"],
        outcome(
            runs=[
                MARKERS_QUERY,
                FMT_RUN,
                FAST_RUN,
                "-m slow and (project_setup) -n 2",
            ]
        ),
        id="quick mode then runs the slow tests carrying the included marker",
    ),
    pytest.param(
        False,
        ["--include=project_setup", "--include=other_group"],
        outcome(
            runs=[
                MARKERS_QUERY,
                FMT_RUN,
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
            runs=[
                MARKERS_QUERY,
                FMT_RUN,
                FAST_RUN,
                "-m slow and (project_setup) -n 2",
            ],
        ),
        id="an included slow test that fails fails the quick run",
    ),
    pytest.param(
        False,
        ["--full", "--include=project_setup"],
        outcome(runs=[MARKERS_QUERY, FMT_RUN, FAST_RUN, SLOW_RUN]),
        id="full mode checks the included marker and runs as without it",
    ),
    pytest.param(
        False,
        ["--include=no_such_group"],
        refused(
            runs=[MARKERS_QUERY],
            error_output="script/test: unknown marker: no_such_group"
            " (register it in pyproject.toml)\n",
        ),
        id="a marker pytest does not list is refused before any test runs",
    ),
    pytest.param(
        False,
        ["--include=other-group"],
        outcome(
            runs=[MARKERS_QUERY, FMT_RUN, FAST_RUN, "-m slow and (other_group) -n 2"]
        ),
        id="a hyphenated area name selects the slow tests of its underscore marker",
    ),
    pytest.param(
        False,
        ["--include=no-such-group"],
        refused(
            runs=[MARKERS_QUERY],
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
    got = observe(slow_fails=slow_fails, args=args, tmp_path=tmp_path)

    assert got == want
