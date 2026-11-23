"""Black-box: "## Loaded texts" and the proposals, script/weekly-review run as a process.

A real git repo on main in a temp dir (Project), with commits made at chosen
dates, the claude on PATH is tests/fake_claude.py (it answers a say-back prompt
with the text the test gives it) and bd is the fake from tests/project_setup.
Three cases:

- "a losing phrase comes back": the story's scenario, line 74 of an agent holds
  the phrase; the loaded section's line and the first proposal;
- "a changed rule is said back": a commit on 2026-11-18 changes the paragraph at
  line 120 of a skill; the stub claude's sentence is on the page, with the
  text listed as changed;
- "an old release keeps a losing phrase": only the release `releases/current`
  names is read, from the working tree (the one place a real repo is needed for
  that rule).

The file is small because every rule is tested in the lowest layer that can
see it. Which paths are loaded, the cut into rules, which rules a period
changed, the hit rules (exact, case-sensitive, ordering), the 20-call cap, the
reach share and the section's layout are the solitary tests of loaded.py,
gitlog.py, phrases.py, sayback.py, reach.py and loaded_section.py; "no rules
changed and no call" and the order of the model calls are cli.py's sociable
test. What only a real process proves is here: git's log and blame parsed from
a real repo, the working tree's texts, the claude call. The real claude's side
of the say-back call is tests/test_weekly_review_claude_contract.py. All run in
the slow set so that script/test --full proves the wiring (decisions wf-38x,
wf-ml0).
"""

import pytest
from wr_resources import Project

pytestmark = pytest.mark.slow

PERIOD_ARGS = ("--from", "2026-11-16", "--to", "2026-11-22")
PAGE = "2026-11-16T0000Z_2026-11-23T0000Z.md"
IMPLEMENTER = "workflow/agents/implementer.md"
DISPATCH = "workflow/skills/dispatch/SKILL.md"
RELEASES = "workflow/skills/project-setup/releases"


def section(project, heading):
    page = project.pages()[PAGE]
    return page[page.index(f"{heading}\n") :].split("\n## ")[0].rstrip("\n").split("\n")


def subsection(project, heading):
    """The lines from a "### " heading to the next heading."""
    page = project.pages()[PAGE]
    return page[page.index(f"{heading}\n") :].split("\n#")[0].rstrip("\n").split("\n")


def paragraphs(rewritten=None):
    """A skill of 130 lines: a paragraph on every even line, so line 120 is one."""
    lines = ["" if n % 2 else f"Paragraph {n}." for n in range(1, 131)]
    if rewritten is not None:
        lines[119] = rewritten
    return "\n".join(lines) + "\n"


def test_a_losing_phrase_that_comes_back_is_a_line_and_the_first_proposal(tmp_path):
    project = Project(tmp_path)
    project.commit(
        {
            IMPLEMENTER: "\n".join(
                ["Filler."] * 73 + ["Rule: One commit per red-green pass, always."]
            )
            + "\n"
        },
        "2026-11-10",
    )

    done = project.run(*PERIOD_ARGS)

    assert (
        done.returncode,
        section(project, "## Loaded texts"),
        section(project, "## Your decisions"),
    ) == (
        0,
        [
            "## Loaded texts",
            "",
            "### Changed texts",
            "none",
            "",
            "### Changed rules",
            "no rules changed",
            "",
            "### Losing phrases",
            "C2 losing phrase back: workflow/agents/implementer.md:74",
            "",
            "### Reach",
            "changed with no workflow skill loaded: no changed answers",
        ],
        [
            "## Your decisions",
            "",
            "1 proposal",
            "",
            "1. Reword workflow/agents/implementer.md:74 to agree with commit-style (C2)",
            '   evidence: "One commit per red-green pass" at workflow/agents/implementer.md:74',
        ],
    )


def test_a_changed_rule_is_said_back_in_the_models_sentence(tmp_path):
    project = Project(tmp_path)
    project.commit({DISPATCH: paragraphs()}, "2026-11-01")
    project.commit(
        {DISPATCH: paragraphs("Dispatch merges whenever it likes.")}, "2026-11-18"
    )
    project.say_back_answers("Dispatch merges only after the user says yes.\n")

    done = project.run(*PERIOD_ARGS)

    assert (done.returncode, section(project, "## Loaded texts")) == (
        0,
        [
            "## Loaded texts",
            "",
            "### Changed texts",
            "workflow/skills/dispatch/SKILL.md",
            "",
            "### Changed rules",
            "workflow/skills/dispatch/SKILL.md:120: Dispatch merges only after the user says yes.",
            "",
            "### Losing phrases",
            "losing phrases: none back",
            "",
            "### Reach",
            "changed with no workflow skill loaded: no changed answers",
        ],
    )


def test_a_losing_phrase_in_an_older_release_is_not_back_but_the_current_ones_is(
    tmp_path,
):
    project = Project(tmp_path)
    project.commit(
        {
            f"{RELEASES}/current": "r2\n",
            f"{RELEASES}/r1/files/PRIME.md.block": "File beads for anything left\n",
            f"{RELEASES}/r2/files/PRIME.md.block": "Fine.\nAnd: unless the human asks in this session\n",
        },
        "2026-11-10",
    )

    project.run(*PERIOD_ARGS)

    lines = section(project, "## Loaded texts")
    first = lines.index("### Losing phrases") + 1
    assert lines[first : first + 2] == [
        f"C1 losing phrase back: {RELEASES}/r2/files/PRIME.md.block:2",
        "",
    ]


def test_an_older_release_alone_holding_a_losing_phrase_is_none_back(tmp_path):
    project = Project(tmp_path)
    project.commit(
        {
            f"{RELEASES}/current": "r2\n",
            f"{RELEASES}/r1/files/PRIME.md.block": "File beads for anything left\n",
            f"{RELEASES}/r2/files/PRIME.md.block": "Fine.\n",
        },
        "2026-11-10",
    )

    project.run(*PERIOD_ARGS)

    assert subsection(project, "### Losing phrases") == [
        "### Losing phrases",
        "losing phrases: none back",
    ]


def long_paragraphs(numbers):
    """Paragraphs `numbers`, a blank line after each, each long enough for git to track as moved."""
    return "".join(
        f"Paragraph {n} says something long enough to track.\n\n" for n in numbers
    )


def test_a_paragraph_moved_within_one_file_is_not_changed(tmp_path):
    project = Project(tmp_path)
    project.commit({DISPATCH: long_paragraphs(range(1, 41))}, "2026-11-01")
    project.commit(
        {DISPATCH: long_paragraphs([*range(1, 10), *range(11, 41), 10])}, "2026-11-18"
    )

    done = project.run(*PERIOD_ARGS)

    assert (done.returncode, subsection(project, "### Changed rules")) == (
        0,
        ["### Changed rules", "no rules changed"],
    )


def test_a_paragraph_moved_to_another_file_in_one_commit_is_not_changed(tmp_path):
    project = Project(tmp_path)
    other = "workflow/skills/dispatch/references/x.md"
    project.commit(
        {
            DISPATCH: long_paragraphs(range(1, 41)),
            other: long_paragraphs(range(101, 121)),
        },
        "2026-11-01",
    )
    project.commit(
        {
            DISPATCH: long_paragraphs([*range(1, 10), *range(11, 41)]),
            other: long_paragraphs([*range(101, 121), 10]),
        },
        "2026-11-18",
    )

    done = project.run(*PERIOD_ARGS)

    assert (done.returncode, subsection(project, "### Changed rules")) == (
        0,
        ["### Changed rules", "no rules changed"],
    )


def test_a_paragraph_edited_in_the_commit_that_moves_another_is_still_said_back(
    tmp_path,
):
    project = Project(tmp_path)
    other = "workflow/skills/dispatch/references/x.md"
    project.commit(
        {
            DISPATCH: long_paragraphs(range(1, 41)),
            other: long_paragraphs(range(101, 121)),
        },
        "2026-11-01",
    )
    moved_and_edited = long_paragraphs([*range(1, 5), *range(6, 41)]).replace(
        "Paragraph 20 says something long enough to track.",
        "Dispatch merges whenever it likes.",
    )
    project.commit(
        {
            DISPATCH: moved_and_edited,
            other: long_paragraphs([*range(101, 121), 5]),
        },
        "2026-11-18",
    )
    project.say_back_answers("Dispatch merges only after the user says yes.\n")

    done = project.run(*PERIOD_ARGS)

    assert (done.returncode, subsection(project, "### Changed rules")) == (
        0,
        [
            "### Changed rules",
            "workflow/skills/dispatch/SKILL.md:37: Dispatch merges only after the user says yes.",
        ],
    )


def test_changed_texts_are_listed_one_per_line_in_sorted_order(tmp_path):
    project = Project(tmp_path)
    project.commit(
        {
            "workflow/skills/zeta/SKILL.md": "Zeta rule.\n",
            "CLAUDE.md": "Claude rule.\n",
            "workflow/agents/beta.md": "Beta rule.\n",
        },
        "2026-11-18",
    )
    project.say_back_answers("A sentence.\n")

    project.run(*PERIOD_ARGS)

    assert subsection(project, "### Changed texts") == [
        "### Changed texts",
        "CLAUDE.md",
        "workflow/agents/beta.md",
        "workflow/skills/zeta/SKILL.md",
    ]


def test_the_page_reads_main_at_the_period_end_not_later_or_other_branches(tmp_path):
    project = Project(tmp_path)
    project.commit({DISPATCH: paragraphs()}, "2026-11-01")
    project.commit(
        {DISPATCH: paragraphs("Dispatch merges whenever it likes.")}, "2026-11-18"
    )
    project.commit(
        {
            DISPATCH: "Added after the period.\n\n"
            + paragraphs("Dispatch merges whenever it likes.")
        },
        "2026-11-25",
    )
    project.commit_on_branch("elsewhere", {IMPLEMENTER: "Not on main.\n"}, "2026-11-19")
    project.say_back_answers("Dispatch merges only after the user says yes.\n")

    done = project.run(*PERIOD_ARGS)

    assert (
        done.returncode,
        subsection(project, "### Changed texts"),
        subsection(project, "### Changed rules"),
    ) == (
        0,
        ["### Changed texts", "workflow/skills/dispatch/SKILL.md"],
        [
            "### Changed rules",
            "workflow/skills/dispatch/SKILL.md:120: Dispatch merges only after the user says yes.",
        ],
    )
