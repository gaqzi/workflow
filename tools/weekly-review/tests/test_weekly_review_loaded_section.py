"""Solitary units: loaded_section.render_loaded, the "## Loaded texts" section.

Pure. It takes the changed loaded paths, the said-back rules (`{"path","line",
"say"}`), the count of rules not said back, the losing-phrase hits and the
reach line, and returns the section text ending in a newline. The four
subsections, in order: "### Changed texts", "### Changed rules",
"### Losing phrases", "### Reach", one blank line between them.
"""

import pytest
from weekly_review.loaded_section import render_loaded
from weekly_review.phrases import Hit

REACH = "changed with no workflow skill loaded: skills--private 25% (1 of 4)"


def said(
    path="workflow/skills/dispatch/SKILL.md",
    line=120,
    say="Dispatch merges only after the user says yes.",
):
    return {"path": path, "line": line, "say": say}


def hit(pair="C2", path="workflow/agents/implementer.md", line=74):
    return Hit(pair, "a phrase", path, line)


def loaded(overrides=None):
    """The arguments of a period with one changed text, one said rule, one hit."""
    return {
        "touched": ["workflow/skills/dispatch/SKILL.md"],
        "said": [said()],
        "not_said": 0,
        "hits": [hit()],
        "reach": REACH,
        **(overrides or {}),
    }


def section(**overrides):
    return render_loaded(**loaded(overrides))


def test_a_period_with_a_changed_text_a_said_rule_and_a_hit_makes_the_section():
    assert section() == (
        "## Loaded texts\n"
        "\n"
        "### Changed texts\n"
        "workflow/skills/dispatch/SKILL.md\n"
        "\n"
        "### Changed rules\n"
        "workflow/skills/dispatch/SKILL.md:120: Dispatch merges only after the user says yes.\n"
        "\n"
        "### Losing phrases\n"
        "C2 losing phrase back: workflow/agents/implementer.md:74\n"
        "\n"
        "### Reach\n"
        f"{REACH}\n"
    )


def test_no_changed_text_reads_none():
    got = section(touched=[], said=[]).split("### Changed rules")[0]

    assert got == "## Loaded texts\n\n### Changed texts\nnone\n\n"


def test_changed_texts_are_listed_one_path_per_line_as_given():
    got = section(touched=["a.md", "b.md"]).splitlines()

    assert got[3:5] == ["a.md", "b.md"]


def test_no_changed_rule_reads_no_rules_changed():
    got = section(said=[], not_said=0)

    assert got.split("### Changed rules\n")[1].split("\n\n")[0] == "no rules changed"


def test_rules_are_one_line_each_in_the_order_given():
    got = section(
        said=[said(line=3, say="First."), said(path="b.md", line=9, say="Second.")]
    )

    assert got.split("### Changed rules\n")[1].split("\n\n")[0].splitlines() == [
        "workflow/skills/dispatch/SKILL.md:3: First.",
        "b.md:9: Second.",
    ]


def test_rules_not_said_back_end_the_rules_with_a_count_line():
    got = section(said=[said(line=3, say="First.")], not_said=5)

    assert got.split("### Changed rules\n")[1].split("\n\n")[0].splitlines() == [
        "workflow/skills/dispatch/SKILL.md:3: First.",
        "+5 changed rules not said back",
    ]


def test_no_hit_reads_none_back():
    got = section(hits=[])

    assert got.split("### Losing phrases\n")[1].split("\n\n")[0] == (
        "losing phrases: none back"
    )


def test_each_hit_is_a_line_in_the_order_given():
    got = section(
        hits=[hit("C2", "a.md", 4), hit("S4", "a.md", 9), hit("C1", "b.md", 1)]
    )

    assert got.split("### Losing phrases\n")[1].split("\n\n")[0].splitlines() == [
        "C2 losing phrase back: a.md:4",
        "S4 losing phrase back: a.md:9",
        "C1 losing phrase back: b.md:1",
    ]


@pytest.mark.parametrize(
    "line",
    [
        "changed with no workflow skill loaded: no changed answers",
        "changed with no workflow skill loaded: a 25% (1 of 4), b 0% (0 of 2)",
    ],
)
def test_the_reach_line_is_shown_as_given_and_ends_the_section(line):
    assert section(reach=line).endswith(f"### Reach\n{line}\n")
