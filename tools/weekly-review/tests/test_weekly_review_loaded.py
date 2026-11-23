"""Solitary units: loaded.py, which texts agents load and the rules inside them.

All four functions are pure. `is_loaded` and `release_id` decide which files
count; `rules_of` cuts a text into paragraphs, list items and fenced blocks
with their 1-based inclusive lines; `changed_rules` picks the rules with a line
committed in the period from the per-line commit times (blame at the period's
end), so a paragraph that only moved keeps its old times and is not changed.
Times are commit epoch seconds; the period is two aware datetimes.
"""

import pytest
import wr
from weekly_review.loaded import Rule, changed_rules, is_loaded, release_id, rules_of

START = wr.utc(2026, 11, 16, 7, 0)
END = wr.utc(2026, 11, 23, 7, 0)
BEFORE = 1794268800  # 2026-11-10
AT_START = 1794812400  # 2026-11-16T07:00Z
IN_PERIOD = 1794960000  # 2026-11-18
JUST_BEFORE_END = 1795417140  # 2026-11-23T06:59Z
AT_END = 1795417200  # 2026-11-23T07:00Z
AFTER = 1795564800  # 2026-11-25
RELEASE = "2026.3"
RELEASES = "workflow/skills/project-setup/releases"


def test_a_skill_file_is_loaded():
    assert is_loaded("workflow/skills/dispatch/SKILL.md", None) is True


@pytest.mark.parametrize(
    "path, release, loaded",
    [
        pytest.param("workflow/skills/dispatch/SKILL.md", None, True, id="a skill"),
        pytest.param(
            "workflow/skills/dispatch/references/code-profile.md",
            None,
            True,
            id="a reference",
        ),
        pytest.param(
            "workflow/skills/dispatch/references/deep/er/note.md",
            None,
            True,
            id="a reference at any depth",
        ),
        pytest.param("workflow/agents/implementer.md", None, True, id="an agent"),
        pytest.param("CLAUDE.md", None, True, id="the root CLAUDE.md"),
        pytest.param(".beads/PRIME.md", None, True, id="the beads PRIME.md"),
        pytest.param(
            f"{RELEASES}/{RELEASE}/files/PRIME.md.block",
            RELEASE,
            True,
            id="a file of the current release",
        ),
        pytest.param(
            f"{RELEASES}/{RELEASE}/files/deep/er/x.md",
            RELEASE,
            True,
            id="a file of the current release at any depth",
        ),
        pytest.param(
            f"{RELEASES}/2026.2/files/PRIME.md.block",
            RELEASE,
            False,
            id="a file of an older release",
        ),
        pytest.param(
            f"{RELEASES}/{RELEASE}/files/PRIME.md.block",
            None,
            False,
            id="a release file when no release is current",
        ),
        pytest.param(
            f"{RELEASES}/{RELEASE}/release.json",
            RELEASE,
            False,
            id="the release's release.json",
        ),
        pytest.param(
            "workflow/skills/dispatch/DESIGN.md", None, False, id="a skill's DESIGN.md"
        ),
        pytest.param(
            "workflow/skills/dispatch/evals/evals.json", None, False, id="an eval file"
        ),
        pytest.param(
            "workflow/skills/dispatch/evals/files/SKILL.md",
            None,
            False,
            id="a SKILL.md below evals",
        ),
        pytest.param("README.md", None, False, id="a README"),
        pytest.param("docs/CLAUDE.md", None, False, id="a CLAUDE.md below the root"),
    ],
)
def test_a_path_is_loaded_by_the_release_that_is_current(path, release, loaded):
    assert is_loaded(path, release) is loaded


@pytest.mark.parametrize(
    "text, release",
    [
        pytest.param("2026.3\n", "2026.3", id="a release id and its newline"),
        pytest.param("  2026.3  \n\n", "2026.3", id="padding is stripped"),
        pytest.param("\n", None, id="a blank line names no release"),
        pytest.param("", None, id="an empty file names no release"),
    ],
)
def test_the_current_release_is_the_stripped_text_or_none(text, release):
    assert release_id(text) == release


@pytest.mark.parametrize(
    "text, rules",
    [
        pytest.param("One.\n", [Rule(1, 1, "One.")], id="a paragraph"),
        pytest.param(
            "One\nstill one.\n\nTwo.\n",
            [Rule(1, 2, "One\nstill one."), Rule(4, 4, "Two.")],
            id="paragraphs end at a blank line",
        ),
        pytest.param(
            "\n\nOne.\n\n\n\nTwo.\n\n",
            [Rule(3, 3, "One."), Rule(7, 7, "Two.")],
            id="blank lines before, between and after",
        ),
        pytest.param(
            "# Title\n\nOne.\n\n## Next\n\nTwo.\n",
            [Rule(3, 3, "One."), Rule(7, 7, "Two.")],
            id="heading lines are not rules",
        ),
        pytest.param(
            "- a\n- b\n",
            [Rule(1, 1, "- a"), Rule(2, 2, "- b")],
            id="each dash item is a rule",
        ),
        pytest.param(
            "* a\n+ b\n",
            [Rule(1, 1, "* a"), Rule(2, 2, "+ b")],
            id="star and plus items",
        ),
        pytest.param(
            "1. a\n2) b\n",
            [Rule(1, 1, "1. a"), Rule(2, 2, "2) b")],
            id="numbered items",
        ),
        pytest.param(
            "- a\n  more of a\n- b\n",
            [Rule(1, 2, "- a\n  more of a"), Rule(3, 3, "- b")],
            id="lines after an item belong to it",
        ),
        pytest.param(
            "- a\n  - nested\n",
            [Rule(1, 1, "- a"), Rule(2, 2, "  - nested")],
            id="an indented item starts a rule",
        ),
        pytest.param(
            "Intro:\n- a\n",
            [Rule(1, 1, "Intro:"), Rule(2, 2, "- a")],
            id="an item ends the paragraph before it",
        ),
        pytest.param(
            "```\nx\n\ny\n```\nAfter.\n",
            [Rule(1, 5, "```\nx\n\ny\n```"), Rule(6, 6, "After.")],
            id="a fenced block is one rule, blank lines inside it included",
        ),
    ],
)
def test_a_text_is_cut_into_rules_with_their_lines(text, rules):
    assert rules_of(text) == rules


def lines_text(*lines):
    return "\n".join(lines) + "\n"


def committed(*times, text=None):
    """One file at the period's end: two paragraphs, the commit time of each line."""
    return {
        "text": text or lines_text("First.", "", "Second."),
        "times": list(times),
    }


def changed(path, line, text):
    return {"path": path, "line": line, "text": text}


def test_a_file_committed_wholly_before_the_period_has_no_changed_rule():
    assert changed_rules({"a.md": committed(BEFORE, BEFORE, BEFORE)}, START, END) == []


@pytest.mark.parametrize(
    "times, rules",
    [
        pytest.param(
            (IN_PERIOD, BEFORE, BEFORE),
            [changed("a.md", 1, "First.")],
            id="a commit in the period",
        ),
        pytest.param(
            (BEFORE, BEFORE, AT_START),
            [changed("a.md", 3, "Second.")],
            id="a commit at the start is in",
        ),
        pytest.param(
            (BEFORE, BEFORE, JUST_BEFORE_END),
            [changed("a.md", 3, "Second.")],
            id="a commit just before the end is in",
        ),
        pytest.param((BEFORE, BEFORE, AT_END), [], id="a commit at the end is out"),
        pytest.param((AFTER, BEFORE, BEFORE), [], id="a commit after the end is out"),
        pytest.param(
            (BEFORE, BEFORE, BEFORE),
            [],
            id="a paragraph that only moved keeps its old commit times",
        ),
    ],
)
def test_a_rule_is_changed_when_one_of_its_lines_was_committed_in_the_period(
    times, rules
):
    assert changed_rules({"a.md": committed(*times)}, START, END) == rules


def test_one_changed_line_makes_the_whole_rule_changed_at_its_first_line():
    paragraph = committed(
        BEFORE,
        BEFORE,
        BEFORE,
        IN_PERIOD,
        BEFORE,
        text=lines_text("Top.", "", "A", "B", "C"),
    )

    assert changed_rules({"a.md": paragraph}, START, END) == [
        changed("a.md", 3, "A\nB\nC")
    ]


def test_only_the_changed_item_of_a_list_is_changed():
    items = committed(BEFORE, IN_PERIOD, BEFORE, text=lines_text("- a", "- b", "- c"))

    assert changed_rules({"a.md": items}, START, END) == [changed("a.md", 2, "- b")]


def test_a_rule_deleted_in_the_period_leaves_no_line_and_its_neighbours_stay_unchanged():
    after_delete = committed(
        BEFORE, BEFORE, BEFORE, text=lines_text("First.", "", "Third.")
    )

    assert changed_rules({"a.md": after_delete}, START, END) == []


def test_changed_rules_are_ordered_by_path_then_line():
    both = committed(IN_PERIOD, IN_PERIOD, IN_PERIOD)

    got = changed_rules({"z.md": both, "a.md": both}, START, END)

    assert got == [
        changed("a.md", 1, "First."),
        changed("a.md", 3, "Second."),
        changed("z.md", 1, "First."),
        changed("z.md", 3, "Second."),
    ]


def test_no_files_have_no_changed_rule():
    assert changed_rules({}, START, END) == []
