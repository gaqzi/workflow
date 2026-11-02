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
    fewer_than_60_lines: bool
    area_lines_marked_read_only: int
    commit_decisions_mentions: int


def prime_block(text):
    lines = text.split("\n")
    area_lines = [line for line in lines if "script/context --area <area>" in line]
    return PrimeBlock(
        headings=[line for line in lines if line.startswith("## ")],
        fewer_than_60_lines=text.count("\n") < 60,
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
        fewer_than_60_lines=True,
        area_lines_marked_read_only=1,
        commit_decisions_mentions=0,
    )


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
