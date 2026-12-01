"""The pure functions of majordomo's dispatch-watch script.

Solitary unit layer: data in, data out, no subprocess, no mock. Running
dispatch-status, sleeping between polls and printing are the coordinator,
which tests/test_dispatch_watch_blackbox.py covers.

State nouns:
- poll: the arguments of one `step`: the epic, what `parse_address` made of
  `dispatch-status address <session>`, what `find_entry` made of the listing,
  and whether an earlier poll already saw the epic's dispatch line.
  The default poll is a live dispatcher running E.2 that has not been seen
  yet, which stays silent.
- entry: `find_entry`'s answer, None, "no-status" or (state, story_or_None).
"""

import importlib.machinery
import importlib.util
from pathlib import Path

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
        **overrides,
    }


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


# parse_args


@pytest.mark.parametrize(
    "argv, want",
    [
        pytest.param(
            ["E", "aaaa0001"], ("E", "aaaa0001", 60), id="the default pause is 60"
        ),
        pytest.param(
            ["E", "aaaa0001", "--every", "5"],
            ("E", "aaaa0001", 5),
            id="a whole number of seconds",
        ),
        pytest.param(
            ["E", "aaaa0001", "--every", "0.05"],
            ("E", "aaaa0001", 0.05),
            id="a fraction of a second",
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
    ],
)
def test_parse_args_reads_the_epic_the_session_and_the_pause(argv, want):
    assert dw.parse_args(argv) == want
