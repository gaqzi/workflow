"""cli.main: the coordinator, with ccli.show, ccli.log and transcript.model_of mocked.

Every answer is configured by the test; a collaborator the test did not
configure fails when called. Verified: exit code, stdout and stderr, never
the calls. Data flow is checked through the answers: log answers only for the
id show reported, so an id taken from anywhere else fails the test.
"""

import json

import a
import pytest
from session_cost import ccli, cli, transcript
from session_cost.shape import Refusal

REF = "42c4bb07"
FULL_ID = "42c4bb07-92d9-4623-920b-16106dd84199"
MAIN_MODEL = "claude-fable-9-9"
IMPL_MODEL = "claude-impl-1-1"
TEST_MODEL = "claude-test-2-2"
TITLE = "Mocked session title"


def never(name):
    def called(*args):
        raise AssertionError(f"{name} was called but the test configured no answer")

    return called


def answers(value):
    return lambda *args: value


def fails(message):
    def called(*args):
        raise Refusal(message)

    return called


def shown(show):
    """ccli.show answers only for the ref the test passes."""
    return lambda ref: {REF: show}[ref]


def logged(log):
    """ccli.log answers only for the full session id show reported."""
    return lambda session_id: {FULL_ID: log}[session_id]


def per_path(table):
    """transcript.model_of answers by the path asked for; a path not in the table fails."""
    return lambda path, tokens: table[path](path, tokens)


def collaborators(**answering):
    return {
        "show": never("ccli.show"),
        "log": never("ccli.log"),
        "model_of": never("transcript.model_of"),
        **answering,
    }


def happy():
    return collaborators(
        show=shown(
            a.show()
            .with_title(TITLE)
            .with_by_model([a.show_model().with_name(MAIN_MODEL).build()])
            .build()
        ),
        log=logged(a.log().build()),
        model_of=answers(MAIN_MODEL),
    )


def run(monkeypatch, capsys, answering, *argv):
    monkeypatch.setattr(ccli, "show", answering["show"])
    monkeypatch.setattr(ccli, "log", answering["log"])
    monkeypatch.setattr(transcript, "model_of", answering["model_of"])
    code = cli.main(["show", REF, *argv])
    captured = capsys.readouterr()
    return {"exit": code, "stdout": captured.out, "stderr": captured.err}


def expected_output():
    return (
        a.output()
        .with_session(
            a.session()
            .with_title(TITLE)
            .with_totals({MAIN_MODEL: a.session().build()["totals"][a.MODEL]})
            .build()
        )
        .with_turns(
            [
                a.turn().with_model(MAIN_MODEL).build(),
                a.turn().bead().with_model(MAIN_MODEL).build(),
            ]
        )
    )


def refusal(message):
    return {"exit": 1, "stdout": "", "stderr": message + "\n"}


def test_show_json_prints_the_model_built_from_what_the_collaborators_answered(
    monkeypatch, capsys
):
    got = run(monkeypatch, capsys, happy(), "--json")

    assert {**got, "stdout": json.loads(got["stdout"])} == {
        "exit": 0,
        "stdout": expected_output().build(),
        "stderr": "",
    }


def test_show_without_json_prints_the_text_view_starting_with_the_title(
    monkeypatch, capsys
):
    got = run(monkeypatch, capsys, happy())

    assert {**got, "stdout": got["stdout"].split("\n")[0]} == {
        "exit": 0,
        "stdout": TITLE,
        "stderr": "",
    }


@pytest.mark.parametrize(
    ("answering", "message"),
    [
        pytest.param(
            collaborators(show=fails('ccli: no session matches "zzzzzzzz"')),
            'ccli: no session matches "zzzzzzzz"',
            id="an_id_ccli_does_not_know_prints_ccli_s_own_message_verbatim",
        ),
        pytest.param(
            collaborators(
                show=shown(a.show().build()), log=fails("ccli log could not run")
            ),
            "ccli log could not run",
            id="a_refusal_from_ccli_log_is_printed",
        ),
        pytest.param(
            collaborators(
                show=shown(a.show().build()),
                log=logged(a.log().build()),
                model_of=fails("/sessions/42c4bb07.jsonl holds several models"),
            ),
            "/sessions/42c4bb07.jsonl holds several models",
            id="a_refusal_from_the_transcript_read_is_printed",
        ),
        pytest.param(
            collaborators(
                show=shown(a.show().with_files([]).build()),
                log=logged(a.log().build()),
            ),
            "ccli show JSON has 0 main files, expected 1",
            id="a_refusal_from_building_the_model_is_printed",
        ),
    ],
)
def test_a_refusal_exits_1_with_its_message_on_stderr_and_prints_nothing_else(
    monkeypatch, capsys, answering, message
):
    got = run(monkeypatch, capsys, answering, "--json")

    assert got == refusal(message)


def with_subagents():
    return a.show().with_files(
        [
            a.show_file().build(),
            a.show_file().implementer().build(),
            a.show_file().test_writer().build(),
        ]
    )


def subagent_models(test_writer):
    return per_path(
        {
            a.MAIN_PATH: answers(MAIN_MODEL),
            a.IMPL_PATH: answers(IMPL_MODEL),
            a.TEST_PATH: test_writer,
        }
    )


def test_each_subagent_entry_is_placed_under_the_model_read_from_its_own_transcript(
    monkeypatch, capsys
):
    answering = collaborators(
        show=shown(with_subagents().build()),
        log=logged(a.log().build()),
        model_of=subagent_models(answers(TEST_MODEL)),
    )
    child = a.agent().test_writer().with_model(TEST_MODEL)
    implementer = (
        a.agent()
        .with_model(IMPL_MODEL)
        .with_children([child.build()])
        .with_subtree(
            {
                IMPL_MODEL: a.tokens().zero().with_output(4000).build(),
                TEST_MODEL: a.tokens().zero().with_output(900).build(),
            }
        )
        .with_subtree_cost_usd(1.7)
        .with_subtree_cost_by_model({IMPL_MODEL: 1.5, TEST_MODEL: 0.2})
    )
    first_turn = (
        a.turn()
        .with_model(MAIN_MODEL)
        .with_agents([implementer.build()])
        .with_total(
            {
                MAIN_MODEL: a.tokens().build(),
                IMPL_MODEL: a.tokens().zero().with_output(4000).build(),
                TEST_MODEL: a.tokens().zero().with_output(900).build(),
            }
        )
        .with_total_cost_usd(1.99)
        .with_total_cost_by_model({MAIN_MODEL: 0.29, IMPL_MODEL: 1.5, TEST_MODEL: 0.2})
    )

    got = run(monkeypatch, capsys, answering, "--json")

    assert {**got, "stdout": json.loads(got["stdout"])["turns"]} == {
        "exit": 0,
        "stdout": [first_turn.build(), a.turn().bead().with_model(MAIN_MODEL).build()],
        "stderr": "",
    }


def test_a_refusal_reading_a_subagent_transcript_is_printed_and_nothing_else(
    monkeypatch, capsys
):
    message = f"{a.TEST_PATH} holds several models"
    answering = collaborators(
        show=shown(with_subagents().build()),
        log=logged(a.log().build()),
        model_of=subagent_models(fails(message)),
    )

    got = run(monkeypatch, capsys, answering, "--json")

    assert got == refusal(message)
