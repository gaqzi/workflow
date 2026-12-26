"""The pure functions of majordomo's dispatch-watch script.

Solitary unit layer: data in, data out, no subprocess, no mock. Running
dispatch-status, sleeping between polls and printing are the coordinator,
which tests/test_dispatch_watch_blackbox.py covers.

One sociable test at the end drives `main` in-process with `run_status`,
`current_time` and `time.sleep` replaced. The black-box suite cannot prove
that the clock is re-read on every poll, since DISPATCH_STATUS_NOW is fixed
for a whole process.

State nouns:
- poll: the arguments of one `step`: the epic, what `parse_address` made of
  `dispatch-status address <session>`, what `find_entry` made of the listing,
  and whether an earlier poll already saw the epic's dispatch line.
  Beside them: what `parse_activity` read from the `activity:` line of
  `dispatch-status show`, whether the dispatcher already reported its
  activity as unknown, whether the ping window (`window_over`) is over, and
  whether quiet reports are switched off (`quiet_reported`, majordomo's
  `--quiet-reported` restart after the second quiet report).
  The default poll is a live dispatcher running E.2 that has not been seen
  yet, with no activity reading and its window over, which stays silent.
- entry: `find_entry`'s answer, None, "no-status" or (state, story_or_None).
"""

import importlib.machinery
import importlib.util
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPT = (
    Path(__file__).resolve().parent.parent
    / "workflow/skills/majordomo/script/dispatch-watch"
)


def load_script():
    loader = importlib.machinery.SourceFileLoader("dispatch_watch_script", str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


dw = load_script()

BLIND = (
    "dispatch-status: the claude agents listing carries no pids "
    "(sandboxed?); run it outside the sandbox"
)


def poll(**overrides):
    return {
        "epic": "E",
        "address": "alive",
        "entry": ("running", "E.2"),
        "seen": False,
        "activity": None,
        "unknown_reported": False,
        "window_over": True,
        "quiet_reported": False,
        **overrides,
    }


def at(clock):
    hour, minute = clock.split(":")
    return datetime(2026, 12, 1, int(hour), int(minute))


# invariant


def test_a_live_dispatcher_that_is_running_is_a_quiet_poll_that_marks_it_seen():
    assert dw.step(**poll()) == (None, None, True)


# parse_address


@pytest.mark.parametrize(
    "code, stderr, want",
    [
        pytest.param(0, "", "alive", id="exit 0 is alive"),
        pytest.param(
            1, "aaaa0001 is not running\n", "stopped", id="not running is stopped"
        ),
        pytest.param(
            1,
            "aaaa0001 has no socket /tmp/cc-socks/4242.sock\n",
            "stopped",
            id="a missing socket is stopped",
        ),
        pytest.param(
            1,
            "bbbb0002 is not running\n",
            ("failed", "bbbb0002 is not running"),
            id="another session's message is a failure",
        ),
        pytest.param(
            1,
            "aaaa0001 is not running and more\n",
            ("failed", "aaaa0001 is not running and more"),
            id="a message that only starts like a stop is a failure",
        ),
        pytest.param(
            1,
            "unable to list agents\n",
            ("failed", "unable to list agents"),
            id="any other message is a failure",
        ),
        pytest.param(
            2,
            BLIND + "\n",
            ("failed", BLIND),
            id="a blind listing is a failure",
        ),
        pytest.param(1, "", ("failed", ""), id="a silent failure is a failure"),
    ],
)
def test_parse_address_reads_the_exit_and_message(code, stderr, want):
    assert dw.parse_address("aaaa0001", code, stderr) == want


# find_entry


@pytest.mark.parametrize(
    "epic, lines, want",
    [
        pytest.param("E", [], None, id="an empty listing has no line"),
        pytest.param(
            "E",
            ["F running F.1 questions:0 dispatcher:alive"],
            None,
            id="another epic's line is not ours",
        ),
        pytest.param(
            "E",
            ["E2 running E2.1 questions:0 dispatcher:alive", "E2-alpha no-status"],
            None,
            id="an epic that merely starts with ours is not ours",
        ),
        pytest.param(
            "E",
            ["E running E.2 questions:0 dispatcher:stopped"],
            ("running", "E.2"),
            id="a running line gives its state and story",
        ),
        pytest.param(
            "E",
            ["E running questions:0 dispatcher:alive"],
            ("running", None),
            id="a line with no story gives none",
        ),
        pytest.param(
            "E",
            ["E paused-until-14:30 questions:0 dispatcher:alive"],
            ("paused until 14:30", None),
            id="hyphens in a paused state become spaces",
        ),
        pytest.param(
            "E",
            ["E waiting-on-the-human questions:1 dispatcher:stopped"],
            ("waiting on the human", None),
            id="hyphens in a waiting state become spaces",
        ),
        pytest.param(
            "E",
            ["E ready-to-land E.3 questions:0 dispatcher:alive"],
            ("ready to land", "E.3"),
            id="a ready to land line keeps its story",
        ),
        pytest.param(
            "E",
            ["E-alpha no-status"],
            "no-status",
            id="a ledger directory with no status is no-status",
        ),
        pytest.param(
            "wf-uzor",
            ["wf-uzor-alpha no-status"],
            "no-status",
            id="a hyphenated epic matches its no-status directory",
        ),
        pytest.param(
            "wf-uzor",
            ["wf-uzor running wf-uzor.1 questions:0 dispatcher:alive"],
            ("running", "wf-uzor.1"),
            id="a hyphenated epic matches its status line",
        ),
        pytest.param(
            "E",
            [
                "D running D.1 questions:0 dispatcher:alive",
                "E landed questions:0 dispatcher:stopped",
                "F no-status",
            ],
            ("landed", None),
            id="the epic's line is picked out of several",
        ),
        pytest.param(
            "E",
            ["E running E.1 questions:0 dispatcher:in-session"],
            "in-session",
            id="a line ending dispatcher:in-session has no dispatcher",
        ),
        pytest.param(
            "E",
            ["E waiting-on-the-human questions:1 dispatcher:in-session"],
            "in-session",
            id="an in-session line with no story has no dispatcher",
        ),
    ],
)
def test_find_entry_picks_the_epics_line_from_the_listing(epic, lines, want):
    assert dw.find_entry(epic, lines) == want


# stop_line


@pytest.mark.parametrize(
    "entry, want",
    [
        pytest.param(
            ("running", "E.2"),
            "E: dispatcher stopped while running on E.2",
            id="running on a story names the story",
        ),
        pytest.param(
            ("running", None),
            "E: dispatcher stopped while running",
            id="running with no story names none",
        ),
        pytest.param(
            ("paused until 14:30", None),
            "E: dispatcher stopped while paused until 14:30",
            id="paused names the time",
        ),
        pytest.param(
            ("landed", None), "E: dispatcher stopped while landed", id="landed"
        ),
        pytest.param(
            ("waiting on the human", None),
            "E: dispatcher stopped while waiting on the human",
            id="waiting on the human",
        ),
        pytest.param(
            ("waiting on other work", None),
            "E: dispatcher stopped while waiting on other work",
            id="waiting on other work",
        ),
        pytest.param(
            ("ready to land", None),
            "E: dispatcher stopped while ready to land",
            id="ready to land",
        ),
        pytest.param(
            ("failed", None), "E: dispatcher stopped while failed", id="failed"
        ),
        pytest.param(
            "no-status",
            "E: dispatcher stopped before writing a status",
            id="no status file yet",
        ),
        pytest.param(
            None,
            "E: dispatcher stopped before writing a status",
            id="no dispatch line at all",
        ),
    ],
)
def test_stop_line_names_the_state_the_dispatcher_stopped_in(entry, want):
    assert dw.stop_line("E", entry) == want


# step


@pytest.mark.parametrize(
    "overrides, want",
    [
        pytest.param(
            {"address": ("failed", "unable to list agents")},
            ("E: dispatch-status failed: unable to list agents", 2),
            id="a failed address ends the watch with exit 2",
        ),
        pytest.param(
            {"address": ("failed", BLIND), "entry": None, "seen": True},
            (f"E: dispatch-status failed: {BLIND}", 2),
            id="a failed address wins over a closed out dispatch",
        ),
        pytest.param(
            {"entry": None, "seen": True},
            ("E: dispatch closed out, watch ended", 0),
            id="a seen dispatch that is gone has closed out",
        ),
        pytest.param(
            {"address": "stopped", "entry": None, "seen": True},
            ("E: dispatch closed out, watch ended", 0),
            id="a closed out dispatch is not a stop",
        ),
        pytest.param(
            {"entry": "in-session"},
            ("E: not run by a dispatcher", 2),
            id="an in-session dispatch is refused with exit 2",
        ),
        pytest.param(
            {"address": "stopped", "entry": "in-session"},
            ("E: not run by a dispatcher", 2),
            id="an in-session dispatch is refused before the stopped check",
        ),
        pytest.param(
            {"entry": "in-session", "seen": True},
            ("E: not run by a dispatcher", 2),
            id="an in-session dispatch is refused even when seen before",
        ),
        pytest.param(
            {"address": "stopped"},
            ("E: dispatcher stopped while running on E.2", 1),
            id="a stopped dispatcher names its state and story",
        ),
        pytest.param(
            {"address": "stopped", "entry": "no-status"},
            ("E: dispatcher stopped before writing a status", 1),
            id="a stopped dispatcher with no status names that",
        ),
        pytest.param(
            {"address": "stopped", "entry": None},
            ("E: dispatcher stopped before writing a status", 1),
            id="a stopped dispatcher never seen has no status yet",
        ),
    ],
)
def test_step_ends_the_watch_with_a_line_and_an_exit_code(overrides, want):
    assert dw.step(**poll(**overrides))[:2] == want


@pytest.mark.parametrize(
    "overrides, want",
    [
        pytest.param(
            {"entry": None},
            (None, None, False),
            id="a live dispatcher with no line yet stays silent and unseen",
        ),
        pytest.param(
            {"entry": "no-status"},
            (None, None, True),
            id="a live dispatcher with no status yet stays silent and seen",
        ),
        pytest.param(
            {"seen": True},
            (None, None, True),
            id="a live dispatcher stays seen",
        ),
    ],
)
def test_step_stays_silent_while_the_dispatcher_is_alive(overrides, want):
    assert dw.step(**poll(**overrides)) == want


QUIET = ("quiet", "16:40")
MOVING = ("moving", "16:41")


@pytest.mark.parametrize(
    "overrides, want",
    [
        pytest.param(
            {"activity": QUIET, "seen": True},
            ("E: dispatcher alive on E.2 but quiet since 16:40; may be hung", 1, True),
            id="a quiet dispatcher names its story and the time it went quiet",
        ),
        pytest.param(
            {"activity": QUIET, "entry": ("running", None), "seen": True},
            ("E: dispatcher alive on E but quiet since 16:40; may be hung", 1, True),
            id="a quiet dispatcher with no story names the epic",
        ),
        pytest.param(
            {"activity": QUIET, "window_over": False, "seen": True},
            (None, None, True),
            id="a quiet dispatcher inside the ping window stays silent",
        ),
        pytest.param(
            {"activity": QUIET, "seen": True, "quiet_reported": True},
            (None, None, True),
            id="a quiet dispatcher stays silent once quiet reports are switched off",
        ),
        pytest.param(
            {"activity": "unknown", "seen": True, "quiet_reported": True},
            ("E: dispatcher alive on E.2 but its activity is unknown", 1, True),
            id="switching quiet reports off leaves an unknown activity reported",
        ),
        pytest.param(
            {
                "activity": QUIET,
                "address": "stopped",
                "seen": True,
                "quiet_reported": True,
            },
            ("E: dispatcher stopped while running on E.2", 1, True),
            id="switching quiet reports off leaves a stop reported",
        ),
        pytest.param(
            {"activity": QUIET, "entry": None, "seen": True, "quiet_reported": True},
            ("E: dispatch closed out, watch ended", 0, True),
            id="switching quiet reports off leaves a close out reported",
        ),
        pytest.param(
            {
                "activity": QUIET,
                "address": ("failed", "unable to list agents"),
                "seen": True,
                "quiet_reported": True,
            },
            ("E: dispatch-status failed: unable to list agents", 2, True),
            id="switching quiet reports off leaves a failure reported",
        ),
        pytest.param(
            {"activity": "unknown", "seen": True},
            ("E: dispatcher alive on E.2 but its activity is unknown", 1, True),
            id="an unknown activity is reported",
        ),
        pytest.param(
            {"activity": "unknown", "unknown_reported": True, "seen": True},
            (None, None, True),
            id="an unknown activity already reported stays silent",
        ),
        pytest.param(
            {"activity": MOVING},
            (None, None, True),
            id="a moving dispatcher stays silent",
        ),
        pytest.param(
            {"activity": None},
            (None, None, True),
            id="no activity reading stays silent",
        ),
        pytest.param(
            {"activity": QUIET, "entry": ("paused until 14:30", None)},
            (None, None, True),
            id="a paused dispatcher is never reported quiet",
        ),
        pytest.param(
            {"activity": "unknown", "entry": ("waiting on the human", None)},
            (None, None, True),
            id="a dispatcher waiting on the human never reports unknown",
        ),
        pytest.param(
            {"activity": QUIET, "address": "stopped", "seen": True},
            ("E: dispatcher stopped while running on E.2", 1, True),
            id="a stopped dispatcher is reported stopped, not quiet",
        ),
        pytest.param(
            {"activity": QUIET, "entry": None, "seen": True},
            ("E: dispatch closed out, watch ended", 0, True),
            id="a closed out dispatch wins over quiet",
        ),
        pytest.param(
            {
                "activity": QUIET,
                "address": ("failed", "unable to list agents"),
                "seen": True,
            },
            ("E: dispatch-status failed: unable to list agents", 2, True),
            id="a failed address wins over quiet",
        ),
    ],
)
def test_step_reports_a_live_running_dispatcher_that_is_quiet_or_unknown(
    overrides, want
):
    assert dw.step(**poll(**overrides)) == want


# parse_activity


@pytest.mark.parametrize(
    "text, want",
    [
        pytest.param(
            "state: running\nsession: aaaa0001\nactivity: 16:40 quiet\nbranch: b\n",
            ("quiet", "16:40"),
            id="a quiet line",
        ),
        pytest.param(
            "state: running\nsession: aaaa0001\nactivity: 16:41 moving\nbranch: b\n",
            ("moving", "16:41"),
            id="a moving line",
        ),
        pytest.param(
            "state: running\nsession: aaaa0001\nactivity: unknown\nbranch: b\n",
            "unknown",
            id="an unknown line",
        ),
        pytest.param(
            "state: running\nactivity: 16:00 quiet, unproven long command mark\n",
            ("quiet", "16:00"),
            id="an unproven long command mark is reported as quiet",
        ),
        pytest.param(
            "state: running\nactivity: 16:00 long command until 17:30\n",
            None,
            id="a proven long command mark is not a report",
        ),
        pytest.param(
            "state: running\nsession: aaaa0001\nbranch: b\n",
            None,
            id="no activity line",
        ),
        pytest.param("", None, id="no output"),
        pytest.param(
            "state: running\nactivity: soon\n", None, id="an unreadable activity line"
        ),
    ],
)
def test_parse_activity_reads_the_activity_line_of_show_output(text, want):
    assert dw.parse_activity(text) == want


# window_over


@pytest.mark.parametrize(
    "now, started, minutes, want",
    [
        pytest.param(at("12:10"), at("12:00"), 10, True, id="10 minutes is over"),
        pytest.param(at("12:09"), at("12:00"), 10, False, id="9 minutes is not"),
        pytest.param(at("12:30"), at("12:00"), 10, True, id="long past is over"),
        pytest.param(
            datetime(2026, 12, 1, 12, 10, 0),
            datetime(2026, 12, 1, 12, 0, 59),
            10,
            True,
            id="seconds are dropped before comparing",
        ),
    ],
)
def test_window_over_compares_whole_minutes(now, started, minutes, want):
    assert dw.window_over(now, started, minutes) is want


# quiet_flag_after


@pytest.mark.parametrize(
    "quiet_reported, activity, want",
    [
        pytest.param(True, MOVING, False, id="moving activity switches the flag off"),
        pytest.param(False, MOVING, False, id="moving activity leaves it off"),
        pytest.param(True, QUIET, True, id="quiet activity keeps the flag on"),
        pytest.param(False, QUIET, False, id="quiet activity leaves it off"),
        pytest.param(True, "unknown", True, id="unknown activity keeps the flag on"),
        pytest.param(False, "unknown", False, id="unknown activity leaves it off"),
        pytest.param(True, None, True, id="no activity reading keeps the flag on"),
        pytest.param(False, None, False, id="no activity reading leaves it off"),
    ],
)
def test_quiet_flag_after_goes_off_only_when_the_activity_is_moving(
    quiet_reported, activity, want
):
    assert dw.quiet_flag_after(quiet_reported, activity) == want


# parse_args


@pytest.mark.parametrize(
    "argv, want",
    [
        pytest.param(
            ["E", "aaaa0001"],
            ("E", "aaaa0001", 60, None, None, False, False),
            id="the default pause is 60 and no ping options",
        ),
        pytest.param(
            ["E", "aaaa0001", "--every", "5"],
            ("E", "aaaa0001", 5, None, None, False, False),
            id="a whole number of seconds",
        ),
        pytest.param(
            ["E", "aaaa0001", "--every", "0.05"],
            ("E", "aaaa0001", 0.05, None, None, False, False),
            id="a fraction of a second",
        ),
        pytest.param(
            ["E", "aaaa0001", "--after-ping", "10"],
            ("E", "aaaa0001", 60, 10, None, False, False),
            id="--after-ping reads whole minutes",
        ),
        pytest.param(
            ["E", "aaaa0001", "--started", "16:40"],
            ("E", "aaaa0001", 60, None, "16:40", False, False),
            id="--started keeps the clock text",
        ),
        pytest.param(
            ["E", "aaaa0001", "--unknown-reported"],
            ("E", "aaaa0001", 60, None, None, True, False),
            id="--unknown-reported is a bare flag",
        ),
        pytest.param(
            [
                "--unknown-reported",
                "--quiet-reported",
                "E",
                "--started",
                "09:05",
                "aaaa0001",
                "--after-ping",
                "10",
                "--every",
                "5",
            ],
            ("E", "aaaa0001", 5, 10, "09:05", True, True),
            id="every option together, in any position",
        ),
        pytest.param(
            ["E", "aaaa0001", "--quiet-reported"],
            ("E", "aaaa0001", 60, None, None, False, True),
            id="--quiet-reported is a bare flag",
        ),
        pytest.param(["E"], None, id="no session is refused"),
        pytest.param([], None, id="no arguments are refused"),
        pytest.param(
            ["E", "aaaa0001", "extra"], None, id="a third positional is refused"
        ),
        pytest.param(
            ["E", "aaaa0001", "--soon", "5"], None, id="an unknown flag is refused"
        ),
        pytest.param(
            ["E", "aaaa0001", "--every"], None, id="--every with no value is refused"
        ),
        pytest.param(
            ["E", "aaaa0001", "--every", "soon"],
            None,
            id="a non-numeric --every is refused",
        ),
        pytest.param(
            ["E", "aaaa0001", "--every", "-1"],
            None,
            id="a negative --every is refused",
        ),
        pytest.param(
            ["E", "aaaa0001", "--after-ping"],
            None,
            id="--after-ping with no value is refused",
        ),
        pytest.param(
            ["E", "aaaa0001", "--after-ping", "soon"],
            None,
            id="a non-numeric --after-ping is refused",
        ),
        pytest.param(
            ["E", "aaaa0001", "--after-ping", "0"],
            None,
            id="a zero --after-ping is refused",
        ),
        pytest.param(
            ["E", "aaaa0001", "--after-ping", "-5"],
            None,
            id="a negative --after-ping is refused",
        ),
        pytest.param(
            ["E", "aaaa0001", "--after-ping", "2.5"],
            None,
            id="a fractional --after-ping is refused",
        ),
        pytest.param(
            ["E", "aaaa0001", "--started"],
            None,
            id="--started with no value is refused",
        ),
        pytest.param(
            ["E", "aaaa0001", "--started", "noon"],
            None,
            id="a non-clock --started is refused",
        ),
        pytest.param(
            ["E", "aaaa0001", "--started", "25:00"],
            None,
            id="an impossible --started is refused",
        ),
    ],
)
def test_parse_args_reads_the_epic_the_session_the_pause_and_the_ping_options(
    argv, want
):
    assert dw.parse_args(argv) == want


# main

CLOCK_READS = [at("17:00"), at("17:09"), at("17:10")]


def status_result(returncode, stdout):
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr="")


def test_a_watch_started_inside_the_ping_window_reports_quiet_once_the_clock_passes_it(
    monkeypatch, capsys
):
    answers = {
        ("address", "aaaa0001"): status_result(0, ""),
        (): status_result(0, "E running E.2 questions:0 dispatcher:alive\n"),
        ("show", "E"): status_result(0, "state: running\nactivity: 16:40 quiet\n"),
    }
    reads = iter(CLOCK_READS)
    monkeypatch.setattr(dw, "run_status", lambda *args: answers[args])
    monkeypatch.setattr(dw, "current_time", lambda: next(reads))
    sleeps = iter([None, None, None])  # a watch that never reports ends the test
    monkeypatch.setattr(dw.time, "sleep", lambda seconds: next(sleeps))

    code = dw.main(["E", "aaaa0001", "--after-ping", "10"])

    assert (code, capsys.readouterr().out) == (
        1,
        "E: dispatcher alive on E.2 but quiet since 16:40; may be hung\n",
    )


def test_quiet_reports_stay_off_until_activity_moves_then_resume(monkeypatch, capsys):
    shows = iter(
        [
            "state: running\nactivity: 16:40 quiet\n",
            "state: running\nactivity: 16:40 quiet\n",
            "state: running\nactivity: 16:55 moving\n",
            "state: running\nactivity: 16:56 quiet\n",
        ]
    )
    answers = {
        ("address", "aaaa0001"): lambda: status_result(0, ""),
        (): lambda: status_result(0, "E running E.2 questions:0 dispatcher:alive\n"),
        ("show", "E"): lambda: status_result(0, next(shows)),
    }
    monkeypatch.setattr(dw, "run_status", lambda *args: answers[args]())
    monkeypatch.setattr(dw, "current_time", lambda: at("17:00"))
    sleeps = iter([None, None, None])  # a watch that never reports ends the test
    monkeypatch.setattr(dw.time, "sleep", lambda seconds: next(sleeps))

    code = dw.main(["E", "aaaa0001", "--quiet-reported"])

    assert (code, capsys.readouterr().out) == (
        1,
        "E: dispatcher alive on E.2 but quiet since 16:56; may be hung\n",
    )
