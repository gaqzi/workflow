"""script/test's quick and full modes, black-box: the real scripts, a stubbed uv.

The mode decides whether the slow tests run and whether their failure fails
the script. Every case is one run compared as one Outcome: the exit code, the
pytest invocations the fake uv saw (the third-party boundary, so reading its
log is the only way to see them), and whether the skip line was printed. The
file is small because script/test is a /bin/sh coordinator with no lower layer.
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


@dataclass(frozen=True)
class Outcome:
    exit_code: int
    pytest_runs: list
    skipped_slow: bool


def outcome(**overrides):
    full_and_green = Outcome(
        exit_code=0, pytest_runs=[FAST_RUN, SLOW_RUN], skipped_slow=False
    )
    return replace(full_and_green, **overrides)


def quick(**overrides):
    return outcome(pytest_runs=[FAST_RUN], skipped_slow=True, **overrides)


def observe(*, slow_fails, args, ci, tmp_path):
    root = tmp_path / "repo"
    fake_bin = a.fmt_repo().with_recorded_pytest(slow_fails=slow_fails).build(root)
    env = {k: v for k, v in os.environ.items() if k != "CI"}
    env["PATH"] = f"{fake_bin}{os.pathsep}{env['PATH']}"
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
    return Outcome(
        exit_code=done.returncode,
        pytest_runs=(root / PYTEST_CALLS).read_text().splitlines(),
        skipped_slow=SKIP_LINE in done.stdout,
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
