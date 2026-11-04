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

from ccli_recorded import (
    UNKNOWN_REF,
    log_read,
    recorded_log,
    recorded_show,
    recorded_unknown,
    shape,
    show_read,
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
