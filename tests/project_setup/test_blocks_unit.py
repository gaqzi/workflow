"""Static unit tests of the two shipped convention blocks.

Static: these read PRIME.md.block and CLAUDE.md.block from the current
release and start no process. They prove the rules each convention block
must satisfy. The shipped file is the proof for each rule;
the one pure function with a branch (which lines count as the CLAUDE.md
block's lines) also has a test over an inline literal.
"""

import re
from dataclasses import dataclass

import pytest

from project_setup.scripts import release_dir


def prime_text():
    return (release_dir() / "files" / "PRIME.md.block").read_text()


def claude_text():
    return (release_dir() / "files" / "CLAUDE.md.block").read_text()


def claude_lines(text):
    """The non-empty lines after the heading line."""
    return [line for line in text.split("\n")[1:] if line]


@dataclass(frozen=True)
class PrimeBlock:
    headings: list
    fewer_than_80_lines: bool
    area_lines_marked_read_only: int
    commit_decisions_mentions: int


def prime_block(text):
    lines = text.split("\n")
    area_lines = [line for line in lines if "script/context --area <area>" in line]
    return PrimeBlock(
        headings=[line for line in lines if line.startswith("## ")],
        fewer_than_80_lines=text.count("\n") < 80,
        area_lines_marked_read_only=len(
            [line for line in area_lines if "read-only" in line]
        ),
        commit_decisions_mentions=" ".join(text.split()).count(
            "commit `docs/decisions.md`"
        ),
    )


@dataclass(frozen=True)
class ClaudeBlock:
    first_line: str
    headings: int
    lines_after_heading: int


def claude_block(text):
    return ClaudeBlock(
        first_line=text.split("\n")[0],
        headings=len([line for line in text.split("\n") if line.startswith("## ")]),
        lines_after_heading=len(claude_lines(text)),
    )


@dataclass(frozen=True)
class ClaudeWords:
    at_least_one: int
    lines_with_the_word_commit: int
    lines_naming_release_stamp_or_sha: int


def claude_words(text):
    lines = text.split("\n")
    return ClaudeWords(
        at_least_one=len([line for line in lines if "at least one" in line]),
        lines_with_the_word_commit=len(
            [line for line in lines if re.search(r"\bcommit\b", line, re.IGNORECASE)]
        ),
        lines_naming_release_stamp_or_sha=len(
            [
                line
                for line in lines
                if re.search("release|stamp|sha", line, re.IGNORECASE)
            ]
        ),
    )


def test_claude_lines_skip_blank_lines_after_the_heading():
    got = claude_lines("## H\n\nfirst\n\nsecond\n")

    assert got == ["first", "second"]


def test_the_prime_block_has_its_sections_size_and_read_only_area_line():
    got = prime_block(prime_text())

    assert got == PrimeBlock(
        headings=[
            "## Starting work",
            "## Recording work",
            "## Decisions",
            "## Memories",
            "## Ending a session",
        ],
        fewer_than_80_lines=True,
        area_lines_marked_read_only=1,
        commit_decisions_mentions=0,
    )


def prime_section(text, heading):
    """The whitespace-normalised text between heading and the next "## "."""
    after = text.split(heading + "\n", 1)[1]
    return " ".join(re.split(r"^## ", after, maxsplit=1, flags=re.MULTILINE)[0].split())


@pytest.mark.parametrize(
    "heading, needle",
    [
        pytest.param(
            "## Recording work",
            ".beads/workflow-project-areas.json",
            id="recording work names the areas file",
        ),
        pytest.param(
            "## Recording work", "story or not", id="recording work covers every bead"
        ),
        pytest.param(
            "## Recording work",
            "no file, no check",
            id="recording work says no file, no check",
        ),
        pytest.param(
            "## Recording work",
            "key, loads, rules, dirs",
            id="recording work lists the area entry fields",
        ),
        pytest.param(
            "## Recording work",
            "add it to the file yourself",
            id="recording work adds an unknown area to the file",
        ),
        pytest.param(
            "## Recording work",
            "file the bead only then",
            id="recording work files the bead after the area exists",
        ),
        pytest.param(
            "## Recording work",
            "ask which existing area fits and file under that",
            id="recording work files a refused area's bead under an existing area",
        ),
        pytest.param(
            "## Recording work",
            "show the maintainer a proposed entry",
            id="recording work shows the maintainer a proposed entry",
        ),
        pytest.param(
            "## Recording work",
            "after a yes",
            id="recording work adds the entry after a yes",
        ),
        pytest.param(
            "## Recording work",
            "gets the label `triage`",
            id="recording work labels an unsettled idea triage",
        ),
        pytest.param(
            "## Recording work",
            "bd list --label triage",
            id="recording work names the triage listing",
        ),
        pytest.param(
            "## Recording work",
            "Landed work that no run showed working, so only the human's use can confirm it, gets the label `awaiting-use` and a note line `To try: <what to do and see>`.",
            id="recording work labels landed work only the human can confirm awaiting-use",
        ),
        pytest.param(
            "## Recording work",
            "Do not close it. When the human says it works, take the label off and close it.",
            id="recording work closes awaiting-use work once the human says it works",
        ),
        pytest.param(
            "## Recording work",
            "`bd list --label awaiting-use` lists what waits.",
            id="recording work names the awaiting-use listing",
        ),
        pytest.param(
            "## Ending a session",
            "Land a branch on the project's main branch, commit on it, push, and run `bd dolt push` only when the human asks",
            id="ending a session asks for landing on the main branch, commits on it, push and bd dolt push",
        ),
        pytest.param(
            "## Ending a session",
            "A commit on a branch made for the work needs no ask",
            id="ending a session lets a work branch commit without asking",
        ),
        pytest.param(
            "## Ending a session",
            "(its CLAUDE.md files and the user's own words)",
            id="ending a session defers to the project's instructions",
        ),
        pytest.param(
            "## Ending a session",
            "File beads for what the bead you worked on left unfinished and for a cost that will come back (a flaky test, a rule that misled you); fix a quick in-scope one-off now or name it in the handoff.",
            id="ending a session files the bead's unfinished work and a cost that will come back, fixes or hands off a one-off",
        ),
        pytest.param(
            "## Memories",
            "What someone chose is never a memory. Neither is a correction of how you worked or a one-off.",
            id="memories rules out what someone chose, a correction and a one-off",
        ),
        pytest.param(
            "## Memories",
            "ending with `Delete when: <condition>` when it has one",
            id="memories asks for the condition that ends one",
        ),
        pytest.param(
            "## Memories",
            "Use `bd remember`, never the harness's auto-memory.",
            id="memories sends a memory to bd remember, not the auto-memory",
        ),
        pytest.param(
            "## Decisions",
            "a decision bead, or a rule > in CLAUDE.md or `.claude/rules/` when every session needs it",
            id="decisions sends a chosen rule every session needs to the rules",
        ),
        pytest.param(
            "## Decisions",
            "Only the human makes decisions and rules. Propose one; never record it unasked, as a bead or in CLAUDE.md or `.claude/rules/`.",
            id="decisions has a decision and a rule proposed, never recorded unasked",
        ),
        pytest.param(
            "## Decisions",
            "include `docs/decisions.md` in that change",
            id="decisions includes the decisions file in the change",
        ),
    ],
)
def test_the_prime_block_section_holds_what_it_is_for(heading, needle):
    got = prime_section(prime_text(), heading)

    assert needle in got


def test_the_claude_block_is_its_heading_and_three_lines():
    got = claude_block(claude_text())

    assert got == ClaudeBlock("## BEADS WITH DECISIONS", 1, 3)


@pytest.mark.parametrize(
    "line, needle",
    [
        pytest.param(
            1, "script/context <id> --claim", id="line 1 names the claim form"
        ),
        pytest.param(
            1, "script/context --area <area>", id="line 1 names the area form"
        ),
        pytest.param(1, "decisions", id="line 1 says decisions for the area form"),
        pytest.param(
            2, ".beads/workflow-project-areas.json", id="line 2 names the areas file"
        ),
        pytest.param(3, "script/decisions", id="line 3 names the decisions script"),
        pytest.param(3, "docs/decisions.md", id="line 3 names the decisions file"),
    ],
)
def test_the_claude_block_line_holds_what_it_is_for(line, needle):
    got = needle in claude_lines(claude_text())[line - 1]

    assert got is True


def test_the_claude_block_says_at_least_one_and_never_commit_release_stamp_or_sha():
    got = claude_words(claude_text())

    assert got == ClaudeWords(1, 0, 0)
