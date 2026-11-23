"""Contract: the real `claude` call of weekly_review.model.COMMAND answers a batch in a form labels.parse_answer reads.

Needs the real `claude` on PATH and makes a real model call, so it is marked
`real_claude` and `slow`; the human or the coordinator runs it once per feature
(decision wf-hvf):

    uv run --frozen pytest tools/weekly-review/tests/test_weekly_review_claude_contract.py -m real_claude

It skips, and never fails, when `claude` is not on PATH, when the run did not
select `real_claude` explicitly (`script/test --full` runs `-m slow`, so it makes
no model call there), and when the call takes over 90 s (in the sandbox the
network retries for minutes). A non-zero exit of an explicit run is a failure.

It is what the stub claude of the black-box suite (tests/fake_claude.py) models:
a call with exactly the argv of weekly_review.model.COMMAND (`-p --model sonnet
--tools "" --strict-mcp-config --setting-sources "" --no-session-persistence`), the prompt on stdin, and
labels as JSONL on stdout that the parser reads to a label for each id. The
say-back call (sayback.say_prompt, one rule's paragraph) is the same call and
answers with plain text: exit 0 and a non-blank stdout.
"""

import shutil
import subprocess

import pytest

pytestmark = [pytest.mark.slow, pytest.mark.real_claude]

ROW = {
    "id": "H0001",
    "project": "skills--private",
    "ts": "2026-11-10T09:00",
    "cand": True,
    "agent_before": "Two ways to go: (a) one page per week, my recommendation, or (b) one per day. Which do you want?",
    "user": "b, one per day",
}


@pytest.fixture(scope="module")
def real_answer(request):
    from weekly_review.batches import prompt
    from weekly_review.labels import RUBRIC
    from weekly_review.model import COMMAND

    if "real_claude" not in request.config.getoption("-m"):
        pytest.skip("makes a real model call; run with -m real_claude")
    if shutil.which("claude") is None:
        pytest.skip("no claude on PATH")
    try:
        result = subprocess.run(
            COMMAND,
            input=prompt(RUBRIC, [ROW]),
            capture_output=True,
            text=True,
            check=False,
            timeout=90,
        )
    except subprocess.TimeoutExpired:
        pytest.skip("claude did not answer within 90 s (sandbox network retries)")
    assert result.returncode == 0, result.stderr
    return result.stdout


@pytest.fixture(scope="module")
def real_say_back(request):
    if "real_claude" not in request.config.getoption("-m"):
        pytest.skip("makes a real model call; run with -m real_claude")
    if shutil.which("claude") is None:
        pytest.skip("no claude on PATH")
    from weekly_review.model import COMMAND
    from weekly_review.sayback import say_prompt

    try:
        result = subprocess.run(
            COMMAND,
            input=say_prompt("Dispatch merges only after the user says yes."),
            capture_output=True,
            text=True,
            check=False,
            timeout=90,
        )
    except subprocess.TimeoutExpired:
        pytest.skip("claude did not answer within 90 s (sandbox network retries)")
    return result


def test_a_say_back_prompt_exits_zero_and_answers_with_text(real_say_back):
    assert (real_say_back.returncode, real_say_back.stdout.strip() != "") == (0, True)


def test_a_batch_of_one_row_is_answered_with_a_label_for_its_id(real_answer):
    from weekly_review.labels import parse_answer

    assert [label["id"] for label in parse_answer(real_answer, ["H0001"])] == ["H0001"]
