"""cleanup-landed, black-box: the real script against a real git repo.

Each case builds a repo in a tmp dir (main holding "base", and branch
worktree-agent-3fa9 checked out in .claude/worktrees/agent-3fa9 with
"probe a" and "probe b" on top), runs the real script by path with
subprocess, and compares one Outcome: the exit code, the stdout lines, the
stderr needles found, and what is left of branches, worktrees, directories
and locks. The file is small because there is no lower layer: the script is
glue over git (ancestry, cherry, merge-tree, worktree remove, update-ref),
so its behaviour is only visible through git. Every scenario of the story
and every row of its tables is one test.

The lock reason fixture has the shape of a real Claude Code lock file
(.git/worktrees/<name>/locked), recorded from this repo's own agent
worktrees: "claude agent <agent id> (pid <n> start <date>)".
"""

import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "workflow"
    / "skills"
    / "dispatch"
    / "script"
    / "cleanup-landed"
)
AGENT = "worktree-agent-3fa9"
WT = ".claude/worktrees/agent-3fa9"
FEAT_WT = ".claude/worktrees/feature-feat"
HOLDER_LOCK = (
    WT,
    "claude agent agent-3fa9 (pid N start Sat Nov 28 15:18:14 2026)",
)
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
    stdout: tuple
    stderr_found: tuple
    branches: tuple
    moved: tuple
    worktrees: tuple
    dirs: tuple
    locks: tuple


def outcome(**overrides):
    """The default: AGENT landed, so its worktree and branch are gone."""
    clean = Outcome(
        exit_code=0,
        stdout=("removed " + AGENT,),
        stderr_found=(),
        branches=("main",),
        moved=(),
        worktrees=(),
        dirs=(),
        locks=(),
    )
    return replace(clean, **overrides)


def kept(**overrides):
    """Scenario: nothing was changed; AGENT, its worktree and dir remain."""
    unchanged = {
        "exit_code": 1,
        "stdout": (),
        "branches": ("main", AGENT),
        "worktrees": (WT,),
        "dirs": (WT,),
    }
    return outcome(**{**unchanged, **overrides})


def git(cwd, *args):
    done = subprocess.run(
        ["git", *args], cwd=cwd, env=ENV, capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def commit_file(cwd, name, text, subject):
    (Path(cwd) / name).write_text(text)
    git(cwd, "add", name)
    git(cwd, "commit", "-q", "-m", subject)


def add_agent(root, agent_id, subjects):
    """Branch worktree-agent-<id> in .claude/worktrees/agent-<id>, with commits."""
    path = root / ".claude" / "worktrees" / ("agent-" + agent_id)
    git(root, "worktree", "add", "-q", "-b", "worktree-agent-" + agent_id, str(path))
    for subject in subjects:
        commit_file(path, f"{agent_id}-{subject}.txt", subject, subject)
    return path


def repo(tmp_path):
    """main holds "base"; AGENT holds "probe a" and "probe b" in its worktree."""
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    commit_file(root, "base.txt", "base\n", "base")
    add_agent(root, "3fa9", ("probe a", "probe b"))
    return root


def worktree_of(root, agent_id="3fa9"):
    return root / ".claude" / "worktrees" / ("agent-" + agent_id)


def land_by_merge(root, branch=AGENT):
    git(root, "merge", "-q", "--no-edit", branch)


def land_by_rebase(root):
    commit_file(root, "moved.txt", "moved\n", "main moves on")
    git(root, "cherry-pick", AGENT + "~1", AGENT)


def land_by_rebase_then_edit(root):
    land_by_rebase(root)
    commit_file(root, "3fa9-probe a.txt", "probe a, edited\n", "main edits probe a")


def land_probe_a_only_by_rebase(root):
    commit_file(root, "moved.txt", "moved\n", "main moves on")
    git(root, "cherry-pick", AGENT + "~1")


def land_by_squash(root):
    commit_file(root, "moved.txt", "moved\n", "main moves on")
    git(root, "merge", "-q", "--squash", AGENT)
    git(root, "commit", "-q", "-m", "squash of probe a and probe b")


def lock_reason(pid):
    return f"claude agent agent-3fa9 (pid {pid} start Sat Nov 28 15:18:14 2026)"


def stopped_pid():
    child = subprocess.Popen([sys.executable, "-c", "pass"])
    child.wait()
    return child.pid


def lock_with_stopped_holder(root):
    git(root, "worktree", "lock", "--reason", lock_reason(stopped_pid()), WT)


def lock_with_live_holder(root):
    git(root, "worktree", "lock", "--reason", lock_reason(os.getpid()), WT)


def lock_with_unnamed_holder(root):
    git(root, "worktree", "lock", "--reason", "held by a session", WT)


def lock_without_reason(root):
    git(root, "worktree", "lock", WT)


def lock_that_cannot_be_read(root):
    lock_without_reason(root)
    lock_file = root / ".git" / "worktrees" / "agent-3fa9" / "locked"
    lock_file.write_text("held by a session")
    lock_file.chmod(0)


def feature_worktree(root):
    path = root / ".claude" / "worktrees" / "feature-feat"
    git(root, "worktree", "add", "-q", "-b", "feat", str(path))
    return path


def feature_worktree_directory(root):
    return feature_worktree(root)


def feature_worktree_subdirectory(root):
    path = feature_worktree(root) / "sub"
    path.mkdir()
    return path


def lock_reason_of(lock_file):
    """The lock's reason with its pid masked, so a literal can name it."""
    try:
        text = lock_file.read_text().strip()
    except OSError:
        return "<unreadable>"
    return re.sub(r"pid \d+", "pid N", text)


def snapshot(root):
    """Branch heads, and the registered worktrees, dirs and locks, as literals."""
    real = Path(os.path.realpath(root))
    heads = {}
    for line in git(
        root, "for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads"
    ).splitlines():
        name, sha = line.split(" ")
        heads[name] = sha
    worktrees, locks = [], []
    # Read from git's admin files: `git worktree list` itself fails on an
    # unreadable lock file, which one case below builds on purpose.
    admin_root = real / ".git" / "worktrees"
    for admin in sorted(admin_root.iterdir()) if admin_root.exists() else []:
        gitdir = (admin / "gitdir").read_text().strip()
        path = os.path.relpath(os.path.realpath(os.path.dirname(gitdir)), real)
        worktrees.append(path)
        if (admin / "locked").exists():
            locks.append((path, lock_reason_of(admin / "locked")))
    base = real / ".claude" / "worktrees"
    dirs = [
        os.path.relpath(p, real)
        for p in (sorted(base.iterdir()) if base.exists() else [])
        if p.is_dir()
    ]
    return heads, tuple(sorted(worktrees)), tuple(sorted(dirs)), tuple(sorted(locks))


def run_script(root, args, needles=(), cwd=None):
    before_heads, *_ = snapshot(root)
    done = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=cwd or root,
        env=ENV,
        capture_output=True,
        text=True,
        check=False,
    )
    heads, worktrees, dirs, locks = snapshot(root)
    return Outcome(
        exit_code=done.returncode,
        stdout=tuple(done.stdout.splitlines()),
        stderr_found=tuple(n for n in needles if n in done.stderr),
        branches=tuple(sorted(heads)),
        moved=tuple(
            sorted(n for n in heads if before_heads.get(n, heads[n]) != heads[n])
        ),
        worktrees=worktrees,
        dirs=dirs,
        locks=locks,
    )


def test_branch_merged_into_main_is_removed_with_its_worktree(tmp_path):
    root = repo(tmp_path)
    land_by_merge(root)

    assert run_script(root, [AGENT]) == outcome()


def test_rebased_branch_is_removed(tmp_path):
    root = repo(tmp_path)
    land_by_rebase(root)

    assert run_script(root, [AGENT]) == outcome()


def test_rebased_branch_whose_files_main_edited_since_is_removed(tmp_path):
    root = repo(tmp_path)
    land_by_rebase_then_edit(root)

    assert run_script(root, [AGENT]) == outcome()


def test_branch_with_only_some_commits_on_main_is_kept_and_names_the_rest(tmp_path):
    root = repo(tmp_path)
    land_probe_a_only_by_rebase(root)

    assert run_script(root, [AGENT], ("probe a", "probe b")) == kept(
        stdout=("unproven " + AGENT,), stderr_found=("probe b",)
    )


def test_squashed_branch_is_removed(tmp_path):
    root = repo(tmp_path)
    land_by_squash(root)

    assert run_script(root, [AGENT]) == outcome()


def test_locked_worktree_whose_holder_has_stopped_is_unlocked_and_removed(tmp_path):
    root = repo(tmp_path)
    land_by_merge(root)
    lock_with_stopped_holder(root)

    assert run_script(root, [AGENT]) == outcome()


def test_locked_worktree_whose_holder_is_alive_is_kept(tmp_path):
    root = repo(tmp_path)
    land_by_merge(root)
    lock_with_live_holder(root)

    assert run_script(root, [AGENT], ("locked",)) == kept(
        stdout=("in-use " + AGENT,), stderr_found=("locked",), locks=(HOLDER_LOCK,)
    )


LOCKS_WITH_UNKNOWN_HOLDER = [
    (lock_with_unnamed_holder, (WT, "held by a session")),
    (lock_without_reason, (WT, "")),
    (lock_that_cannot_be_read, (WT, "<unreadable>")),
]


@pytest.mark.parametrize(
    "lock, kept_lock",
    LOCKS_WITH_UNKNOWN_HOLDER,
    ids=["reason names no pid", "no reason", "lock file cannot be read"],
)
def test_lock_whose_holder_cannot_be_told_is_kept(tmp_path, lock, kept_lock):
    root = repo(tmp_path)
    land_by_merge(root)
    lock(root)

    assert run_script(root, [AGENT]) == kept(
        stdout=("in-use " + AGENT,), locks=(kept_lock,)
    )


def test_work_not_on_main_is_kept_and_named(tmp_path):
    root = repo(tmp_path)

    assert run_script(root, [AGENT], ("probe b",)) == kept(
        stdout=("unproven " + AGENT,), stderr_found=("probe b",)
    )


def test_worktree_with_uncommitted_changes_is_kept(tmp_path):
    root = repo(tmp_path)
    land_by_merge(root)
    (worktree_of(root) / "3fa9-probe a.txt").write_text("changed\n")

    assert run_script(root, [AGENT], ("--force",)) == kept(
        stdout=("refused " + AGENT,), stderr_found=("--force",)
    )


def test_stopped_lock_is_restored_when_git_refuses_to_remove_the_worktree(tmp_path):
    root = repo(tmp_path)
    land_by_merge(root)
    lock_with_stopped_holder(root)
    (worktree_of(root) / "3fa9-probe a.txt").write_text("changed\n")

    assert run_script(root, [AGENT], ("--force",)) == kept(
        stdout=("refused " + AGENT,),
        stderr_found=("--force",),
        locks=(HOLDER_LOCK,),
    )


def test_worktree_whose_directory_is_gone_leaves_no_record(tmp_path):
    root = repo(tmp_path)
    land_by_merge(root)
    shutil.rmtree(worktree_of(root))

    assert run_script(root, [AGENT]) == outcome()


def test_unknown_branch_is_reported_as_gone(tmp_path):
    root = repo(tmp_path)

    assert run_script(root, ["worktree-agent-0000"]) == kept(
        exit_code=0, stdout=("gone worktree-agent-0000",)
    )


def test_branch_merged_into_the_feature_branch_is_removed_with_into(tmp_path):
    root = repo(tmp_path)
    feature = feature_worktree(root)
    git(feature, "merge", "-q", "--ff-only", AGENT)

    assert run_script(root, ["--into", "feat", AGENT]) == outcome(
        branches=("feat", "main"),
        worktrees=(FEAT_WT,),
        dirs=(FEAT_WT,),
    )


def test_branch_only_rebased_onto_the_feature_branch_is_kept_with_into(tmp_path):
    root = repo(tmp_path)
    feature = feature_worktree(root)
    commit_file(feature, "feature.txt", "feature\n", "feature moves on")
    git(feature, "cherry-pick", AGENT + "~1", AGENT)

    assert run_script(root, ["--into", "feat", AGENT], ("is not on feat",)) == kept(
        stdout=("unproven " + AGENT,),
        stderr_found=("is not on feat",),
        branches=("feat", "main", AGENT),
        worktrees=(WT, FEAT_WT),
        dirs=(WT, FEAT_WT),
    )


@pytest.mark.parametrize(
    "start",
    [feature_worktree_directory, feature_worktree_subdirectory],
    ids=["feature worktree", "subdirectory of it"],
)
def test_run_from_another_worktree_removes_the_branch(tmp_path, start):
    root = repo(tmp_path)
    cwd = start(root)
    git(cwd, "merge", "-q", "--ff-only", AGENT)

    assert run_script(root, ["--into", "feat", AGENT], cwd=cwd) == outcome(
        branches=("feat", "main"),
        worktrees=(FEAT_WT,),
        dirs=(FEAT_WT,),
    )


def test_several_branches_in_one_call_are_each_cleaned_or_kept(tmp_path):
    root = repo(tmp_path)
    add_agent(root, "7c21", ("probe c",))
    add_agent(root, "9e04", ("probe d",))
    land_by_merge(root)
    land_by_merge(root, "worktree-agent-9e04")
    names = [AGENT, "worktree-agent-7c21", "worktree-agent-9e04"]

    assert run_script(root, names, ("probe c",)) == outcome(
        exit_code=1,
        stdout=(
            "removed " + AGENT,
            "unproven worktree-agent-7c21",
            "removed worktree-agent-9e04",
        ),
        stderr_found=("probe c",),
        branches=("main", "worktree-agent-7c21"),
        worktrees=(".claude/worktrees/agent-7c21",),
        dirs=(".claude/worktrees/agent-7c21",),
    )


def move_worktree_outside(root):
    elsewhere = root.parent / "elsewhere"
    git(root, "worktree", "move", WT, str(elsewhere))


REFUSALS = [
    ([], "usage"),
    ([AGENT, "-D"], "not a branch name"),
    ([AGENT, "a;b"], "not a branch name"),
    ([AGENT, "a..b"], "not a branch name"),
    ([AGENT, "main"], "refuses to delete main"),
    (["--into", AGENT, AGENT], "target is the branch itself"),
    (["--into", "nope", AGENT], "target nope not found"),
]


@pytest.mark.parametrize(
    "args, reason",
    REFUSALS,
    ids=[" ".join(args) or "no branch" for args, _ in REFUSALS],
)
def test_input_it_cannot_act_on_is_refused_before_any_write(tmp_path, args, reason):
    root = repo(tmp_path)
    land_by_merge(root)

    assert run_script(root, args, (reason,)) == kept(
        exit_code=2, stderr_found=(reason,)
    )


def test_branch_checked_out_outside_claude_worktrees_is_refused(tmp_path):
    root = repo(tmp_path)
    land_by_merge(root)
    move_worktree_outside(root)

    assert run_script(
        root, [AGENT], ("worktree is outside .claude/worktrees",)
    ) == kept(
        exit_code=2,
        stderr_found=("worktree is outside .claude/worktrees",),
        worktrees=("../elsewhere",),
        dirs=(),
    )


def test_run_from_inside_the_worktree_it_would_remove_is_refused(tmp_path):
    root = repo(tmp_path)
    land_by_merge(root)

    assert run_script(
        root, [AGENT], ("refuses to remove its own worktree",), cwd=worktree_of(root)
    ) == kept(exit_code=2, stderr_found=("refuses to remove its own worktree",))
