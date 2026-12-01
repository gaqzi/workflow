"""Contract: a real `claude --bg` session writes the transcripts dispatch-status looks for.

Needs the real `claude` on PATH, so it is marked `real_claude` and `slow`; the
human or the coordinator runs it once per feature (decision wf-hvf).
`script/test --full` skips it, and only an explicit `-m real_claude` runs it:

    uv run --frozen pytest tests/test_claude_transcripts_contract.py -m real_claude

It starts one background session in a git repo, asks it to run one
subagent, waits (bounded) for it to finish, then lists the files under the
projects dir with dispatch-status's own `projects_dir()` and
`transcript_paths(base)` and passes them to its `session_transcripts`. It
costs a few model calls. The session is always stopped and removed afterwards.

The repo is one fixed folder, `tmp/claude-contract-repo`, under the main
checkout's root (found from the git common dir, so every worktree shares it).
`claude` refuses a workspace the human has not trusted, so the human trusts
that folder once; each run empties it and re-inits it as a fresh repo, keeping
the folder itself so its trust stays. Untrusted, the test fails with the
command that trusts it.

It skips when `claude` is not on PATH. It must run outside the sandbox: inside it `claude agents` lists no pids and a
background session cannot start.
"""

import json
import os
import shutil
import subprocess
import time
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

import pytest
from dispatch_status_harness import GIT_IDENTITY

pytestmark = [pytest.mark.slow, pytest.mark.real_claude]

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "workflow/skills/majordomo/script/dispatch-status"
PROMPT = (
    "Use the Agent tool exactly once, to start one subagent whose whole task "
    "is to reply with the single word ok. Then reply with the single word done."
)
WAIT_SECONDS = 300
FINISHED = {"completed", "done", "failed", "stopped", "waiting"}


def dispatch_status_module():
    loader = SourceFileLoader("dispatch_status_under_test", str(SCRIPT))
    module = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


def listing(repo):
    result = subprocess.run(
        ["claude", "agents", "--json", "--all", "--cwd", str(repo)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def trusted_repo_folder():
    common = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    return Path(common).parent / "tmp" / "claude-contract-repo"


def fresh_repo(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for child in folder.iterdir():
        if child.is_dir() and not child.is_symlink():
            shutil.rmtree(child)
        else:
            child.unlink()
    return folder


def trust_command(folder):
    return f"mkdir -p {folder} && cd {folder} && git init -q && claude"


@pytest.fixture(scope="module")
def session(request):
    if "real_claude" not in request.config.getoption("-m"):
        pytest.skip("makes real model calls; run with -m real_claude")
    if shutil.which("claude") is None:
        pytest.skip("no claude on PATH")
    repo = fresh_repo(trusted_repo_folder())
    yield from started_session(repo)


def started_session(repo):
    env = {**os.environ, **GIT_IDENTITY}
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, env=env, check=True)
    subprocess.run(
        ["git", "commit", "-q", "--allow-empty", "-m", "first"],
        cwd=repo,
        env=env,
        check=True,
    )
    started = subprocess.run(
        [
            "claude",
            "--bg",
            "--model",
            "haiku",
            "--dangerously-skip-permissions",
            PROMPT,
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )
    assert "not trusted" not in started.stderr + started.stdout, (
        f"Run `{trust_command(repo)}`, accept the trust prompt, exit, then retry."
    )
    assert started.returncode == 0, started.stderr
    entry = None
    try:
        deadline = time.monotonic() + WAIT_SECONDS
        while time.monotonic() < deadline:
            entries = listing(repo)
            if entries and entries[0].get("state") in FINISHED:
                entry = entries[0]
                break
            time.sleep(2)
        assert entry is not None, f"the session did not finish in {WAIT_SECONDS}s"
        yield entry["sessionId"]
    finally:
        for entry in listing(repo):
            for command in ("stop", "rm"):
                subprocess.run(
                    ["claude", command, entry["id"]],
                    capture_output=True,
                    check=False,
                )


def test_a_session_and_its_subagent_write_transcripts_where_dispatch_status_looks(
    session,
):
    module = dispatch_status_module()

    found = module.session_transcripts(
        module.transcript_paths(module.projects_dir()), session
    )

    assert sorted(Path(path).parts[1:] for path in found) == sorted(
        [
            (f"{session}.jsonl",),
            (session, "subagents", found_agent(found)),
        ]
    )


def found_agent(found):
    """The subagent file name among the found paths, or '' when there is none."""
    names = [Path(path).name for path in found if "/subagents/" in path]
    return names[0] if names else ""
