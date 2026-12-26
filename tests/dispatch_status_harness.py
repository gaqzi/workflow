"""Shared harness of the dispatch-status and dispatch-watch black-box tests.

Graduated from tests/test_dispatch_status_blackbox.py when the second file
needed the same nouns: a listing of agents as `claude agents --json --all`
prints it, a status file, a ledger directory, and a git command with an
identity.
"""

import json
import os
import subprocess
from datetime import datetime
from pathlib import Path

RECORDING = Path(__file__).resolve().parent / "fixtures/claude_agents.json"
JOB_RECORDS = Path(__file__).resolve().parent / "fixtures/job_records.json"

GIT_IDENTITY = {
    "GIT_AUTHOR_NAME": "Quinn",
    "GIT_AUTHOR_EMAIL": "quinn@example.test",
    "GIT_COMMITTER_NAME": "Quinn",
    "GIT_COMMITTER_EMAIL": "quinn@example.test",
}


def agents_listing(*overrides):
    """A listing from the recorded entries, one override dict per entry.

    Each override sets id, sessionId, state and pid; a pid of None leaves the
    key out, as the real tool does for a stopped agent.
    """
    recorded = json.loads(RECORDING.read_text())
    listing = []
    for entry, override in zip(recorded, overrides):
        merged = {**entry, **override}
        if merged.get("pid", 0) is None:
            del merged["pid"]
        listing.append(merged)
    return listing


def jobs_dir_from_recording(root):
    """A jobs dir of the recorded job records, one `<name>/state.json` each.

    tests/fixtures/job_records.json maps a directory name to the record in it;
    tests/test_job_record_contract.py checks that shape against the real
    ~/.claude/jobs.
    """
    for name, record in json.loads(JOB_RECORDS.read_text()).items():
        (root / name).mkdir(parents=True)
        (root / name / "state.json").write_text(json.dumps(record))
    return root


def status_file(epic, session, state, story=None, extra_lines=()):
    lines = [f"epic: {epic}", f"session: {session}", f"state: {state}"]
    if story:
        lines.append(f"story: {story}")
    lines += ["questions: 0", "written: 2026-11-20T10:00", *extra_lines]
    return "\n".join(lines) + "\n"


def record_file(
    unit,
    session,
    standing,
    state,
    step=None,
    waiting_on="human",
    why="1 questions",
    answer_in="77aa88bb",
    work="bs-y.2",
    work_project="/work/q",
    extra=(),
    mode="dispatcher",
    main_at="4f1c0d2a9b8e7f6a5b4c3d2e1f0a9b8c7d6e5f4a",
):
    """The text of a version 1 work-status record of a dispatcher.

    A working record carries a step; a blocked one carries waiting on and why,
    plus answer in when it waits on the human, or work and work project when it
    waits on work; a landed one carries `main at`. `extra` lines go at the end.
    """
    lines = [
        "version: 1",
        f"unit: {unit}",
        f"title: Feature {unit}",
        f"mode: {mode}",
        "project: /project",
        f"session: {session}",
        "session pid: 4242",
        f"standing: {standing}",
        f"state: {state}",
        "asked: 2026-12-19T10:00",
    ]
    if standing == "working" and step is not None:
        lines.append(f"step: {step}")
    if standing == "blocked":
        lines += [f"waiting on: {waiting_on}", f"why: {why}"]
        if waiting_on == "human":
            lines.append(f"answer in: {answer_in}")
        if waiting_on == "work":
            lines += [f"work: {work}", f"work project: {work_project}"]
    if standing == "landed":
        lines.append(f"main at: {main_at}")
    return "\n".join([*lines, *extra]) + "\n"


def write_ledger(ledger_dir, status=None, questions=None, records=None):
    ledger_dir.mkdir(parents=True)
    (ledger_dir / "ledger.md").write_text("# ledger\n")
    for unit, text in (records or {}).items():
        (ledger_dir / "work-status").mkdir(exist_ok=True)
        (ledger_dir / "work-status" / unit).write_text(text)
    if status is not None:
        (ledger_dir / "status").write_text(status)
    if questions is not None:
        (ledger_dir / "questions.md").write_text(questions)


def git(cwd, *args):
    subprocess.run(
        ["git", *args],
        cwd=cwd,
        env={**os.environ, **GIT_IDENTITY},
        check=True,
        capture_output=True,
    )


def transcript(projects, relative, hhmm):
    """A transcript file under the projects dir, last written today at HH:MM local.

    `relative` is the path below the projects dir, as the real tool lays it out
    (`<slug>/<session>.jsonl` or `<slug>/<session>/subagents/agent-<n>.jsonl`).
    """
    path = projects / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{}\n")
    hour, minute = map(int, hhmm.split(":"))
    written = datetime.now().replace(hour=hour, minute=minute, second=30, microsecond=0)
    os.utime(path, (written.timestamp(), written.timestamp()))
    return path
