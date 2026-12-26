"""Black-box checks of majordomo's dispatch-status script.

Slow: each test runs the script as a subprocess against a real tmp git repo
with a real linked worktree, with a fake `claude` first on PATH. The fake
replays a listing built from tests/fixtures/claude_agents.json, a recording of
the real `claude agents --json --all`, or exits non-zero with a message.

The fixture has no `pid` on any entry, so the shape of pid (an int, absent
when the agent is stopped) is taken from the story and checked against the
real tool by tests/test_claude_agents_contract.py. The listing factory adds
pid where a test says so.

Where the cases went: alive/stopped, the pid-not-label rule, a session that
matches either id field, hyphenated states, a status with no session and a
dispatch with no status file are rules of pure functions, pinned in
tests/test_dispatch_status.py. This file keeps the wiring: the first
scenario (the one black-box row), the same answer from any checkout, show,
questions, the refusals, the failing listing and the blind listing (no pid
on any entry, which is how a sandboxed `claude agents` answers; the rule that
decides blindness is pinned in tests/test_dispatch_status.py).

The `address` command: which pid a session has, the socket path, the address
text and the two failure messages are pure functions pinned in
tests/test_dispatch_status.py. This file keeps the three brief scenarios (a
live dispatcher, a stopped one, a pid with no socket file), each against a
real socket directory given through DISPATCH_STATUS_SOCKET_DIR.

The `waiting` command: this file keeps only the brief's first and third
scenarios; everything else is pinned in tests/test_dispatch_status.py.
"""

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from dispatch_status_harness import (
    agents_listing,
    git,
    jobs_dir_from_recording,
    record_file,
    status_file,
    transcript,
    write_ledger,
)

pytestmark = pytest.mark.slow

SCRIPT = (
    Path(__file__).resolve().parent.parent
    / "workflow/skills/majordomo/script/dispatch-status"
)


def default_listing():
    return agents_listing(
        {"id": "aaaa0001", "sessionId": "aaaa0001", "state": "running", "pid": 4242},
        {"id": "bbbb0002", "sessionId": "bbbb0002", "state": "waiting", "pid": None},
    )


FEATURE_SESSION = "3f2a9c1e"
FEATURE_LISTING = [
    {
        "id": FEATURE_SESSION,
        "sessionId": FEATURE_SESSION,
        "state": "running",
        "pid": 4242,
    }
]
FEATURE_LINE = "wf-x running wf-x.2 questions:0 dispatcher:alive\n"

B_QUESTIONS = "## B.1: Which date format?\nISO or local?\n"
A_QUESTIONS = "## A.2: Keep the old flag?\nIt is still read by the cron job.\n"


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "commit", "-q", "--allow-empty", "-m", "first")
    worktree = root / ".claude/worktrees/B-beta"
    git(root, "worktree", "add", "-q", "-b", "worktree-B-beta", str(worktree))
    write_ledger(
        root / ".dispatch/A-alpha",
        status_file("A", "aaaa0001", "running", "A.2"),
    )
    write_ledger(
        worktree / ".dispatch/B-beta",
        status_file("B", "bbbb0002", "waiting on the human"),
        B_QUESTIONS,
    )
    return root


def dispatch_status(tmp_path, cwd, args=(), listing=None, claude_error=None):
    """Run the script with a fake claude first on PATH; combined output."""
    code, stdout, stderr = run_script(tmp_path, cwd, args, listing, claude_error)
    return code, stdout + stderr


def run_script(tmp_path, cwd, args=(), listing=None, claude_error=None, env=None):
    """Run the script with a fake claude first on PATH; code, stdout, stderr."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    recorded = tmp_path / "listing.json"
    recorded.write_text(json.dumps(default_listing() if listing is None else listing))
    fake = bin_dir / "claude"
    fake.write_text(
        f"#!{sys.executable}\n"
        "import sys\n"
        f"error = {claude_error!r}\n"
        "if error:\n"
        "    sys.stderr.write(error + '\\n')\n"
        "    sys.exit(1)\n"
        f"sys.stdout.write(open({str(recorded)!r}).read())\n"
    )
    fake.chmod(0o755)
    projects = tmp_path / "projects"
    sockets = tmp_path / "default-socks"
    sockets.mkdir(exist_ok=True)
    (sockets / "4242.sock").write_text("")
    result = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=cwd,
        env={
            **os.environ,
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "DISPATCH_STATUS_SOCKET_DIR": str(sockets),
            "DISPATCH_STATUS_PROJECTS_DIR": str(projects),
            "DISPATCH_STATUS_NOW": "17:00",
            **(env or {}),
        },
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode, result.stdout, result.stderr


FIRST_SCENARIO = (
    "A running A.2 questions:0 dispatcher:alive\n"
    "B waiting-on-the-human questions:1 dispatcher:stopped\n"
)


def test_the_list_shows_every_dispatch_wherever_its_files_are(tmp_path, repo):
    assert dispatch_status(tmp_path, repo) == (0, FIRST_SCENARIO)


def test_a_listed_pid_whose_socket_file_is_gone_lists_as_stopped(tmp_path, repo):
    sockets = tmp_path / "no-socks"
    sockets.mkdir()

    assert run_script(
        tmp_path, repo, env={"DISPATCH_STATUS_SOCKET_DIR": str(sockets)}
    ) == (
        0,
        FIRST_SCENARIO.replace("dispatcher:alive", "dispatcher:stopped"),
        "",
    )


def test_the_list_gives_the_same_answer_from_a_worktree(tmp_path, repo):
    worktree = repo / ".claude/worktrees/B-beta"

    assert dispatch_status(tmp_path, worktree) == (0, FIRST_SCENARIO)


def test_show_gives_one_epic_in_full_with_its_questions(tmp_path, repo):
    worktree = repo / ".claude/worktrees/B-beta"

    assert dispatch_status(tmp_path, repo, ["show", "B"]) == (
        0,
        (
            "state: waiting on the human\n"
            "session: bbbb0002\n"
            "mode: none\n"
            "activity: unknown\n"
            "branch: worktree-B-beta\n"
            f"worktree: {worktree.resolve()}\n"
            f"ledger: {worktree.resolve()}/.dispatch/B-beta/ledger.md\n"
            "## B.1: Which date format?\n"
            "ISO or local?\n"
        ),
    )


ACTIVITY_ROWS = [
    pytest.param(
        [("proj/aaaa0001.jsonl", "16:41")], "16:41 moving", id="own, 19 minutes old"
    ),
    pytest.param(
        [("proj/aaaa0001.jsonl", "16:40")], "16:40 quiet", id="own, 20 minutes old"
    ),
    pytest.param(
        [
            ("proj/aaaa0001.jsonl", "16:00"),
            ("proj/aaaa0001/subagents/agent-1.jsonl", "16:55"),
        ],
        "16:55 moving",
        id="a subagent newer than the own transcript",
    ),
    pytest.param(
        [
            ("proj/aaaa0001.jsonl", "16:00"),
            ("proj/aaaa0001.orphaned-1.jsonl", "16:59"),
        ],
        "16:00 quiet",
        id="an orphaned copy is ignored",
    ),
    pytest.param([], "unknown", id="no transcript"),
]


@pytest.mark.parametrize("written, expected", ACTIVITY_ROWS)
def test_show_reads_activity_from_the_real_projects_dir_against_the_clock(
    tmp_path, repo, written, expected
):
    for relative, hhmm in written:
        transcript(tmp_path / "projects", relative, hhmm)

    code, stdout, _ = run_script(tmp_path, repo, ["show", "A"])

    assert (code, [l for l in stdout.splitlines() if l.startswith("activity:")]) == (
        0,
        [f"activity: {expected}"],
    )


LONG_MARK = ["long command until: 17:30 script/test --full"]


@pytest.mark.parametrize(
    "long_commands, expected",
    [
        pytest.param(
            "34 script/test --full\n",
            "16:00 long command until 17:30",
            id="a recorded run past the threshold proves the mark",
        ),
        pytest.param(
            None,
            "16:00 quiet, unproven long command mark",
            id="no long-commands file leaves the mark unproven",
        ),
    ],
)
def test_show_reads_the_long_commands_file_beside_the_status(
    tmp_path, repo, long_commands, expected
):
    ledger = repo / ".dispatch/A-alpha"
    (ledger / "status").write_text(
        status_file("A", "aaaa0001", "running", "A.2", extra_lines=LONG_MARK)
    )
    if long_commands is not None:
        (ledger / "long-commands").write_text(long_commands)
    transcript(tmp_path / "projects", "proj/aaaa0001.jsonl", "16:00")

    code, stdout, _ = run_script(tmp_path, repo, ["show", "A"])

    assert (code, [l for l in stdout.splitlines() if l.startswith("activity:")]) == (
        0,
        [f"activity: {expected}"],
    )


def test_an_invalid_clock_fails_with_one_stderr_line_and_no_output(tmp_path, repo):
    code, stdout, stderr = run_script(
        tmp_path, repo, ["show", "A"], env={"DISPATCH_STATUS_NOW": "noon"}
    )

    assert (code, stdout, stderr.count("\n"), "DISPATCH_STATUS_NOW" in stderr) == (
        1,
        "",
        1,
        True,
    )


def test_questions_lists_open_questions_under_their_epic(tmp_path, repo):
    (repo / ".dispatch/A-alpha/questions.md").write_text(A_QUESTIONS)

    assert dispatch_status(tmp_path, repo, ["questions"]) == (
        0,
        (
            "# A\n"
            "## A.2: Keep the old flag?\n"
            "It is still read by the cron job.\n"
            "\n"
            "# B\n"
            "## B.1: Which date format?\n"
            "ISO or local?\n"
        ),
    )


@pytest.mark.parametrize("args", [[], ["show", "B"]], ids=["list", "show B"])
def test_an_epic_with_two_ledgers_is_refused_naming_both(tmp_path, repo, args):
    write_ledger(
        repo / ".dispatch/B-old",
        status_file("B", "bbbb0002", "waiting on the human"),
    )
    worktree = repo / ".claude/worktrees/B-beta"

    code, output = dispatch_status(tmp_path, repo, args)

    assert (code != 0, str(repo / ".dispatch/B-old") in output) == (True, True)
    assert str(worktree.resolve() / ".dispatch/B-beta") in output


def test_show_of_an_epic_with_no_dispatch_is_refused(tmp_path, repo):
    assert dispatch_status(tmp_path, repo, ["show", "D"]) == (1, "no dispatch for D\n")


def test_a_listing_that_fails_stops_the_command_before_any_epic_line(tmp_path, repo):
    assert dispatch_status(tmp_path, repo, claude_error="unable to list agents") == (
        1,
        "unable to list agents\n",
    )


BLIND_MESSAGE = (
    "dispatch-status: the claude agents listing carries no pids (sandboxed?); "
    "run it outside the sandbox\n"
)


def blind_listing():
    return agents_listing(
        {"id": "aaaa0001", "sessionId": "aaaa0001", "state": "running", "pid": None},
        {"id": "bbbb0002", "sessionId": "bbbb0002", "state": "waiting", "pid": None},
    )


@pytest.mark.parametrize(
    "listing",
    [blind_listing(), []],
    ids=["no entry has a pid", "an empty listing"],
)
def test_a_blind_listing_stops_the_list_with_no_epic_line(tmp_path, repo, listing):
    assert run_script(tmp_path, repo, listing=listing) == (1, "", BLIND_MESSAGE)


@pytest.mark.parametrize(
    "args", [["show", "B"], ["questions"]], ids=["show", "questions"]
)
def test_a_blind_listing_does_not_stop_show_or_questions(tmp_path, repo, args):
    code, _, stderr = run_script(tmp_path, repo, args, listing=blind_listing())

    assert (code, stderr) == (0, "")


def test_show_of_an_epic_with_a_status_ledger_and_a_no_status_ledger_is_refused(
    tmp_path, repo
):
    write_ledger(
        repo / ".dispatch/wf-aaa-one", status_file("wf-aaa", "aaaa0001", "running")
    )
    write_ledger(repo / ".dispatch/wf-aaa-old")

    code, output = dispatch_status(tmp_path, repo, ["show", "wf-aaa"])

    assert (
        code != 0,
        str(repo / ".dispatch/wf-aaa-one") in output,
        str(repo / ".dispatch/wf-aaa-old") in output,
    ) == (True, True, True)


def test_unrelated_no_status_directories_with_hyphenated_ids_list_separately(
    tmp_path, repo
):
    write_ledger(repo / ".dispatch/wf-aaa-one")
    write_ledger(repo / ".dispatch/wf-bbb-two")

    assert dispatch_status(tmp_path, repo) == (
        0,
        FIRST_SCENARIO + "wf-aaa-one no-status\nwf-bbb-two no-status\n",
    )


def refuse_session(repo):
    (repo / ".dispatch/A-alpha/status").write_text(
        status_file("A", "x; touch /tmp/p", "running", "A.2")
    )
    return "session", repo / ".dispatch/A-alpha"


def refuse_epic(repo):
    (repo / ".dispatch/A-alpha/status").write_text(
        status_file("A$(id)", "aaaa0001", "running", "A.2")
    )
    return "epic", repo / ".dispatch/A-alpha"


def refuse_directory(repo):
    write_ledger(repo / ".dispatch/wf-x$(id)-y")
    return "directory name", repo / ".dispatch/wf-x$(id)-y"


def refuse_branch(repo):
    worktree = repo / ".claude/worktrees/B-beta"
    git(worktree, "branch", "-m", "worktree-B-beta", "x$(id)")
    return "branch", worktree / ".dispatch/B-beta"


@pytest.mark.parametrize(
    "unsafe, args",
    [
        pytest.param(refuse_session, [], id="a session with shell text in the list"),
        pytest.param(
            refuse_epic, [], id="an epic with command substitution in the list"
        ),
        pytest.param(
            refuse_directory,
            [],
            id="a directory name with command substitution in the list",
        ),
        pytest.param(refuse_session, ["show", "A"], id="an unsafe session in show"),
        pytest.param(
            refuse_session, ["questions"], id="an unsafe session in questions"
        ),
        pytest.param(
            refuse_branch,
            ["show", "B"],
            id="a worktree branch with command substitution in show",
        ),
    ],
)
def test_an_unsafe_id_is_refused_naming_the_field_and_ledger_with_nothing_printed(
    tmp_path, repo, unsafe, args
):
    field, ledger = unsafe(repo)

    code, stdout, stderr = run_script(tmp_path, repo, args)

    assert (code != 0, stdout, f"unsafe {field}" in stderr, str(ledger) in stderr) == (
        True,
        "",
        True,
        True,
    )


def fake_git_whose_worktree_list_fails(tmp_path, message):
    """A git first on PATH that is the real git except for `worktree list`."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    fake = bin_dir / "git"
    fake.write_text(
        f"#!{sys.executable}\n"
        "import os, sys\n"
        "if sys.argv[1:3] == ['worktree', 'list']:\n"
        f"    sys.stderr.write({message!r} + '\\n')\n"
        "    sys.exit(1)\n"
        f"os.execv({shutil.which('git')!r}, ['git', *sys.argv[1:]])\n"
    )
    fake.chmod(0o755)


@pytest.mark.parametrize(
    "args", [[], ["show", "B"], ["questions"]], ids=["list", "show", "questions"]
)
def test_a_failing_worktree_listing_stops_the_command_with_gits_message(
    tmp_path, repo, args
):
    fake_git_whose_worktree_list_fails(tmp_path, "fatal: worktree list broke")

    code, stdout, stderr = run_script(tmp_path, repo, args)

    assert (code != 0, stdout, "fatal: worktree list broke" in stderr) == (
        True,
        "",
        True,
    )


def address_listing(pid):
    return agents_listing(
        {"id": "aaaa0001", "sessionId": "aaaa0001", "state": "running", "pid": 4242},
        {"id": "9f3c6478", "sessionId": "9f3c6478", "state": "running", "pid": pid},
    )


def run_address(tmp_path, cwd, listing, socket_dir, session="9f3c6478"):
    return run_script(
        tmp_path,
        cwd,
        ["address", session],
        listing,
        env={"DISPATCH_STATUS_SOCKET_DIR": str(socket_dir)},
    )


def test_a_live_dispatchers_address_is_its_socket_from_any_directory(tmp_path):
    socket_dir = tmp_path / "socks"
    socket_dir.mkdir()
    (socket_dir / "83892.sock").write_text("")

    assert run_address(tmp_path, tmp_path, address_listing(83892), socket_dir) == (
        0,
        f"uds:{socket_dir}/83892.sock\n",
        "",
    )


def test_a_stopped_dispatcher_has_no_address(tmp_path):
    socket_dir = tmp_path / "socks"
    socket_dir.mkdir()
    (socket_dir / "83892.sock").write_text("")

    assert run_address(tmp_path, tmp_path, address_listing(None), socket_dir) == (
        1,
        "",
        "9f3c6478 is not running\n",
    )


def test_a_pid_with_no_socket_file_fails_naming_the_path(tmp_path):
    socket_dir = tmp_path / "socks"
    socket_dir.mkdir()

    code, stdout, stderr = run_address(
        tmp_path, tmp_path, address_listing(83892), socket_dir
    )

    assert (code != 0, stdout, str(socket_dir / "83892.sock") in stderr) == (
        True,
        "",
        True,
    )


def test_an_unsafe_session_is_refused_naming_it_with_nothing_printed(tmp_path):
    code, stdout, stderr = run_address(
        tmp_path, tmp_path, address_listing(83892), tmp_path, session="x;id"
    )

    assert (code != 0, stdout, "x;id" in stderr) == (True, "", True)


def test_address_without_a_session_is_a_usage_error_listing_the_command(tmp_path):
    code, stdout, stderr = run_script(tmp_path, tmp_path, ["address"])

    assert (code, stdout, "address <session-id>" in stderr) == (1, "", True)


def test_wait_retries_until_the_socket_appears(tmp_path):
    socket_dir = tmp_path / "socks"
    socket_dir.mkdir()
    timer = threading.Timer(1.0, (socket_dir / "83892.sock").write_text, [""])
    timer.start()

    code, stdout, stderr = run_script(
        tmp_path,
        tmp_path,
        ["address", "9f3c6478", "--wait", "2"],
        address_listing(83892),
        env={"DISPATCH_STATUS_SOCKET_DIR": str(socket_dir)},
    )
    timer.join()

    assert (code, stdout, stderr) == (0, f"uds:{socket_dir}/83892.sock\n", "")


def test_wait_that_runs_out_fails_with_the_last_failure_after_the_wait(tmp_path):
    socket_dir = tmp_path / "socks"
    socket_dir.mkdir()
    started = time.monotonic()

    code, stdout, stderr = run_script(
        tmp_path,
        tmp_path,
        ["address", "9f3c6478", "--wait", "1"],
        address_listing(83892),
        env={"DISPATCH_STATUS_SOCKET_DIR": str(socket_dir)},
    )
    elapsed = time.monotonic() - started

    assert (
        code != 0,
        stdout,
        str(socket_dir / "83892.sock") in stderr,
        elapsed >= 1.0,
    ) == (True, "", True, True)


def test_the_socket_directory_without_overrides_is_tmp_cc_socks(tmp_path):
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("DISPATCH_STATUS_SOCKET_DIR", "XDG_RUNTIME_DIR")
    }
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    listing = tmp_path / "listing.json"
    listing.write_text(json.dumps(address_listing(999999)))
    fake = bin_dir / "claude"
    fake.write_text(
        f"#!{sys.executable}\n"
        "import sys\n"
        f"sys.stdout.write(open({str(listing)!r}).read())\n"
    )
    fake.chmod(0o755)

    result = subprocess.run(
        [sys.executable, str(SCRIPT), "address", "9f3c6478"],
        cwd=tmp_path,
        env={**env, "PATH": os.pathsep.join([str(bin_dir), env["PATH"]])},
        capture_output=True,
        text=True,
        check=False,
    )

    assert (
        result.returncode != 0,
        result.stdout,
        "/tmp/cc-socks/999999.sock" in result.stderr,
    ) == (True, "", True)


FULL_ID = "09e3fab0-1111-4222-8333-444455556666"


def jobs_dir_with(tmp_path, name, state_text):
    jobs = tmp_path / "jobs"
    (jobs / name).mkdir(parents=True, exist_ok=True)
    (jobs / name / "state.json").write_text(state_text)
    return jobs


def run_start_mode(tmp_path, jobs, session):
    return run_script(
        tmp_path,
        tmp_path,
        ["start-mode", session],
        env={"DISPATCH_STATUS_JOBS_DIR": str(jobs), "PATH": "/nonexistent"},
    )


def test_start_mode_prints_the_permission_mode_from_the_stopped_dispatchers_record(
    tmp_path,
):
    jobs = jobs_dir_from_recording(tmp_path / "jobs")

    assert run_start_mode(tmp_path, jobs, "09e3fab0") == (0, "bypassPermissions\n", "")


def test_start_mode_finds_a_record_by_full_session_id_in_any_directory(tmp_path):
    jobs = jobs_dir_from_recording(tmp_path / "jobs")

    assert run_start_mode(tmp_path, jobs, "22222222-2222-4222-8222-222222222222") == (
        0,
        "plan\n",
        "",
    )


def test_start_mode_prints_none_for_a_record_without_the_flag(tmp_path):
    jobs = jobs_dir_from_recording(tmp_path / "jobs")

    assert run_start_mode(tmp_path, jobs, "33333333") == (0, "none\n", "")


def test_start_mode_without_a_record_for_the_session_fails_naming_it_and_the_jobs_dir(
    tmp_path,
):
    jobs = jobs_dir_from_recording(tmp_path / "jobs")

    assert run_start_mode(tmp_path, jobs, "deadbeef") == (
        1,
        "",
        f"no job record for deadbeef in {jobs}\n",
    )


@pytest.mark.parametrize(
    "args",
    [["start-mode"], ["start-mode", "09e3fab0", "extra"]],
    ids=["no session", "two sessions"],
)
def test_start_mode_with_other_than_one_session_is_a_usage_error_listing_the_command(
    tmp_path, args
):
    code, stdout, stderr = run_script(tmp_path, tmp_path, args)

    assert (
        code,
        stdout,
        "start-mode <session-id>" in stderr,
        "not in a git repository" in stderr,
    ) == (1, "", True, False)


def test_start_mode_with_an_unreadable_record_fails_in_one_stderr_line(tmp_path):
    jobs = jobs_dir_with(tmp_path, "09e3fab0", "{not json")

    code, stdout, stderr = run_start_mode(tmp_path, jobs, "09e3fab0")

    assert (code, stdout, len(stderr.splitlines())) == (1, "", 1)


def test_start_mode_refuses_an_unsafe_session_id_with_nothing_printed(tmp_path):
    jobs = jobs_dir_with(tmp_path, "09e3fab0", json.dumps({"sessionId": FULL_ID}))

    assert run_start_mode(tmp_path, jobs, "x;id") == (
        1,
        "",
        "dispatch-status: unsafe session id x;id\n",
    )


# feature record

WORKING = record_file("wf-x", FEATURE_SESSION, "working", "running", step="wf-x.2")


@pytest.fixture
def feature_repo(tmp_path):
    """A project whose only dispatch is wf-x, in the worktree wf-x-feed."""
    root = tmp_path / "project"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "commit", "-q", "--allow-empty", "-m", "first")
    worktree = root / ".claude/worktrees/wf-x-feed"
    git(root, "worktree", "add", "-q", "-b", "worktree-wf-x-feed", str(worktree))
    return root


def feature_ledger(root):
    return root / ".claude/worktrees/wf-x-feed/.dispatch/wf-x-feed"


def feature_status(tmp_path, root, args=()):
    return run_script(tmp_path, root, args, listing=FEATURE_LISTING)


def test_a_feature_record_gives_the_dispatchs_state_story_and_session(
    tmp_path, feature_repo
):
    write_ledger(feature_ledger(feature_repo), records={"wf-x": WORKING})

    assert feature_status(tmp_path, feature_repo) == (0, FEATURE_LINE, "")


def test_a_feature_record_beats_a_status_file_in_the_list(tmp_path, feature_repo):
    write_ledger(
        feature_ledger(feature_repo),
        status=status_file("wf-x", FEATURE_SESSION, "paused until 14:45"),
        records={"wf-x": WORKING},
    )

    assert feature_status(tmp_path, feature_repo) == (0, FEATURE_LINE, "")


def test_a_dispatch_with_no_record_is_listed_from_its_status_file(
    tmp_path, feature_repo
):
    write_ledger(
        feature_ledger(feature_repo),
        status=status_file("wf-x", FEATURE_SESSION, "running", "wf-x.2"),
    )

    assert feature_status(tmp_path, feature_repo) == (0, FEATURE_LINE, "")


def test_a_blocked_feature_record_lists_waiting_with_its_questions_and_no_step(
    tmp_path, feature_repo
):
    write_ledger(
        feature_ledger(feature_repo),
        questions="## wf-x.2: Which flag?\nOld or new?\n",
        records={
            "wf-x": record_file(
                "wf-x", FEATURE_SESSION, "blocked", "waiting on the human"
            )
        },
    )

    assert feature_status(tmp_path, feature_repo) == (
        0,
        "wf-x waiting-on-the-human questions:1 dispatcher:alive\n",
        "",
    )


def test_a_storys_record_is_not_the_features_record(tmp_path, feature_repo):
    write_ledger(
        feature_ledger(feature_repo),
        records={
            "wf-x.2": record_file(
                "wf-x.2", FEATURE_SESSION, "blocked", "waiting on the human"
            )
        },
    )

    assert feature_status(tmp_path, feature_repo) == (0, "wf-x-feed no-status\n", "")


def test_show_takes_state_and_session_and_a_moving_activity_from_the_record(
    tmp_path, feature_repo
):
    write_ledger(feature_ledger(feature_repo), records={"wf-x": WORKING})
    transcript(tmp_path / "projects", f"proj/{FEATURE_SESSION}.jsonl", "16:41")

    code, stdout, _ = feature_status(tmp_path, feature_repo, ["show", "wf-x"])

    assert (code, stdout.splitlines()[:4]) == (
        0,
        [
            "state: running",
            f"session: {FEATURE_SESSION}",
            "mode: dispatcher",
            "activity: 16:41 moving",
        ],
    )


def test_an_unreadable_feature_record_fails_the_list_with_its_path(
    tmp_path, feature_repo
):
    ledger = feature_ledger(feature_repo)
    write_ledger(ledger, records={"wf-x": "epic: wf-x\nstate: running\n"})

    code, stdout, stderr = feature_status(tmp_path, feature_repo)

    assert (code, stdout, stderr) == (
        1,
        "",
        f"{ledger.resolve()}/work-status/wf-x: not a version 1 record\n",
    )


@pytest.mark.parametrize(
    "args",
    [
        pytest.param([], id="the list"),
        pytest.param(["show", "wf-x"], id="show"),
        pytest.param(["questions"], id="questions"),
    ],
)
@pytest.mark.parametrize(
    "unit, session, field, value",
    [
        pytest.param("wf-x", "S1", "session", "S1", id="a session that is not hex"),
        pytest.param(
            "wf-x; id", FEATURE_SESSION, "unit", "wf-x; id", id="a unit with shell text"
        ),
    ],
)
def test_a_record_with_an_unsafe_unit_or_session_is_refused_with_nothing_printed(
    tmp_path, feature_repo, unit, session, field, value, args
):
    ledger = feature_ledger(feature_repo)
    write_ledger(
        ledger, records={"wf-x": record_file(unit, session, "working", "running")}
    )

    code, stdout, stderr = feature_status(tmp_path, feature_repo, args)

    assert (code, stdout, stderr.splitlines()) == (
        1,
        "",
        [f"{ledger.resolve()}: unsafe {field} {value!r}"],
    )


HELD_FOR_WORK = record_file(
    "wf-x",
    FEATURE_SESSION,
    "blocked",
    "waiting on other work",
    waiting_on="work",
    why="the new log format reaches main first",
)
ASKING_THE_OWNER = record_file(
    "wf-x", FEATURE_SESSION, "blocked", "waiting on the human"
)


@pytest.mark.parametrize(
    "record, state_lines",
    [
        pytest.param(
            HELD_FOR_WORK,
            [
                "state: waiting on other work",
                "waiting on: bs-y.2 in /work/q: the new log format reaches main first",
            ],
            id="an epic held for other work says what it waits for",
        ),
        pytest.param(
            ASKING_THE_OWNER,
            ["state: waiting on the human"],
            id="an epic waiting on the owner prints no waiting on line",
        ),
    ],
)
def test_show_says_what_a_blocked_epic_waits_for_only_when_it_is_other_work(
    tmp_path, feature_repo, record, state_lines
):
    write_ledger(feature_ledger(feature_repo), records={"wf-x": record})
    worktree = (feature_repo / ".claude/worktrees/wf-x-feed").resolve()
    after_state = [
        f"session: {FEATURE_SESSION}",
        "mode: dispatcher",
        "activity: unknown",
        "branch: worktree-wf-x-feed",
        f"worktree: {worktree}",
        f"ledger: {worktree}/.dispatch/wf-x-feed/ledger.md",
    ]

    code, stdout, stderr = feature_status(tmp_path, feature_repo, ["show", "wf-x"])

    assert (code, stdout.splitlines(), stderr) == (
        0,
        [*state_lines, *after_state],
        "",
    )


# landed and in-session records

LANDED = record_file("wf-x", FEATURE_SESSION, "landed", "landed")


def test_a_landed_epic_is_left_out_of_the_listing(tmp_path, feature_repo):
    write_ledger(feature_ledger(feature_repo), records={"wf-x": LANDED})

    assert feature_status(tmp_path, feature_repo) == (0, "", "")


def test_show_of_a_landed_epic_still_prints_it_with_its_mode(tmp_path, feature_repo):
    write_ledger(feature_ledger(feature_repo), records={"wf-x": LANDED})

    code, stdout, _ = feature_status(tmp_path, feature_repo, ["show", "wf-x"])

    assert (code, stdout.splitlines()[:3]) == (
        0,
        ["state: landed", f"session: {FEATURE_SESSION}", "mode: dispatcher"],
    )


def test_show_of_a_landed_epic_prints_its_leftovers_and_none_when_it_has_none(
    tmp_path, feature_repo
):
    leftovers = record_file(
        "wf-x",
        FEATURE_SESSION,
        "landed",
        "landed",
        extra=[
            "leftover: worktree-wf-x-feed on main",
            "leftover: worktree-wf-x.3-retry not on main",
        ],
    )
    write_ledger(feature_ledger(feature_repo), records={"wf-x": leftovers})
    with_leftovers = feature_status(tmp_path, feature_repo, ["show", "wf-x"])[1]
    (feature_ledger(feature_repo) / "work-status/wf-x").write_text(LANDED)

    without = feature_status(tmp_path, feature_repo, ["show", "wf-x"])[1]

    assert (
        [line for line in with_leftovers.splitlines() if line.startswith("leftover:")],
        [line for line in without.splitlines() if line.startswith("leftover:")],
        with_leftovers.splitlines()[-2:],
    ) == (
        [
            "leftover: worktree-wf-x-feed on main",
            "leftover: worktree-wf-x.3-retry not on main",
        ],
        [],
        [
            "leftover: worktree-wf-x-feed on main",
            "leftover: worktree-wf-x.3-retry not on main",
        ],
    )


def test_an_in_session_dispatch_lists_with_no_dispatcher(tmp_path, repo):
    write_ledger(
        repo / ".dispatch/wf-y-fix",
        records={
            "wf-y": record_file(
                "wf-y",
                "77aa88bb",
                "working",
                "running",
                step="wf-y.1",
                mode="in-session",
            )
        },
    )

    code, stdout, _ = run_script(tmp_path, repo)

    assert code == 0
    assert (
        "wf-y running wf-y.1 questions:0 dispatcher:in-session" in stdout.splitlines()
    )


@pytest.mark.parametrize(
    "args",
    [pytest.param([], id="the list"), pytest.param(["show", "wf-x"], id="show")],
)
def test_a_record_value_holding_a_control_character_is_refused_with_its_field(
    tmp_path, feature_repo, args
):
    ledger = feature_ledger(feature_repo)
    write_ledger(
        ledger,
        records={
            "wf-x": record_file(
                "wf-x",
                FEATURE_SESSION,
                "landed",
                "landed",
                extra=("leftover: /tmp/a\x1b]0;pwned\x07",),
            )
        },
    )

    code, stdout, stderr = feature_status(tmp_path, feature_repo, args)

    assert (code, stdout, stderr) == (
        1,
        "",
        f"{ledger.resolve()}/work-status/wf-x: 'leftover' holds a control character\n",
    )


def test_a_record_key_holding_a_control_character_is_refused_escaped(
    tmp_path, feature_repo
):
    ledger = feature_ledger(feature_repo)
    write_ledger(
        ledger,
        records={
            "wf-x": record_file(
                "wf-x",
                FEATURE_SESSION,
                "landed",
                "landed",
                extra=("\x1b]0;pwned\x07k: \x01",),
            )
        },
    )

    code, stdout, stderr = feature_status(tmp_path, feature_repo, [])

    assert (code, stdout, stderr) == (
        1,
        "",
        f"{ledger.resolve()}/work-status/wf-x: "
        + repr("\x1b]0;pwned\x07k")
        + " holds a control character\n",
    )


def test_a_record_whose_unit_is_not_its_file_name_is_refused(tmp_path, feature_repo):
    ledger = feature_ledger(feature_repo)
    write_ledger(
        ledger,
        records={
            "wf-x": record_file("wf-other", FEATURE_SESSION, "working", "running")
        },
    )

    code, stdout, stderr = feature_status(tmp_path, feature_repo)

    assert (code, stdout, stderr) == (
        1,
        "",
        f"{ledger.resolve()}/work-status/wf-x: unit wf-other does not match the file name\n",
    )


WHY = "the new log format reaches main first"


def hold_wf_x(project, work_project, **record_overrides):
    """wf-x's ledger in its feature worktree's place, held for wf-y.2."""
    wait = {
        "waiting_on": "work",
        "work": "wf-y.2",
        "work_project": str(work_project),
        "why": WHY,
        **record_overrides,
    }
    state = (
        "waiting on other work"
        if wait["waiting_on"] == "work"
        else "waiting on the human"
    )
    write_ledger(
        project / ".claude/worktrees/wf-x-feed/.dispatch/wf-x-feed",
        records={
            "wf-x": record_file("wf-x", FEATURE_SESSION, "blocked", state, **wait)
        },
    )


def owner_and_stopped_dispatcher(owner_folder, dispatcher_folder):
    return agents_listing(
        {
            "id": "0e0e0e0e",
            "sessionId": "0e0e0e0e",
            "state": "running",
            "pid": 4242,
            "cwd": str(owner_folder),
        },
        {
            "id": FEATURE_SESSION,
            "sessionId": FEATURE_SESSION,
            "state": "stopped",
            "pid": None,
            "cwd": str(dispatcher_folder),
        },
    )


def held_line(project, work_project):
    return (
        f"wf-x in {project} dispatcher:stopped session:{FEATURE_SESSION} "
        f"waits for wf-y.2 in {work_project}: {WHY}\n"
    )


def test_a_held_run_is_found_although_its_dispatcher_has_stopped(tmp_path, repo):
    project = repo.resolve()
    hold_wf_x(repo, project)

    assert run_script(
        tmp_path,
        repo,
        ["waiting"],
        listing=owner_and_stopped_dispatcher(repo, repo),
    ) == (0, held_line(project, project), "")


def test_a_run_that_waits_on_the_owner_is_not_listed(tmp_path, repo):
    hold_wf_x(repo, repo.resolve(), waiting_on="human")

    assert run_script(
        tmp_path,
        repo,
        ["waiting"],
        listing=owner_and_stopped_dispatcher(repo, repo),
    ) == (0, "", "")
