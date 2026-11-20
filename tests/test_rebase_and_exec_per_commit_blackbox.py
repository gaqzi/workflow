"""rebase-and-exec-per-commit, black-box: the real script against a real git repo.

Each case builds a repo in a tmp dir (base commit on "main", branch "S" with
"probe a" and "probe b" on top), runs the real script by path with
subprocess, and compares one Outcome. The file is small because there is no
lower layer: the script is glue over `git rebase --exec` and `git rebase
--abort`, so its behaviour is only visible through git. Every scenario of
the story and every row of its refusal outline is one test.

"A rebase that stops for another reason" uses a failing prepare-commit-msg
hook that rejects the message of "probe b". Verified by experiment with git
2.53: an empty commit does not stop `git rebase --exec`, and a hook only
fires when the pick creates a commit, so that case rebases onto a second
base commit "B2" that does not conflict, which makes git re-commit each pick.
"""

import os
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "workflow"
    / "skills"
    / "dispatch"
    / "script"
    / "rebase-and-exec-per-commit"
)
SUBJECTS = ("probe a", "probe b")
FAIL_ON_PROBE_B = 'test "$(git log -1 --format=%s)" != "probe b"'
# Fails once b.txt exists, which only "probe b" adds; its text never names the
# subject, so a stderr needle "probe b" can only come from the script.
FAIL_WHERE_B_EXISTS = "test ! -e b.txt"
ENV = {
    **os.environ,
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_SYSTEM": os.devnull,
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
}


@dataclass(frozen=True)
class Outcome:
    exit_code: int
    branch: str
    head_unchanged: bool
    subjects: tuple
    rebase_in_progress: bool
    tracked_status: str
    passed: tuple
    stderr_found: tuple
    stdout_found: tuple


def outcome(**overrides):
    clean = Outcome(
        exit_code=0,
        branch="S",
        head_unchanged=True,
        subjects=("base", "base lib", "probe a", "probe b"),
        rebase_in_progress=False,
        tracked_status="",
        passed=("probe a", "probe b"),
        stderr_found=(),
        stdout_found=(),
    )
    return replace(clean, **overrides)


def git(root, *args):
    done = subprocess.run(
        ["git", *args], cwd=root, env=ENV, capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def commit_file(root, name, text, subject):
    (root / name).write_text(text)
    git(root, "add", name)
    git(root, "commit", "-q", "-m", subject)


def repo(tmp_path, *, probe_b_file="b.txt"):
    """main holds "base"; S holds "probe a" then "probe b" on top of it."""
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    commit_file(root, "a.txt", "line\n", "base")
    commit_file(root, "lib.txt", "old\n", "base lib")
    git(root, "checkout", "-q", "-b", "S")
    commit_file(root, "a.txt", "line changed by a\n", "probe a")
    commit_file(root, probe_b_file, "b\n", "probe b")
    return root


def run_script(root, args, needles, stdout_needles=()):
    before = git(root, "rev-parse", "HEAD")
    done = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=root,
        env=ENV,
        capture_output=True,
        text=True,
        check=False,
    )
    return observe(root, before, done, needles, stdout_needles)


def observe(root, before, done, needles, stdout_needles=()):
    def state_dir(name):
        return root / git(root, "rev-parse", "--git-path", name)

    stdout_lines = done.stdout.split("\n")
    return Outcome(
        exit_code=done.returncode,
        branch=git(root, "rev-parse", "--abbrev-ref", "HEAD"),
        head_unchanged=git(root, "rev-parse", "HEAD") == before,
        subjects=tuple(git(root, "log", "--format=%s", "--reverse").split("\n")),
        rebase_in_progress=state_dir("rebase-merge").exists()
        or state_dir("rebase-apply").exists(),
        tracked_status=subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no"],
            cwd=root,
            env=ENV,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.rstrip("\n"),
        passed=tuple(
            s
            for s in SUBJECTS
            if any("passed" in line and s in line for line in stdout_lines)
        ),
        stderr_found=tuple(n for n in needles if n in done.stderr),
        stdout_found=tuple(n for n in stdout_needles if n in done.stdout),
    )


def conflicting_base(root):
    git(root, "checkout", "-q", "main")
    git(root, "checkout", "-q", "-b", "B2")
    commit_file(root, "a.txt", "line changed by B2\n", "B2")
    git(root, "checkout", "-q", "S")


def compatible_base(root):
    git(root, "checkout", "-q", "main")
    git(root, "checkout", "-q", "-b", "B2")
    commit_file(root, "other.txt", "other\n", "B2")
    git(root, "checkout", "-q", "S")


def moved_base(root):
    git(root, "checkout", "-q", "main")
    commit_file(root, "other.txt", "other\n", "moved")
    git(root, "checkout", "-q", "S")


def stopping_hook(root):
    hook = root / ".git" / "hooks" / "prepare-commit-msg"
    hook.write_text('#!/bin/sh\n! grep -q "probe b" "$1"\n')
    hook.chmod(0o755)


def test_every_commit_passes_and_the_branch_keeps_both_commits_on_top_of_the_base(
    tmp_path,
):
    root = repo(tmp_path)

    assert run_script(root, ["main", "true"], ()) == outcome()


def test_second_commit_failing_exits_1_names_it_and_restores_the_branch(tmp_path):
    root = repo(tmp_path)

    assert run_script(root, ["main", FAIL_WHERE_B_EXISTS], ("probe b",)) == outcome(
        exit_code=1, passed=("probe a",), stderr_found=("probe b",)
    )


def test_conflict_on_replay_exits_3_names_the_commit_and_restores_the_branch(tmp_path):
    root = repo(tmp_path)
    conflicting_base(root)

    assert run_script(root, ["B2", "true"], ("probe a",)) == outcome(
        exit_code=3, passed=(), stderr_found=("probe a",)
    )


def test_rebase_stopping_for_another_reason_exits_3_and_restores_the_branch(tmp_path):
    root = repo(tmp_path)
    compatible_base(root)
    stopping_hook(root)

    assert run_script(root, ["B2", "true"], ()) == outcome(
        exit_code=3, passed=("probe a",)
    )


def test_success_onto_a_base_that_moved_leaves_the_branch_rebased_onto_it(tmp_path):
    root = repo(tmp_path)
    moved_base(root)

    assert run_script(root, ["main", "true"], ()) == outcome(
        head_unchanged=False,
        subjects=("base", "base lib", "moved", "probe a", "probe b"),
    )


def test_refactor_made_after_the_behaviour_lands_in_that_order(tmp_path):
    root = repo(tmp_path, probe_b_file="lib.txt")

    assert run_script(root, ["main", "true"], ()) == outcome()


def test_untracked_files_are_ignored(tmp_path):
    root = repo(tmp_path)
    (root / "scratch.txt").write_text("untracked\n")

    assert run_script(root, ["main", "true"], ()) == outcome()


def test_run_after_an_interrupted_one_is_refused_and_leaves_the_rebase_alone(tmp_path):
    root = repo(tmp_path)
    subprocess.run(
        ["git", "rebase", "--exec", "false", "main"],
        cwd=root,
        env=ENV,
        capture_output=True,
        check=False,
    )

    assert run_script(
        root, ["main", "script/test"], ("rebase in progress", "git rebase --abort")
    ) == outcome(
        exit_code=2,
        branch="HEAD",
        rebase_in_progress=True,
        subjects=("base", "base lib", "probe a"),
        passed=(),
        stderr_found=("rebase in progress", "git rebase --abort"),
    )


def dirty_tracked_file(root):
    (root / "lib.txt").write_text("edited\n")


def detached_at_probe_b(root):
    git(root, "checkout", "-q", "--detach", "S")


def unchanged(root):
    pass


def reset_to_base(root):
    git(root, "reset", "-q", "--hard", "main")


def unrelated_history(root):
    git(root, "checkout", "-q", "--orphan", "unrelated")
    git(root, "rm", "-q", "-rf", ".")
    commit_file(root, "x.txt", "x\n", "X")
    git(root, "checkout", "-q", "S")


def rebase_already_started(root):
    subprocess.run(
        ["git", "rebase", "--exec", "false", "main"],
        cwd=root,
        env=ENV,
        capture_output=True,
        check=False,
    )


REFUSALS = [
    (
        "a tracked file with an uncommitted change",
        dirty_tracked_file,
        ["main", "script/test"],
        "working tree has changes",
        {"tracked_status": " M lib.txt"},
    ),
    (
        "HEAD detached at probe b",
        detached_at_probe_b,
        ["main", "script/test"],
        "not on a branch",
        {"branch": "HEAD"},
    ),
    (
        "unknown base",
        unchanged,
        ["nosuchref", "script/test"],
        "unknown base nosuchref",
        {},
    ),
    ("no command", unchanged, ["main"], "usage", {}),
    ("empty command", unchanged, ["main", ""], "empty command", {}),
    (
        "S reset to the base",
        reset_to_base,
        ["main", "script/test"],
        "no commits on top of main",
        {"subjects": ("base", "base lib")},
    ),
    (
        "base sharing no history with S",
        unrelated_history,
        ["unrelated", "script/test"],
        "unrelated shares no history with S",
        {},
    ),
    (
        "a rebase already in progress",
        rebase_already_started,
        ["main", "script/test"],
        "rebase in progress",
        {
            "branch": "HEAD",
            "rebase_in_progress": True,
            "subjects": ("base", "base lib", "probe a"),
        },
    ),
]


@pytest.mark.parametrize(
    "state,args,reason,expected",
    [row[1:] for row in REFUSALS],
    ids=[row[0] for row in REFUSALS],
)
def test_input_it_cannot_act_on_is_refused_before_any_git_write(
    tmp_path, state, args, reason, expected
):
    root = repo(tmp_path)
    state(root)

    assert run_script(root, args, (reason,)) == outcome(
        exit_code=2, passed=(), stderr_found=(reason,), **expected
    )


def interrupted_run(tmp_path, sig):
    root = repo(tmp_path)
    marker = tmp_path / "marker"
    before = git(root, "rev-parse", "HEAD")
    command = f'if [ "$(git log -1 --format=%s)" = "probe b" ]; then touch {marker}; sleep 30; fi'
    proc = subprocess.Popen(
        [sys.executable, str(SCRIPT), "main", command],
        cwd=root,
        env=ENV,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    deadline = time.time() + 15
    while not marker.exists() and time.time() < deadline:
        time.sleep(0.05)
    assert marker.exists(), "the script never ran the command on probe b"
    proc.send_signal(sig)
    try:
        proc.wait(timeout=20)
    finally:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    time.sleep(0.2)
    done = subprocess.CompletedProcess([], proc.returncode, "", "")
    return observe(root, before, done, ())


@pytest.mark.parametrize(
    "sig", [signal.SIGTERM, signal.SIGINT], ids=["SIGTERM", "SIGINT"]
)
def test_run_interrupted_by_a_signal_restores_the_branch_and_leaves_no_rebase(
    tmp_path, sig
):
    got = interrupted_run(tmp_path, sig)

    assert replace(got, exit_code=0, passed=()) == outcome(passed=())


# The words are split by empty quotes so the command's own text, which the
# script and git both echo, does not contain what the tests look for.
DIAGNOSTIC_COMMAND = (
    'echo DIAG-ON-""STDERR >&2; echo DIAG-ON-""STDOUT; ' + FAIL_ON_PROBE_B
)


def test_failing_command_output_on_stderr_reaches_the_caller_on_stderr(tmp_path):
    root = repo(tmp_path)

    assert run_script(
        root, ["main", DIAGNOSTIC_COMMAND], ("DIAG-ON-STDERR",)
    ) == outcome(exit_code=1, passed=("probe a",), stderr_found=("DIAG-ON-STDERR",))


def test_failing_command_output_on_stdout_reaches_the_caller_on_stdout(tmp_path):
    root = repo(tmp_path)

    assert run_script(
        root, ["main", DIAGNOSTIC_COMMAND], (), ("DIAG-ON-STDOUT",)
    ) == outcome(exit_code=1, passed=("probe a",), stdout_found=("DIAG-ON-STDOUT",))


def test_conflict_detail_from_git_reaches_the_caller_on_stderr(tmp_path):
    root = repo(tmp_path)
    conflicting_base(root)

    assert run_script(root, ["B2", "true"], ("a.txt",)) == outcome(
        exit_code=3, passed=(), stderr_found=("a.txt",)
    )


def linked_worktree(tmp_path):
    """The same repo, with S checked out in a linked worktree (.git is a file)."""
    root = repo(tmp_path)
    git(root, "checkout", "-q", "main")
    linked = tmp_path / "linked"
    git(root, "worktree", "add", "-q", str(linked), "S")
    return linked


def test_linked_worktree_every_commit_passes(tmp_path):
    root = linked_worktree(tmp_path)

    assert run_script(root, ["main", "true"], ()) == outcome()


def test_linked_worktree_second_commit_failing_exits_1_and_restores_the_branch(
    tmp_path,
):
    root = linked_worktree(tmp_path)

    assert run_script(root, ["main", FAIL_WHERE_B_EXISTS], ("probe b",)) == outcome(
        exit_code=1, passed=("probe a",), stderr_found=("probe b",)
    )


def test_linked_worktree_rebase_already_in_progress_is_refused(tmp_path):
    root = linked_worktree(tmp_path)
    rebase_already_started(root)

    assert run_script(
        root, ["main", "script/test"], ("rebase in progress",)
    ) == outcome(
        exit_code=2,
        branch="HEAD",
        rebase_in_progress=True,
        subjects=("base", "base lib", "probe a"),
        passed=(),
        stderr_found=("rebase in progress",),
    )


@pytest.mark.skipif(os.geteuid() == 0, reason="chmod does not restrict root")
def test_linked_worktree_where_git_cannot_create_rebase_state_exits_4_and_leaves_the_branch(
    tmp_path,
):
    root = linked_worktree(tmp_path)
    admin_dir = Path(git(root, "rev-parse", "--absolute-git-dir"))
    admin_dir.chmod(0o555)

    try:
        observed = run_script(root, ["main", "true"], ("could not create temporary",))
    finally:
        admin_dir.chmod(0o755)

    assert observed == outcome(
        exit_code=4, passed=(), stderr_found=("could not create temporary",)
    )
