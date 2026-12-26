"""Contract: the recorded `claude agents --json --all` fixture still matches the real tool.

Needs the real `claude` on PATH, so it is marked `real_claude` and `slow`; the
human or the coordinator runs it once per feature (decision wf-hvf):

    uv run --frozen pytest tests/test_claude_agents_contract.py -m real_claude

The recording in tests/fixtures/claude_agents.json has no `pid` key on any
entry: no listed agent was running when it was taken, and the real tool leaves
pid out for an agent that is not. So the shape of pid is checked here, when a
real entry has one, and not by the fixture.

Every fixture entry is a background agent, so the two tests that check the
fixture's keys skip when the real listing has no background entry: the
contract is unverified there, not broken.

The last test also checks that a real listing carries a pid on at least one
entry, which dispatch-status relies on to tell a sandboxed (blind) listing
from a real one. It runs only inside a Claude Code session (CLAUDECODE set)
and outside the sandbox (SANDBOX_RUNTIME unset), where a live agent, the
session itself, is listed; anywhere else it skips.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

pytestmark = [pytest.mark.slow, pytest.mark.real_claude]

RECORDING = Path(__file__).resolve().parent / "fixtures/claude_agents.json"
READ_BY_SCRIPT = {"id", "sessionId", "state", "cwd"}


@pytest.fixture(scope="module")
def real_listing():
    if shutil.which("claude") is None:
        pytest.fail("a real claude is required on PATH for the real_claude contract")
    result = subprocess.run(
        ["claude", "agents", "--json", "--all"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@pytest.fixture(scope="module")
def real_background(real_listing):
    background = [entry for entry in real_listing if entry.get("kind") == "background"]
    if not background:
        pytest.skip(
            "no background agent in `claude agents --json --all`: the fixture's "
            "entries are background ones, so the contract is unverified; start one "
            "with claude --bg, then rerun this"
        )
    return background


def test_every_background_entry_has_the_fields_the_script_reads(real_background):
    assert [sorted(READ_BY_SCRIPT - entry.keys()) for entry in real_background] == [
        []
    ] * len(real_background)


def test_every_key_in_the_fixture_is_a_key_the_real_tool_emits(real_background):
    real_keys = set().union(*(entry.keys() for entry in real_background))
    fixture_keys = set().union(*(e.keys() for e in json.loads(RECORDING.read_text())))

    assert fixture_keys - {"pid"} - real_keys == set()


def test_a_pid_in_a_real_entry_is_an_int_under_the_fixture_field_name(real_listing):
    pids = [entry["pid"] for entry in real_listing if "pid" in entry]
    if not pids:
        pytest.skip(
            "no live agent with a pid in `claude agents --json --all`; the pid "
            "field is unverified: run this once outside the sandbox with a live "
            "agent, as wf-hvf says"
        )

    real_keys = set().union(*(entry.keys() for entry in real_listing))

    assert (
        [type(pid).__name__ for pid in pids] == ["int"] * len(pids),
        "pid" in real_keys,
    ) == (True, True)


def test_a_real_listing_in_a_claude_code_session_has_an_entry_with_a_pid(real_listing):
    if "CLAUDECODE" not in os.environ or "SANDBOX_RUNTIME" in os.environ:
        pytest.skip(
            "needs a live Claude Code session outside the sandbox: CLAUDECODE "
            "unset or SANDBOX_RUNTIME set, so the listing may carry no pid"
        )

    assert any("pid" in entry for entry in real_listing)
