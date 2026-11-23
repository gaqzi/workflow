"""Contract: the recorded `claude agents --json --all` fixture still matches the real tool.

Needs the real `claude` on PATH, so it is marked `real_claude` and `slow`; the
human or the coordinator runs it once per feature (decision wf-hvf):

    uv run --frozen pytest tests/test_claude_agents_contract.py -m real_claude

The recording in tests/fixtures/claude_agents.json has no `pid` key on any
entry: no listed agent was running when it was taken, and the real tool leaves
pid out for an agent that is not. So the shape of pid is checked here, when a
real entry has one, and not by the fixture.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

pytestmark = [pytest.mark.slow, pytest.mark.real_claude]

RECORDING = Path(__file__).resolve().parent / "fixtures/claude_agents.json"
READ_BY_SCRIPT = {"id", "sessionId", "state"}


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


def test_every_background_entry_has_the_fields_the_script_reads(real_listing):
    background = [entry for entry in real_listing if entry.get("kind") == "background"]

    assert [sorted(READ_BY_SCRIPT - entry.keys()) for entry in background] == [
        []
    ] * len(background)


def test_every_key_in_the_fixture_is_a_key_the_real_tool_emits(real_listing):
    real_keys = set().union(*(entry.keys() for entry in real_listing))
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
