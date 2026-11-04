"""Black-box: script/session-cost run as a process against the fake ccli.

Only the scenarios the story marks black-box live here (the first scenario of
the agents story included), so the file is small. Everything else moved to the layer that can see it: the text view and
its rounding to render.py's solitary unit tests; folding, totals, the main-file
count and the one-model rule to model.py and transcript.py solitary units; the
data flow (show, then log by full id, then transcript reads, nothing on stdout
before the model is built) to cli.py's sociable test with ccli.py mocked. The
fake ccli is pinned to recorded real output by tests/contract. The refusal for
an agent whose parent names no files[] entry is not here: model.py's solitary
test pins the exit message and cli.py's sociable test pins that a refusal exits
1 with stdout empty, so a process run would only repeat them.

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
            a.show_file().build(),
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
