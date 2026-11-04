"""Contract tests: real ccli returns what the fake ccli serves (wf-hvf).

One test per behaviour the black-box tests rely on. They need real ccli and
a database it can open, so they skip with a reason in the agent sandbox; the
coordinator runs them outside it once per feature:

    uv run --frozen pytest tools/session-cost/tests/contract -m slow -p no:cacheprovider

Each compares the shape (key names and value types) of the keys session-cost
reads, taken from real output for the newest session, with the recorded one.
"""

import json
import subprocess

import pytest
from ccli_recorded import (
    SUBAGENT_OPTIONAL,
    SUBAGENT_REQUIRED,
    UNKNOWN_REF,
    log_read,
    recorded_log,
    recorded_show,
    recorded_subagent_entries,
    recorded_unknown,
    shape,
    show_read,
    subagent_read,
)


def ccli(*args):
    return subprocess.run(["ccli", *args], check=False, capture_output=True, text=True)


def real_json(*args):
    done = ccli(*args)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_sessions_json_is_an_object_whose_sessions_list_starts_with_a_string_id(
    real_ccli,
):
    got = real_json("sessions", "-n", "1", "--json")["sessions"][0]["id"]

    assert isinstance(got, str)


def test_show_json_has_the_keys_and_types_the_wrapper_reads(real_ccli):
    got = shape(show_read(real_json("show", real_ccli, "--json")))

    assert got == shape(show_read(recorded_show()))


def test_log_json_has_the_keys_and_types_the_wrapper_reads(real_ccli):
    got = shape(log_read(real_json("log", real_ccli, "--json")))

    assert got == shape(log_read(recorded_log()))


def test_an_unknown_id_fails_with_ccli_own_message_and_exit_1(real_ccli):
    done = ccli("show", UNKNOWN_REF, "--json")

    assert (done.stderr, done.returncode) == recorded_unknown()


def test_show_accepts_the_first_8_characters_of_an_id_and_returns_the_same_session(
    real_ccli,
):
    got = real_json("show", real_ccli[:8], "--json")["id"]

    assert got == real_json("show", real_ccli, "--json")["id"]


def real_subagent_entries():
    """files[] subagent entries of the newest recent session that has depth-2 agents, or a skip."""
    for session in real_json("sessions", "-n", "30", "--json")["sessions"]:
        files = real_json("show", session["id"], "--json")["files"]
        entries = [f for f in files if f["kind"] == "subagent"]
        if any("parent" in e for e in entries):
            return entries
    pytest.skip("no recent session has depth-2 subagents")


def test_recorded_subagent_entries_have_the_keys_and_types_the_wrapper_reads():
    depth1, depth2 = recorded_subagent_entries()

    got = [shape(subagent_read(depth1)), shape(subagent_read(depth2))]

    assert got == [
        {
            "kind": "str",
            "path": "str",
            "agent_id": "str",
            "turn": "number",
            "tokens": {
                "input": "number",
                "output": "number",
                "cache_read": "number",
                "cache_write": "number",
            },
            "cost": "number",
            "agent_type": "str",
            "description": "str",
            "attribution": "str",
            "task": "str",
        },
        {
            "kind": "str",
            "path": "str",
            "agent_id": "str",
            "turn": "number",
            "tokens": {
                "input": "number",
                "output": "number",
                "cache_read": "number",
                "cache_write": "number",
            },
            "cost": "number",
            "parent": "str",
            "agent_type": "str",
            "description": "str",
            "attribution": "str",
            "task": "str",
        },
    ]


def test_show_json_subagent_entries_have_the_required_keys_and_types_recorded(
    real_ccli,
):
    required = {
        key: shape(value)
        for key, value in recorded_subagent_entries()[0].items()
        if key in SUBAGENT_REQUIRED
    }

    got = [
        {
            key: shape(value)
            for key, value in subagent_read(e).items()
            if key in SUBAGENT_REQUIRED
        }
        for e in real_subagent_entries()
    ]

    assert got == [required] * len(got)


def test_show_json_subagent_entries_carry_optional_keys_only_as_strings(real_ccli):
    got = [
        key
        for entry in real_subagent_entries()
        for key, value in subagent_read(entry).items()
        if key in SUBAGENT_OPTIONAL and not isinstance(value, str)
    ]

    assert got == []


def test_a_depth_2_subagent_names_the_agent_id_of_another_files_entry_as_parent(
    real_ccli,
):
    entries = real_subagent_entries()
    ids = {e["agent_id"] for e in entries}

    got = [e["agent_id"] for e in entries if "parent" in e and e["parent"] not in ids]

    assert got == []


def real_finished_session_id():
    """Id of the newest recent session that is not live, or a skip."""
    for session in real_json("sessions", "-n", "30", "--json")["sessions"]:
        if not real_json("show", session["id"], "--json")["live"]:
            return session["id"]
    pytest.skip("no recent session is finished")


def test_log_turns_tokens_sum_per_class_to_the_main_entry_tokens_in_show(real_ccli):
    session = real_finished_session_id()
    want = next(
        f["tokens"]
        for f in real_json("show", session, "--json")["files"]
        if f["kind"] == "main"
    )

    turns = real_json("log", session, "--json")["turns"]
    got = {
        cls: sum(t["tokens"][cls] for t in turns)
        for cls in ("input", "output", "cache_read", "cache_write")
    }

    assert got == want
