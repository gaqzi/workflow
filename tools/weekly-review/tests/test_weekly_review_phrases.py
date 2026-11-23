"""Solitary units: phrases.py, the losing phrases and where they come back.

`parse_phrases` reads `<pair id>\\t<phrase>` lines, `phrase_hits` finds exact,
case-sensitive occurrences in texts, `winner` names the text a pair's winner
lives in. tools/weekly-review/losing-phrases.txt is production data and its
contents are pinned here: the four phrases of the story, verbatim.
"""

from pathlib import Path

import pytest
from weekly_review.phrases import (
    WINNERS,
    Hit,
    load_phrases,
    parse_phrases,
    phrase_hits,
    winner,
)
from weekly_review.shape import Refusal

PHRASES_FILE = Path(__file__).resolve().parents[1] / "losing-phrases.txt"
STORY_PHRASES = [
    ("C1", "unless the human asks in this session"),
    ("C2", "One commit per red-green pass"),
    ("S4", "File beads for anything left"),
    (
        "F2",
        "when the pros and cons already run one concrete case through each option",
    ),
]
C2 = ("C2", "One commit per red-green pass")


def test_a_text_holding_a_phrase_has_one_hit_at_its_line():
    texts = {"a.md": "one\ntwo\nDo One commit per red-green pass.\n"}

    assert phrase_hits(texts, [C2]) == [
        Hit("C2", "One commit per red-green pass", "a.md", 3)
    ]


def test_lines_of_pairs_and_phrases_are_split_at_the_first_tab_and_blank_lines_skipped():
    text = "C1\tunless the human asks\n\nC2\tOne commit\twith a tab\n"

    assert parse_phrases(text) == [
        ("C1", "unless the human asks"),
        ("C2", "One commit\twith a tab"),
    ]


def test_no_text_has_no_phrase():
    assert parse_phrases("") == []


@pytest.mark.parametrize(
    "text, lines",
    [
        pytest.param(
            "one commit per red-green pass\n", [], id="a different case is no hit"
        ),
        pytest.param("ONE COMMIT PER RED-GREEN PASS\n", [], id="upper case is no hit"),
        pytest.param(
            "One commit per red-green  pass\n", [], id="a different space is no hit"
        ),
        pytest.param(
            "One commit per\nred-green pass\n",
            [],
            id="a phrase split over lines is no hit",
        ),
        pytest.param(
            "One commit per red-green pass, and One commit per red-green pass\n",
            [1, 1],
            id="every occurrence is a hit",
        ),
        pytest.param(
            "x\nOne commit per red-green pass\n\nOne commit per red-green pass\n",
            [2, 4],
            id="occurrences on two lines",
        ),
    ],
)
def test_a_hit_is_an_exact_case_sensitive_substring(text, lines):
    got = phrase_hits({"a.md": text}, [C2])

    assert [hit.line for hit in got] == lines


def test_hits_are_ordered_by_path_then_line_then_phrase_order():
    texts = {
        "z.md": "A and B\n",
        "a.md": "x\nA\nA and B\n",
    }

    got = phrase_hits(texts, [("P2", "B"), ("P1", "A")])

    assert [(hit.path, hit.line, hit.pair) for hit in got] == [
        ("a.md", 2, "P1"),
        ("a.md", 3, "P2"),
        ("a.md", 3, "P1"),
        ("z.md", 1, "P2"),
        ("z.md", 1, "P1"),
    ]


def test_no_hits_when_no_text_holds_a_phrase():
    assert phrase_hits({"a.md": "nothing here\n"}, [C2]) == []


@pytest.mark.parametrize(
    "pair, text",
    [
        pytest.param("C1", "majordomo", id="C1"),
        pytest.param("C2", "commit-style", id="C2"),
        pytest.param("S4", "decision wf-f8qc", id="S4"),
        pytest.param("F2", "majordomo", id="F2"),
    ],
)
def test_a_pair_names_the_text_its_winner_lives_in(pair, text):
    assert winner(pair) == text


def test_the_winners_are_the_four_stories_pairs():
    assert WINNERS == {
        "C1": "majordomo",
        "C2": "commit-style",
        "S4": "decision wf-f8qc",
        "F2": "majordomo",
    }


def test_the_phrases_file_holds_the_four_story_phrases_verbatim():
    assert parse_phrases(PHRASES_FILE.read_text(encoding="utf-8")) == STORY_PHRASES


def test_the_phrases_the_tool_loads_are_the_files():
    assert load_phrases() == STORY_PHRASES


def refused(text):
    with pytest.raises(Refusal) as caught:
        parse_phrases(text)
    return caught.value.code, caught.value.message


@pytest.mark.parametrize(
    "text, message",
    [
        pytest.param(
            "C1\tunless the human asks\nC2 One commit\n",
            "losing-phrases.txt line 2: no tab between the pair and the phrase",
            id="a line with no tab",
        ),
        pytest.param(
            "C1\tunless the human asks\nZ9\tsome phrase\n",
            "losing-phrases.txt line 2: pair Z9 has no winner",
            id="a pair with no winner",
        ),
        pytest.param(
            "C1\tunless the human asks\n\nno tab here\n",
            "losing-phrases.txt line 3: no tab between the pair and the phrase",
            id="the line number counts blank lines",
        ),
    ],
)
def test_a_bad_phrases_line_is_refused_naming_the_file_and_line(text, message):
    assert refused(text) == (1, message)
