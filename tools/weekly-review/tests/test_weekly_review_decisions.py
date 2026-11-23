"""Solitary units: decisions.py, the "## Your decisions" section.

Pure. `reword_proposal(hit)` turns a losing-phrase hit into a proposal (its
line and the evidence for it); `render_decisions(proposals)` takes the ordered
list of proposals, so the groups of a later story can be appended, and returns
the section with its heading: a count line, then each proposal numbered from 1
with no cap and its evidence on the line under it, indented three spaces.
"""

from weekly_review.decisions import render_decisions, reword_proposal
from weekly_review.phrases import Hit


def hit():
    return Hit(
        pair="C2",
        phrase="One commit per red-green pass",
        path="workflow/agents/implementer.md",
        line=74,
    )


def proposal(n):
    return {"line": f"Do thing {n}", "evidence": f'"phrase {n}" at a.md:{n}'}


def test_a_hit_is_a_proposal_to_reword_that_line_to_agree_with_the_winner():
    assert reword_proposal(hit()) == {
        "line": "Reword workflow/agents/implementer.md:74 to agree with commit-style (C2)",
        "evidence": '"One commit per red-green pass" at workflow/agents/implementer.md:74',
    }


def test_no_proposals_leave_nothing_to_decide():
    assert render_decisions([]) == "## Your decisions\n\nNothing to decide.\n"


def test_one_proposal_is_counted_in_the_singular_and_numbered_from_one():
    assert render_decisions([reword_proposal(hit())]) == (
        "## Your decisions\n"
        "\n"
        "1 proposal\n"
        "\n"
        "1. Reword workflow/agents/implementer.md:74 to agree with commit-style (C2)\n"
        '   evidence: "One commit per red-green pass" at workflow/agents/implementer.md:74\n'
    )


def test_proposals_keep_their_order_and_are_counted():
    assert render_decisions([proposal(1), proposal(2)]) == (
        "## Your decisions\n"
        "\n"
        "2 proposals\n"
        "\n"
        "1. Do thing 1\n"
        '   evidence: "phrase 1" at a.md:1\n'
        "2. Do thing 2\n"
        '   evidence: "phrase 2" at a.md:2\n'
    )


def test_proposals_are_not_capped():
    got = render_decisions([proposal(n) for n in range(1, 31)])

    assert (got.splitlines()[2], got.splitlines()[-2:]) == (
        "30 proposals",
        ["30. Do thing 30", '   evidence: "phrase 30" at a.md:30'],
    )
