"""Black-box: script/session-cost run as a process against the fake ccli.

Five scenarios live here, each driven through the real entry point:

- `show --json` lists each turn with its own tokens (the invariant test);
- `show` refuses when ccli's log lacks a turn's tokens;
- `show` refuses an unknown session with ccli's own message;
- `show --json` nests an agent's child under it with the subtree and its cost;
- `show --json` reports the gap between ccli and the turns as unlogged.

The file is small because every other behaviour is tested in the lowest layer
that can see it. The text view and its rounding are render.py's solitary unit
tests. Folding, totals, the main-file count, the one-model rule, the refusal
for turns that do not add up to the main transcript and the refusal for an
agent whose parent names no files[] entry are model.py's and transcript.py's
solitary unit tests. The data flow (show, then log by full id, then transcript
reads, nothing on stdout before the model is built) and that a refusal exits 1
with stdout empty are cli.py's sociable test with ccli.py mocked. The fake
ccli is pinned to recorded real output by tests/contract.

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


def only_output(count):
    return a.tokens().zero().with_output(count).build()


def session_with_agents():
    """Fixture session S: turn 6 started agent I (opus) and its child T (sonnet)."""
    show = a.show().with_files(
        [
            a.show_file().with_tokens(only_output(6222)).build(),
            a.show_file().implementer().with_turn(6).build(),
            a.show_file().test_writer().with_turn(6).build(),
        ]
    )
    log = a.log().with_turns(
        [
            a.log_turn()
            .with_seq(6)
            .with_headline("1: yes, this is fair")
            .with_tokens(only_output(6222))
            .with_cost(0.25)
            .build()
        ]
    )
    return show.build(), log.build()


def session_with_unlogged():
    """Fixture session S: ccli counts opus 10000 and sonnet 900 output, the turns and agents 9500 and 900."""
    show = (
        a.show()
        .with_by_model(
            [
                a.show_model().with_tokens(only_output(10000)).build(),
                a.show_model()
                .with_name(a.SONNET)
                .with_tokens(only_output(900))
                .build(),
            ]
        )
        .with_unlogged_usd(9.86)
        .with_files(
            [
                a.show_file().with_tokens(only_output(5500)).build(),
                a.show_file().implementer().with_turn(1).build(),
                a.show_file().test_writer().with_turn(1).build(),
            ]
        )
    )
    log = a.log().with_turns([a.log_turn().with_tokens(only_output(5500)).build()])
    return show.build(), log.build()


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


def test_show_json_nests_an_agent_s_child_under_it_with_the_subtree_and_its_cost(
    fake_ccli_on_path,
):
    show, log = session_with_agents()
    fake_ccli_on_path.serve(show=show, log=log, agent_models={"test": a.SONNET})
    implementer = (
        a.agent()
        .with_children([a.agent().test_writer().build()])
        .with_subtree({a.MODEL: only_output(4000), a.SONNET: only_output(900)})
        .with_subtree_cost_usd(1.7)
        .with_subtree_cost_by_model({a.MODEL: 1.5, a.SONNET: 0.2})
    )

    got = observed_json(fake_ccli_on_path.run("show", SESSION, "--json"))

    assert got["turns"][0]["agents"] == [implementer.build()]


def test_show_json_gives_the_gap_between_ccli_and_the_turns_as_unlogged(
    fake_ccli_on_path,
):
    show, log = session_with_unlogged()
    fake_ccli_on_path.serve(show=show, log=log, agent_models={"test": a.SONNET})
    want = (
        a.output()
        .with_unlogged({a.MODEL: only_output(500)})
        .with_unlogged_cost_usd(9.86)
        .build()
    )

    got = observed_json(fake_ccli_on_path.run("show", SESSION, "--json"))

    assert {key: got[key] for key in ("unlogged", "unlogged_cost_usd")} == {
        key: want[key] for key in ("unlogged", "unlogged_cost_usd")
    }
