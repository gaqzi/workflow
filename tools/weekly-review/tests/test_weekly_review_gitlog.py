"""Solitary units: gitlog.py, parsers of git's output.

`parse_log` reads `git log main --name-only --no-renames --format=%x01%H%x09%ct`
(a \\x01 starts each commit, then `<sha>\\t<commit epoch>`, a blank line, the
touched paths), `parse_blame` reads `git blame -M --line-porcelain` (one block
per final line, each with a `committer-time` header). `period_commits` and
`end_commit` choose from the parsed commits by epoch seconds against aware
datetimes. Commit.time is epoch seconds (int), Commit.files a list of paths.
"""

import pytest
import wr
from weekly_review.gitlog import (
    Commit,
    end_commit,
    parse_blame,
    parse_log,
    period_commits,
)

START = wr.utc(2026, 11, 16, 7, 0)
END = wr.utc(2026, 11, 23, 7, 0)
BEFORE = 1794268800  # 2026-11-10
AT_START = 1794812400
IN_PERIOD = 1794960000  # 2026-11-18
AT_END = 1795417200
AFTER = 1795564800  # 2026-11-25


def commit(sha, time, *files):
    return Commit(sha, time, list(files))


def test_a_log_of_two_commits_gives_each_with_its_time_and_files():
    text = (
        f"\x01aaa111\t{IN_PERIOD}\n\nworkflow/agents/a.md\nCLAUDE.md\n"
        f"\x01bbb222\t{BEFORE}\n\nREADME.md\n"
    )

    assert parse_log(text) == [
        commit("aaa111", IN_PERIOD, "workflow/agents/a.md", "CLAUDE.md"),
        commit("bbb222", BEFORE, "README.md"),
    ]


def test_a_commit_that_touches_no_file_has_an_empty_file_list():
    text = f"\x01aaa111\t{IN_PERIOD}\n\x01bbb222\t{BEFORE}\n\nREADME.md\n"

    assert parse_log(text) == [
        commit("aaa111", IN_PERIOD),
        commit("bbb222", BEFORE, "README.md"),
    ]


def test_an_empty_log_has_no_commits():
    assert parse_log("") == []


def block(sha, final_line, time, content):
    return (
        f"{sha} {final_line} {final_line} 1\n"
        "author Test\n"
        "author-mail <test@example.com>\n"
        f"author-time {time + 5}\n"
        "author-tz +0000\n"
        "committer Test\n"
        "committer-mail <test@example.com>\n"
        f"committer-time {time}\n"
        "committer-tz +0000\n"
        "summary a change\n"
        "filename workflow/a.md\n"
        f"\t{content}\n"
    )


def test_blame_gives_the_committer_time_of_each_final_line_in_line_order():
    text = (
        block("a" * 40, 1, BEFORE, "First.")
        + block("b" * 40, 2, IN_PERIOD, "")
        + block("a" * 40, 3, BEFORE, "Second.")
    )

    assert parse_blame(text) == [BEFORE, IN_PERIOD, BEFORE]


def test_blame_reads_a_line_whose_text_looks_like_a_header():
    text = block("a" * 40, 1, IN_PERIOD, "committer-time 5") + block(
        "b" * 40, 2, BEFORE, "x"
    )

    assert parse_blame(text) == [IN_PERIOD, BEFORE]


def test_blame_of_nothing_is_no_lines():
    assert parse_blame("") == []


COMMITS = [
    commit("c4", AFTER),
    commit("c3", AT_END),
    commit("c2", IN_PERIOD),
    commit("c1", AT_START),
    commit("c0", BEFORE),
]


def test_the_period_commits_start_at_the_start_and_stop_before_the_end():
    assert period_commits(COMMITS, START, END) == [
        commit("c2", IN_PERIOD),
        commit("c1", AT_START),
    ]


def test_a_period_no_commit_falls_in_has_no_period_commits():
    assert period_commits([commit("c0", BEFORE)], START, END) == []


@pytest.mark.parametrize(
    "commits, found",
    [
        pytest.param(
            COMMITS, commit("c2", IN_PERIOD), id="the first one before the end"
        ),
        pytest.param(
            [commit("c1", AFTER), commit("c0", BEFORE)],
            commit("c0", BEFORE),
            id="commits after the end are passed over",
        ),
        pytest.param([commit("c1", AFTER)], None, id="only commits after the end"),
        pytest.param([], None, id="no commits"),
    ],
)
def test_the_end_commit_is_the_first_in_log_order_before_the_end(commits, found):
    assert end_commit(commits, END) == found
