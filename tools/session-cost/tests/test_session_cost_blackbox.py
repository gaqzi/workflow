"""Black-box: script/session-cost run as a process against the fake ccli.

Only the two scenarios the story marks black-box live here, so the file is
small. Everything else moved to the layer that can see it: the text view and
its rounding to render.py's solitary unit tests; folding, totals, the main-file
count and the one-model rule to model.py and transcript.py solitary units; the
data flow (show, then log by full id, then transcript reads, nothing on stdout
before the model is built) to cli.py's sociable test with ccli.py mocked. The
fake ccli is pinned to recorded real output by tests/contract.

Style: expected values are built from the `a` builders (`a.output()`, ...);
the invariant test comes first.
"""

import json

import a
from ccli_recorded import recorded_log

SESSION = "42c4bb07"


def refusal(**overrides):
    return {"exit": 1, "stdout": "", "stderr": "", **overrides}


def observed_json(done):
    return json.loads(done.stdout)


def observed_refusal(done):
    return {
        "exit": done.returncode,
        "stdout": done.stdout,
        "stderr": done.stderr.strip(),
    }


def log_without_tokens(log, index):
    del log["turns"][index]["tokens"]
    return log


def test_show_json_lists_each_turn_with_its_own_tokens(fake_ccli_on_path):
    got = observed_json(fake_ccli_on_path.run("show", SESSION, "--json"))

    assert got == a.output().build()


def test_show_refuses_when_ccli_log_lacks_a_turns_tokens(fake_ccli_on_path):
    fake_ccli_on_path.serve(log=log_without_tokens(recorded_log(), 1))

    got = observed_refusal(fake_ccli_on_path.run("show", SESSION))

    assert got == refusal(stderr="ccli log JSON lacks turns[1].tokens")


def test_show_refuses_an_unknown_session_with_ccli_own_message(fake_ccli_on_path):
    got = observed_refusal(fake_ccli_on_path.run("show", "zzzzzzzz"))

    assert got == refusal(stderr='ccli: no session matches "zzzzzzzz"')
