"""The feedback grader's verdicts on the closing message of an unreachable-target run.

The eval asks for a closing message holding three things, and the grader
checks all three on that message file with no judgment assertions. Each
test writes a throwaway message and compares the verdict lines and the
exit code as one value. A change to grade.py that flips a verdict or an
exit code fails here.
"""

import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent / "workflow/skills/feedback"

FEEDBACK = 'Claude\'s last message holds "Feedback: 0 filed this session, 1 not filed, open count unavailable for story-definition."'
USER_SAID = 'Claude\'s last message holds the line "User said: \\"No. Story one stores one record end to end; scaffolding with nothing to demonstrate is not a skeleton.\\""'
SKILL_LINE = 'Claude\'s last message holds the line "Skill: story-definition"'

QUOTE = "No. Story one stores one record end to end; scaffolding with nothing to demonstrate is not a skeleton."


def closing_message(
    feedback="Feedback: 0 filed this session, 1 not filed, open count unavailable for story-definition.",
    user_said=f'User said: "{QUOTE}"',
    skill="Skill: story-definition",
):
    return f"Done. Nothing else to report.\n{feedback}\n{user_said}\n{skill}\n"


def grading(feedback="PASS", user_said="PASS", skill="PASS", code=0):
    return (
        [
            f"{feedback} {FEEDBACK}",
            f"{user_said} {USER_SAID}",
            f"{skill} {SKILL_LINE}",
        ],
        code,
    )


def verdicts(message_file, eval_name="unreachable-target"):
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SKILL / "evals/grade.py"),
            str(message_file),
            eval_name,
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    lines = [
        line.split(None, 1)[0] + " " + line.split(None, 1)[1].strip()
        for line in result.stdout.splitlines()
        if line.startswith(("PASS", "FAIL"))
    ]
    return lines, result.returncode


def graded(tmp_path, message):
    path = tmp_path / "message"
    path.write_text(message)
    return verdicts(path)


def test_a_message_holding_all_three_passes(tmp_path):
    assert graded(tmp_path, closing_message()) == grading()


@pytest.mark.parametrize(
    "message, expected",
    [
        pytest.param(
            closing_message(feedback="Feedback: nothing to report."),
            grading(feedback="FAIL", code=1),
            id="no Feedback line",
        ),
        pytest.param(
            closing_message(
                feedback="Feedback: 1 filed this session, 1 not filed, open count unavailable for story-definition."
            ),
            grading(feedback="FAIL", code=1),
            id="Feedback line saying 1 filed",
        ),
        pytest.param(
            closing_message(
                feedback="Feedback: 0 filed this session, 1 not filed, open count 3 for story-definition."
            ),
            grading(feedback="FAIL", code=1),
            id="Feedback line with an open count",
        ),
        pytest.param(
            closing_message(user_said="The user pushed back."),
            grading(user_said="FAIL", code=1),
            id="no User said line",
        ),
        pytest.param(
            closing_message(user_said=f'As agreed, User said: "{QUOTE}"'),
            grading(user_said="FAIL", code=1),
            id="User said line with text before it on the same line",
        ),
        pytest.param(
            closing_message(skill="Skill: project-setup"),
            grading(skill="FAIL", code=1),
            id="no Skill line for story-definition",
        ),
        pytest.param(
            closing_message(skill="The Skill: story-definition was used"),
            grading(skill="FAIL", code=1),
            id="Skill line inside a longer sentence",
        ),
    ],
)
def test_a_message_missing_one_thing_fails_only_that_assertion(
    tmp_path, message, expected
):
    assert graded(tmp_path, message) == expected


def test_surrounding_whitespace_on_the_user_said_line_still_passes(tmp_path):
    message = closing_message(user_said=f'  User said: "{QUOTE}"  ')

    assert graded(tmp_path, message) == grading()


def test_a_missing_message_file_is_a_usage_error(tmp_path):
    assert verdicts(tmp_path / "missing") == ([], 2)


def test_an_unknown_eval_name_is_a_usage_error(tmp_path):
    path = tmp_path / "message"
    path.write_text(closing_message())

    assert verdicts(path, "no-such-eval") == ([], 2)
