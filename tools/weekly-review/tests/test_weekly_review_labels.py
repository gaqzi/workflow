"""labels.py: the model's labels and the sidecar rows made from them.

Solitary: parse_answer, sidecar_rows, sidecar_text, parse_sidecar and the
allowed values are pure (text and dicts in, text and dicts out). Sociable:
classify is the coordinator over the model; the model is replaced by
wr_resources.FakeModel, built with the answer texts the test wants. classify's
output carries everything the model said, so no call is read back.
"""

import json

import pytest
import wr
from weekly_review.labels import (
    ASKED,
    OUTCOMES,
    RECS,
    RUBRIC,
    SIDECAR_KEYS,
    classify,
    parse_answer,
    parse_sidecar,
    section_of,
    sidecar_rows,
    sidecar_text,
)
from wr_resources import FakeModel


def jsonl(*objects):
    return "".join(json.dumps(o) + "\n" for o in objects)


def test_an_answer_line_of_the_batch_is_read_as_a_label():
    assert parse_answer(jsonl(wr.answer()), ["H0001"]) == [wr.answer()]


@pytest.mark.parametrize(
    "junk",
    [
        pytest.param("Here are the labels for every row:", id="prose"),
        pytest.param("```json", id="a code fence open"),
        pytest.param("```", id="a code fence close"),
        pytest.param("", id="a blank line"),
        pytest.param(
            json.dumps(wr.answer(id="H9999")), id="an id that is not of the batch"
        ),
        pytest.param('["H0001"]', id="a JSON array"),
        pytest.param('"H0001"', id="a JSON string"),
        pytest.param(json.dumps({"turn_type": "decision"}), id="an object with no id"),
        pytest.param('{"id": "H0001", "sub": ', id="a cut-off object"),
    ],
)
def test_a_line_that_is_not_a_label_of_the_batch_is_ignored(junk):
    text = f"{junk}\n{json.dumps(wr.answer())}\n"

    assert parse_answer(text, ["H0001"]) == [wr.answer()]


def test_a_user_turn_answering_several_questions_gives_one_label_per_sub_in_order():
    text = jsonl(wr.answer(sub=1), wr.answer(sub=2, asked="scope"))

    assert parse_answer(text, ["H0001"]) == [
        wr.answer(sub=1),
        wr.answer(sub=2, asked="scope"),
    ]


def test_an_answer_with_no_line_gives_no_label():
    assert parse_answer("", ["H0001"]) == []


def test_the_asked_values_are_the_rubrics_categories():
    assert sorted(ASKED) == [
        "acceptance_readiness",
        "commit_land",
        "cost_gate",
        "freeze_text",
        "intent_why",
        "other",
        "process",
        "scope",
        "taste_wording",
        "technical",
        "undefined_behaviour",
    ]


def test_the_outcome_values_are_the_rubrics_outcomes():
    assert sorted(OUTCOMES) == [
        "accepted",
        "accepted_amended",
        "open_answered",
        "other_option",
        "rejected_redirected",
        "unclear",
    ]


def test_the_recommendation_values_are_yes_and_no():
    assert sorted(RECS) == ["no", "yes"]


def test_the_rubric_names_every_allowed_value_and_every_label_field():
    names = [
        *ASKED,
        *OUTCOMES,
        *RECS,
        "turn_type",
        "sub",
        "asked",
        "rec",
        "outcome",
        "mechanism",
    ]

    assert [name for name in names if name not in RUBRIC] == []


def test_a_decision_label_makes_the_sidecar_row_with_the_points_place_and_question():
    got = sidecar_rows([wr.point()], [wr.answer()])

    assert got == [wr.sidecar_row()]


def test_a_sub_given_as_digits_is_kept_as_an_int():
    got = sidecar_rows([wr.point()], [wr.answer(sub="2")])

    assert got == [wr.sidecar_row(sub=2)]


def test_a_label_without_a_sub_is_sub_1():
    label = {k: v for k, v in wr.answer().items() if k != "sub"}

    assert sidecar_rows([wr.point()], [label]) == [wr.sidecar_row(sub=1)]


def test_rows_are_ordered_by_id_then_sub():
    points = [wr.point(id="H0002"), wr.point(id="H0001")]
    answers = [
        wr.answer(id="H0002", sub=1),
        wr.answer(id="H0001", sub=2),
        wr.answer(id="H0001", sub=1),
    ]

    got = sidecar_rows(points, answers)

    assert [(row["id"], row["sub"]) for row in got] == [
        ("H0001", 1),
        ("H0001", 2),
        ("H0002", 1),
    ]


@pytest.mark.parametrize(
    "label",
    [
        pytest.param(wr.answer(asked="bogus"), id="an asked that is not a category"),
        pytest.param(wr.answer(asked=None), id="no asked"),
        pytest.param(wr.answer(rec="maybe"), id="a rec that is not yes or no"),
        pytest.param(
            wr.answer(outcome="bogus"), id="an outcome that is not one of the six"
        ),
        pytest.param(wr.answer(outcome=None), id="no outcome"),
    ],
)
def test_a_decision_label_with_an_invalid_value_does_not_count_and_the_row_is_unlabelled(
    label,
):
    got = sidecar_rows([wr.point()], [label])

    assert got == [wr.unlabelled_row()]


def test_a_point_with_no_label_is_an_unlabelled_row():
    assert sidecar_rows([wr.point()], []) == [wr.unlabelled_row()]


def test_a_point_labelled_only_with_another_turn_type_makes_no_row():
    got = sidecar_rows([wr.point()], [wr.answer(turn_type="pushback")])

    assert got == []


def test_an_invalid_decision_label_beside_a_label_of_another_turn_type_makes_no_row():
    got = sidecar_rows(
        [wr.point()],
        [wr.answer(asked="bogus"), wr.answer(sub=2, turn_type="preference")],
    )

    assert got == []


def test_a_valid_label_beside_an_invalid_one_gives_only_the_valid_row():
    got = sidecar_rows([wr.point()], [wr.answer(sub=1), wr.answer(sub=2, rec="maybe")])

    assert got == [wr.sidecar_row(sub=1)]


def test_the_sidecar_text_is_one_json_object_per_line_with_the_keys_in_the_written_order():
    row = wr.sidecar_row()

    got = sidecar_text([dict(reversed(row.items()))])

    assert got == (
        '{"id": "H0001", "sub": 1, "asked": "technical", "rec": "yes", '
        '"outcome": "accepted", "mechanism": "other", '
        '"ts": "2026-11-18T10:00:00.000Z", '
        '"project": "-Users-ba-workspace-skills--private", '
        '"path": "/home/u/.claude/projects/p/s.jsonl", "line": 3, '
        '"question": "Which db?", "section": null}\n'
    )


def test_an_unlabelled_row_is_written_with_nulls():
    got = sidecar_text([wr.unlabelled_row()])

    assert '"asked": null, "rec": null, "outcome": null, "mechanism": null' in got


def test_no_rows_make_an_empty_sidecar():
    assert sidecar_text([]) == ""


def test_the_sidecar_text_is_read_back_into_its_rows():
    rows = [wr.sidecar_row(), wr.unlabelled_row(id="H0002")]

    assert parse_sidecar(sidecar_text(rows)) == rows


def test_an_empty_sidecar_has_no_rows():
    assert parse_sidecar("") == []


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("not json\n", id="a line that is not JSON"),
        pytest.param("[1, 2]\n", id="a line that is JSON but not an object"),
        pytest.param(
            jsonl(wr.sidecar_row()) + "not json\n", id="a bad line after a good one"
        ),
    ],
)
def test_a_sidecar_with_a_line_that_is_not_a_json_object_raises_a_value_error(text):
    with pytest.raises(ValueError):
        parse_sidecar(text)


def test_a_batch_answered_by_the_model_gives_its_labels():
    model = FakeModel.answering(jsonl(wr.answer()))

    assert classify([wr.point()], model) == ([wr.answer()], [])


def test_a_label_for_an_id_that_is_not_in_the_batch_is_dropped():
    model = FakeModel.answering(jsonl(wr.answer(id="H0002"), wr.answer(id="H0001")))

    assert classify([wr.point()], model) == ([wr.answer(id="H0001")], [])


def test_prose_around_the_labels_is_ignored():
    model = FakeModel.answering("Sure, here you go:\n" + jsonl(wr.answer()) + "Done.\n")

    assert classify([wr.point()], model) == ([wr.answer()], [])


def test_each_batch_gets_its_own_call_and_the_labels_come_back_in_batch_order():
    many = [wr.point(id=f"H{n:04d}") for n in range(1, 52)]
    model = FakeModel.answering(
        jsonl(wr.answer(id="H0001")), jsonl(wr.answer(id="H0051"))
    )

    assert classify(many, model) == (
        [wr.answer(id="H0001"), wr.answer(id="H0051")],
        [],
    )


def test_no_points_make_no_call():
    assert classify([], FakeModel.unreachable()) == ([], [])


def test_a_batch_the_model_fails_gives_no_labels_and_its_row_count_and_message_as_a_failure():
    many = [wr.point(id=f"H{n:04d}") for n in range(1, 52)]
    model = FakeModel.failing_first(
        "claude failed with exit code 3", jsonl(wr.answer(id="H0051"))
    )

    assert classify(many, model) == (
        [wr.answer(id="H0051")],
        [(50, "claude failed with exit code 3")],
    )


def test_the_sidecar_keys_end_with_the_section():
    assert SIDECAR_KEYS[-1] == "section"


def test_a_point_with_a_section_gives_a_row_with_that_section():
    point = wr.point(section="Open for you")

    got = sidecar_rows([point], [wr.answer()])

    assert got == [wr.sidecar_row(section="Open for you")]


def test_an_unlabelled_row_also_gets_the_section_of_its_point():
    point = wr.point(section="Not safe to clear")

    got = sidecar_rows([point], [])

    assert got == [wr.unlabelled_row(section="Not safe to clear")]


@pytest.mark.parametrize(
    "text, want",
    [
        pytest.param("Open for you:\nWhich db?", "Open for you", id="open for you"),
        pytest.param("Not safe to clear: x", "Not safe to clear", id="not safe"),
        pytest.param(
            "Not safe to clear.", "Not safe to clear", id="not safe with a full stop"
        ),
        pytest.param(
            "Not safe to clear - two agents running",
            "Not safe to clear",
            id="not safe with a dash",
        ),
        pytest.param("Open for you", None, id="open for you needs its colon"),
        pytest.param("Shall I merge? reply go", "reply go", id="reply go"),
        pytest.param("Pick one\n1) pg\n2) sqlite", "numbered list", id="paren list"),
        pytest.param("Pick one\n10. pg", "numbered list", id="dot list"),
        pytest.param("1) pg", "numbered list", id="a list from the first character"),
        pytest.param("Pick one\n  2. pg", None, id="dot list indented"),
        pytest.param("Pick one\n\t10) pg", None, id="tab then digits"),
        pytest.param(
            "reply go\nOpen for you:", "reply go", id="the earliest candidate wins"
        ),
        pytest.param("open for you:", None, id="case matters"),
        pytest.param("Which db? About 1) maybe", None, id="a number mid-line"),
        pytest.param("Which db?", None, id="no candidate"),
        pytest.param("", None, id="no text"),
    ],
)
def test_the_section_is_the_candidate_that_occurs_earliest_in_the_agents_text(
    text, want
):
    assert section_of(text) == want


@pytest.mark.parametrize(
    "mechanism, kept",
    [
        pytest.param("skill_message", "skill_message", id="skill_message is kept"),
        pytest.param("ask_dialog", "ask_dialog", id="ask_dialog is kept"),
        pytest.param("bare_proceed", "bare_proceed", id="bare_proceed is kept"),
        pytest.param("other", "other", id="other is kept"),
        pytest.param("carrier pigeon", None, id="a string that is not a mechanism"),
        pytest.param(["other"], None, id="a list"),
        pytest.param({"name": "other"}, None, id="a dict"),
        pytest.param(None, None, id="null"),
    ],
)
def test_a_mechanism_outside_the_four_is_stored_as_null_and_the_decision_still_counts(
    mechanism, kept
):
    got = sidecar_rows([wr.point()], [wr.answer(mechanism=mechanism)])

    assert got == [wr.sidecar_row(mechanism=kept)]
