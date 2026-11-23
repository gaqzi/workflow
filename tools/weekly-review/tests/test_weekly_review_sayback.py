"""Solitary units for sayback.one_line and say_prompt; sociable say_back with the model replaced by a fake.

`one_line` and `say_prompt` are pure. `say_back(rules, model)` is a coordinator:
for the first MAX_RULES rules it makes one `model.answer(say_prompt(text))` call
each, never retried, and returns `(said, not_said)`. Its only collaborator is
the model; every answer comes from the test (`FakeModel` answers by call order,
`PromptModel` by the exact prompt, so the prompt each rule gets is proven by
the answer that comes back). A rule of the 21st on is never sent: the fake
refuses a call it has no answer for.
"""

import pytest
from weekly_review.sayback import MAX_RULES, one_line, say_back, say_prompt
from wr_resources import FakeModel, PromptModel


def rule(overrides=None):
    return {
        "path": "workflow/skills/dispatch/SKILL.md",
        "line": 120,
        "text": "Dispatch merges only after the user says yes.",
        **(overrides or {}),
    }


def said(overrides=None):
    return {
        "path": "workflow/skills/dispatch/SKILL.md",
        "line": 120,
        "say": "The distinctive sentence the model gave.",
        **(overrides or {}),
    }


def test_one_changed_rule_is_said_back_in_the_models_sentence():
    got = say_back(
        [rule()], FakeModel.answering("The distinctive sentence the model gave.")
    )

    assert got == ([said()], 0)


def test_the_max_is_twenty_rules():
    assert MAX_RULES == 20


@pytest.mark.parametrize(
    "answer, line",
    [
        pytest.param("One sentence.", "One sentence.", id="one line as given"),
        pytest.param("  padded \n", "padded", id="padding is stripped"),
        pytest.param("Two\nlines  here.\n", "Two lines here.", id="lines are joined"),
        pytest.param(
            "a\t\tb \r\n c", "a b c", id="every run of whitespace is one space"
        ),
        pytest.param("", "", id="an empty answer stays empty"),
    ],
)
def test_an_answer_is_shown_as_one_line(answer, line):
    assert one_line(answer) == line


def test_the_prompt_asks_for_a_sentence_and_ends_with_the_paragraph_alone():
    prompt = say_prompt("PARAGRAPH-TEXT")

    assert {
        "paragraph_last": prompt.endswith("PARAGRAPH-TEXT"),
        "paragraph_count": prompt.count("PARAGRAPH-TEXT"),
        "asks_for_a_sentence": "sentence" in prompt,
    } == {"paragraph_last": True, "paragraph_count": 1, "asks_for_a_sentence": True}


def test_each_rule_is_sent_with_its_own_paragraph_and_answered_in_order():
    rules = [
        rule({"line": 3, "text": "Alpha rule."}),
        rule({"line": 9, "text": "Beta rule."}),
    ]
    model = PromptModel.answering(
        {
            say_prompt("Alpha rule."): "Says alpha.",
            say_prompt("Beta rule."): "Says beta.",
        }
    )

    assert say_back(rules, model) == (
        [
            said({"line": 3, "say": "Says alpha."}),
            said({"line": 9, "say": "Says beta."}),
        ],
        0,
    )


def test_an_answer_over_several_lines_is_said_as_one_line():
    got = say_back([rule()], FakeModel.answering("Merges only\nafter  a yes.\n"))

    assert got == ([said({"say": "Merges only after a yes."})], 0)


def test_a_failed_call_is_shown_as_a_failure_and_the_next_rule_is_still_asked():
    rules = [rule({"line": 3}), rule({"line": 9})]
    model = FakeModel.failing_first("claude failed with exit code 1", "Second says.")

    assert say_back(rules, model) == (
        [
            said({"line": 3, "say": "say-back failed: claude failed with exit code 1"}),
            said({"line": 9, "say": "Second says."}),
        ],
        0,
    )


def test_a_blank_answer_is_shown_as_a_failure():
    assert say_back([rule()], FakeModel.answering("  \n ")) == (
        [said({"say": "say-back failed: empty answer"})],
        0,
    )


def test_a_failure_is_not_retried():
    model = FakeModel.failing("claude failed with exit code 1")

    assert say_back([rule()], model) == (
        [said({"say": "say-back failed: claude failed with exit code 1"})],
        0,
    )


def test_no_rules_make_no_call():
    assert say_back([], FakeModel.unreachable()) == ([], 0)


def test_more_than_twenty_rules_say_back_the_first_twenty_and_count_the_rest():
    rules = [rule({"line": n}) for n in range(1, 24)]
    model = FakeModel.answering(*[f"Says {n}." for n in range(1, 21)])

    got_said, not_said = say_back(rules, model)

    assert (
        [(row["line"], row["say"]) for row in got_said][-2:],
        len(got_said),
        not_said,
    ) == ([(19, "Says 19."), (20, "Says 20.")], 20, 3)


def test_exactly_twenty_rules_leave_none_unsaid():
    rules = [rule({"line": n}) for n in range(1, 21)]
    model = FakeModel.answering(*["Says." for _ in range(20)])

    got_said, not_said = say_back(rules, model)

    assert (len(got_said), not_said) == (20, 0)
