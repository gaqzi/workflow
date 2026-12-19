"""Black-box checks of majordomo's dispatch-watch script.

Slow: each test runs the script as a subprocess (`--every 0.05`) against a
real tmp git repo, with the real sibling dispatch-status, a real socket
directory (DISPATCH_STATUS_SOCKET_DIR) and a fake `claude` first on PATH. The
fake prints a listing file the test rewrites between polls, and appends one
line to a log per call, so a test waits on the log, never on a fixed sleep.
Each poll calls the fake twice (address, then the listing).

Where the cases went: how an address answer reads, which listing line is the
epic's, the text of every stop line and every step decision are rules of pure
functions, pinned in tests/test_dispatch_watch.py. The stop rows that are
only a stop_line rule (paused, landed, waiting, ready to land, failed) are
not repeated here, nor are the activity precedence and window rules
(quiet vs. moving, which stop line wins). This file keeps the wiring: the
running row and the no-status row, the crash and the vanished socket, silence
while alive, the close out, the blind and failing listing, the bad arguments,
and the activity rows that cross the real dispatch-status: quiet with and
without a story, unknown activity reported once, the ping window read
from DISPATCH_STATUS_NOW, and --quiet-reported keeping a quiet dispatcher
silent (when the flag goes off again is a pure rule in the unit suite). Each Watch has a projects dir
(DISPATCH_STATUS_PROJECTS_DIR) with a fresh transcript and the clock at 17:00,
so a live dispatcher reads as moving unless a test says otherwise.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from dispatch_status_harness import (
    agents_listing,
    git,
    record_file,
    status_file,
    transcript,
    write_ledger,
)

pytestmark = pytest.mark.slow

SCRIPT = (
    Path(__file__).resolve().parent.parent
    / "workflow/skills/majordomo/script/dispatch-watch"
)
USAGE = (
    "usage: dispatch-watch <epic-id> <session-id> [--every <seconds>] "
    "[--after-ping <minutes>] [--started HH:MM] [--unknown-reported] [--quiet-reported]"
)
BLIND = (
    "dispatch-status: the claude agents listing carries no pids "
    "(sandboxed?); run it outside the sandbox"
)
WATCH_E = ("E", "aaaa0001", "--every", "0.05")
STOPPED_RUNNING = (1, "E: dispatcher stopped while running on E.2\n", "")
TIMEOUT = 15


def listing(pid, other_pid=5151):
    """The dispatcher's entry and one other session's; None drops a pid."""
    return agents_listing(
        {"id": "aaaa0001", "sessionId": "aaaa0001", "state": "running", "pid": pid},
        {
            "id": "bbbb0002",
            "sessionId": "bbbb0002",
            "state": "running",
            "pid": other_pid,
        },
    )


class Watch:
    """A dispatch-watch process over a repo, a socket dir and a fake claude."""

    def __init__(self, tmp_path):
        self.root = tmp_path / "repo"
        self.sockets = tmp_path / "socks"
        self.listing_file = tmp_path / "listing.json"
        self.log = tmp_path / "claude-calls.log"
        self.root.mkdir()
        self.sockets.mkdir()
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "commit", "-q", "--allow-empty", "-m", "first")
        (self.sockets / "4242.sock").write_text("")
        self.projects = tmp_path / "projects"
        self.write_transcript("16:59")
        self.show(listing(4242))
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        fake = bin_dir / "claude"
        fake.write_text(
            f"#!{sys.executable}\n"
            "import sys\n"
            f"open({str(self.log)!r}, 'a').write('call\\n')\n"
            f"sys.stdout.write(open({str(self.listing_file)!r}).read())\n"
        )
        fake.chmod(0o755)
        self.env = {
            **os.environ,
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "DISPATCH_STATUS_SOCKET_DIR": str(self.sockets),
            "DISPATCH_STATUS_PROJECTS_DIR": str(self.projects),
            "DISPATCH_STATUS_NOW": "17:00",
        }
        self.process = None

    def write_transcript(self, hhmm):
        return transcript(self.projects, "proj/aaaa0001.jsonl", hhmm)

    def set_clock(self, hhmm):
        self.env["DISPATCH_STATUS_NOW"] = hhmm

    def show(self, agents):
        staged = self.listing_file.with_suffix(".tmp")
        staged.write_text(json.dumps(agents))
        os.replace(staged, self.listing_file)

    def start(self, *args):
        self.process = subprocess.Popen(
            [sys.executable, str(SCRIPT), *args],
            cwd=self.root,
            env=self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        return self

    def calls(self):
        return len(self.log.read_text().splitlines()) if self.log.exists() else 0

    def wait_for_calls(self, count):
        deadline = time.monotonic() + TIMEOUT
        while self.calls() < count:
            assert time.monotonic() < deadline, "dispatch-watch never polled"
            assert self.process.poll() is None, "dispatch-watch ended before polling"
            time.sleep(0.01)
        return self

    def result(self):
        stdout, stderr = self.process.communicate(timeout=TIMEOUT)
        return self.process.returncode, stdout, stderr

    def quiet_after(self, polls):
        """Wait for the polls, then kill; whether it still ran, and its output."""
        self.wait_for_calls(2 * polls)
        still_running = self.process.poll() is None
        self.process.kill()
        stdout, _ = self.process.communicate()
        return still_running, stdout

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.kill()
            self.process.communicate()


@pytest.fixture
def watch(tmp_path):
    started = Watch(tmp_path)
    yield started
    started.stop()


def running_ledger(watch):
    write_ledger(
        watch.root / ".dispatch/E-alpha",
        status_file("E", "aaaa0001", "running", "E.2"),
    )


def test_a_dispatcher_that_stops_while_running_is_reported_with_its_story(watch):
    running_ledger(watch)
    watch.start(*WATCH_E).wait_for_calls(3)

    (watch.sockets / "4242.sock").unlink()
    watch.show(listing(None))

    assert watch.result() == STOPPED_RUNNING


def test_a_dispatcher_that_stopped_before_writing_a_status_is_reported(watch):
    write_ledger(watch.root / ".dispatch/E-alpha")
    watch.start(*WATCH_E).wait_for_calls(3)

    (watch.sockets / "4242.sock").unlink()
    watch.show(listing(None))

    assert watch.result() == (
        1,
        "E: dispatcher stopped before writing a status\n",
        "",
    )


def test_a_crash_that_leaves_the_socket_file_behind_is_still_reported(watch):
    running_ledger(watch)
    watch.start(*WATCH_E).wait_for_calls(3)

    watch.show(listing(None))

    assert watch.result() == STOPPED_RUNNING


def test_a_socket_file_that_goes_while_a_pid_is_listed_is_reported(watch):
    running_ledger(watch)
    watch.start(*WATCH_E).wait_for_calls(3)

    (watch.sockets / "4242.sock").unlink()

    assert watch.result() == STOPPED_RUNNING


def test_a_live_dispatcher_with_no_status_file_keeps_the_watch_silent(watch):
    write_ledger(watch.root / ".dispatch/E-alpha")

    assert watch.start(*WATCH_E).quiet_after(3) == (True, "")


def test_a_live_dispatcher_with_no_ledger_directory_keeps_the_watch_silent(watch):
    assert watch.start(*WATCH_E).quiet_after(3) == (True, "")


def test_a_dispatch_whose_ledger_directory_is_deleted_has_closed_out(watch):
    running_ledger(watch)
    watch.start(*WATCH_E).wait_for_calls(3)

    for name in ("ledger.md", "status"):
        (watch.root / ".dispatch/E-alpha" / name).unlink()
    (watch.root / ".dispatch/E-alpha").rmdir()

    assert watch.result() == (0, "E: dispatch closed out, watch ended\n", "")


def test_a_listing_that_carries_no_pid_ends_the_watch_with_its_message(watch):
    running_ledger(watch)
    watch.start(*WATCH_E).wait_for_calls(3)

    watch.show(listing(None, other_pid=None))

    assert watch.result() == (2, f"E: dispatch-status failed: {BLIND}\n", "")


def test_a_failing_dispatch_status_listing_ends_the_watch_with_its_message(watch):
    running_ledger(watch)
    write_ledger(
        watch.root / ".dispatch/E-old", status_file("E", "aaaa0001", "running")
    )

    code, stdout, stderr = watch.start(*WATCH_E).result()

    assert (
        code,
        stdout.startswith("E: dispatch-status failed: epic E has two ledgers: "),
        stderr,
    ) == (2, True, "")


def test_a_quiet_dispatcher_is_reported_with_its_story_and_its_last_activity(watch):
    running_ledger(watch)
    watch.write_transcript("16:40")

    assert watch.start(*WATCH_E).result() == (
        1,
        "E: dispatcher alive on E.2 but quiet since 16:40; may be hung\n",
        "",
    )


def test_a_quiet_dispatcher_with_no_story_is_reported_on_the_epic(watch):
    write_ledger(
        watch.root / ".dispatch/E-alpha", status_file("E", "aaaa0001", "running")
    )
    watch.write_transcript("16:40")

    assert watch.start(*WATCH_E).result() == (
        1,
        "E: dispatcher alive on E but quiet since 16:40; may be hung\n",
        "",
    )


def test_a_dispatcher_with_no_transcript_is_reported_as_unknown_activity(watch):
    running_ledger(watch)
    (watch.projects / "proj/aaaa0001.jsonl").unlink()

    assert watch.start(*WATCH_E).result() == (
        1,
        "E: dispatcher alive on E.2 but its activity is unknown\n",
        "",
    )


def test_unknown_activity_already_reported_keeps_the_watch_silent(watch):
    running_ledger(watch)
    (watch.projects / "proj/aaaa0001.jsonl").unlink()

    assert watch.start(*WATCH_E, "--unknown-reported").quiet_after(3) == (True, "")


def test_quiet_activity_already_reported_keeps_the_watch_silent(watch):
    running_ledger(watch)
    watch.write_transcript("16:40")

    assert watch.start(*WATCH_E, "--quiet-reported").quiet_after(3) == (True, "")


def test_a_quiet_dispatcher_is_reported_once_the_ping_window_is_over(watch):
    running_ledger(watch)
    watch.write_transcript("16:40")
    watch.set_clock("17:10")

    assert watch.start(
        *WATCH_E, "--after-ping", "10", "--started", "17:00"
    ).result() == (
        1,
        "E: dispatcher alive on E.2 but quiet since 16:40; may be hung\n",
        "",
    )


def test_a_quiet_dispatcher_stays_unreported_while_the_ping_window_is_open(watch):
    running_ledger(watch)
    watch.write_transcript("16:40")
    watch.set_clock("17:09")

    assert watch.start(
        *WATCH_E, "--after-ping", "10", "--started", "17:00"
    ).quiet_after(3) == (True, "")


def feature_ledger(watch, unit, text):
    write_ledger(watch.root / f".dispatch/{unit}-feed", records={unit: text})


def test_a_dispatch_whose_record_is_rewritten_as_landed_has_closed_out(watch):
    feature_ledger(
        watch,
        "wf-x",
        record_file("wf-x", "aaaa0001", "working", "running", step="wf-x.2"),
    )
    watch.start("wf-x", "aaaa0001", "--every", "0.05").wait_for_calls(3)

    record = watch.root / ".dispatch/wf-x-feed/work-status/wf-x"
    staged = record.with_suffix(".tmp")
    staged.write_text(record_file("wf-x", "aaaa0001", "landed", "landed"))
    os.replace(staged, record)

    assert watch.result() == (0, "wf-x: dispatch closed out, watch ended\n", "")


def test_an_in_session_dispatch_is_refused_on_standard_output(watch):
    feature_ledger(
        watch,
        "wf-y",
        record_file(
            "wf-y", "77aa88bb", "working", "running", step="wf-y.1", mode="in-session"
        ),
    )

    assert watch.start("wf-y", "77aa88bb", "--every", "0.05").result() == (
        2,
        "wf-y: not run by a dispatcher\n",
        "",
    )


@pytest.mark.parametrize(
    "args, first",
    [
        pytest.param([], "dispatch-watch", id="no arguments"),
        pytest.param(["E"], "E", id="no session"),
        pytest.param(["E", "aaaa0001", "--every", "soon"], "E", id="a bad pause"),
        pytest.param(["E", "aaaa0001", "--when", "1"], "E", id="an unknown flag"),
    ],
)
def test_bad_arguments_print_one_usage_line_and_exit_2(watch, args, first):
    assert watch.start(*args).result() == (2, f"{first}: {USAGE}\n", "")
