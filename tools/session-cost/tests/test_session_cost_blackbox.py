"""Black-box: script/session-cost run as a process against the fake ccli.

Only the two scenarios the story marks black-box live here, so the file is
small. Everything else moved to the layer that can see it: the text view and
its rounding to render.py's solitary unit tests; folding, totals, the main-file
count and the one-model rule to model.py and transcript.py solitary units; the
data flow (show, then log by full id, then transcript reads, nothing on stdout
before the model is built) to cli.py's sociable test with ccli.py mocked. The
fake ccli is pinned to recorded real output by tests/contract.

Style: expected values are literals built from overrides functions
(`output`, `turn`, ...); the invariant test comes first.
"""

import json

from ccli_recorded import recorded_log

SESSION = "42c4bb07"
MODEL = "claude-opus-5-5"


def tokens(**overrides):
    return {
        "input": 8,
        "output": 844,
        "cache_read": 138217,
        "cache_write": 31138,
        **overrides,
    }


def turn(**overrides):
    return {
        "seq": 1,
        "kind": "human",
        "headline": "Load workflow:majordomo. Goal: run the whole-skill eval",
        "own": {MODEL: tokens()},
        "total": {MODEL: tokens()},
        "own_cost_usd": 0.29,
        "total_cost_usd": 0.29,
        "agents": [],
        "folded": [],
        **overrides,
    }


def bead_turn(**overrides):
    second = tokens(input=10, output=2093, cache_read=184083, cache_write=4288)
    return turn(
        seq=2,
        headline="the evals are supposed to be run because of a bead",
        own={MODEL: second},
        total={MODEL: second},
        own_cost_usd=0.11,
        total_cost_usd=0.11,
        **overrides,
    )


def session(**overrides):
    return {
        "id": "42c4bb07-92d9-4623-920b-16106dd84199",
        "title": "Whole-skill eval check for majordomo",
        "live": False,
        "totals": {
            MODEL: tokens(input=18, output=2937, cache_read=322300, cache_write=35426)
        },
        "cost_usd": 0.65,
        **overrides,
    }


def output(**overrides):
    return {
        "session": session(),
        "turns": [turn(), bead_turn()],
        "unlogged": {},
        "unlogged_cost_usd": 0.25,
        **overrides,
    }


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

    assert got == output()


def test_show_refuses_when_ccli_log_lacks_a_turns_tokens(fake_ccli_on_path):
    fake_ccli_on_path.serve(log=log_without_tokens(recorded_log(), 1))

    got = observed_refusal(fake_ccli_on_path.run("show", SESSION))

    assert got == refusal(stderr="ccli log JSON lacks turns[1].tokens")
