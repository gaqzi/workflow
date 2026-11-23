"""accepted.py: the asks whose recommendation was accepted every time.

All solitary and pure: sidecar rows (dicts) and an end time come in, rows,
groups and text go out. The default is three accepted commit_land asks by
skill_message inside the 28 days before END; wr.accepted_asks() inside that
window is wr.group().
"""

import pytest
import wr
from weekly_review.accepted import (
    MIN_ASKS,
    WINDOW_DAYS,
    accepted_groups,
    accepted_proposals,
    group_line,
    lead_line,
    render_accepted,
    window_rows,
)

END = wr.utc(2026, 11, 16)
PATH = "/home/u/.claude/projects/p/s.jsonl"
LINE = 'commit_land via skill_message: 3 asks, all accepted, e.g. "Shall I merge wf-x1 to main?"'


def test_the_window_is_28_days_and_a_group_needs_three_asks():
    assert (WINDOW_DAYS, MIN_ASKS) == (28, 3)


def test_three_accepted_asks_of_one_category_and_mechanism_make_the_default_group():
    assert accepted_groups(wr.accepted_asks(), END) == [wr.group()]


@pytest.mark.parametrize(
    "ts, kept",
    [
        pytest.param("2026-10-18T23:59Z", False, id="a minute before the window"),
        pytest.param("2026-10-19T00:00Z", True, id="the window's first instant"),
        pytest.param("2026-10-19T00:00:00.000Z", True, id="milliseconds and Z"),
        pytest.param(
            "2026-11-15T23:59:59.999Z", True, id="the last instant before end"
        ),
        pytest.param("2026-11-16T00:00Z", False, id="the end itself"),
        pytest.param("2026-11-16T00:00:00+00:00", False, id="an offset after end"),
        pytest.param("2026-11-10T09:00:00+00:00", True, id="an explicit offset"),
        pytest.param("yesterday", False, id="an unparseable ts"),
        pytest.param("", False, id="an empty ts"),
        pytest.param(None, False, id="a null ts"),
    ],
)
def test_a_row_is_in_the_window_when_its_ts_is_from_28_days_before_end_up_to_end(
    ts, kept
):
    row = wr.accepted_row(ts=ts)

    got = window_rows([row], END)

    assert got == ([row] if kept else [])


def test_a_row_with_no_ts_key_is_dropped():
    row = {k: v for k, v in wr.accepted_row().items() if k != "ts"}

    assert window_rows([row], END) == []


def test_window_rows_keep_the_order_of_the_input():
    rows = [wr.accepted_row(line=9), wr.accepted_row(line=2), wr.accepted_row(line=5)]

    assert window_rows(rows, END) == rows


def test_the_same_path_line_and_sub_are_counted_once_and_the_first_is_kept():
    first = wr.accepted_row(id="H0001", outcome="accepted")
    again = wr.accepted_row(id="H0007", outcome="other_option")

    assert window_rows([first, again], END) == [first]


def test_a_row_with_no_sub_is_sub_1_for_the_duplicate_check():
    first = wr.accepted_row(sub=1)
    again = {k: v for k, v in wr.accepted_row(id="H0009").items() if k != "sub"}

    assert window_rows([first, again], END) == [first]


def test_rows_of_the_same_line_with_another_sub_are_two_asks():
    rows = [wr.accepted_row(sub=1), wr.accepted_row(sub=2)]

    assert window_rows(rows, END) == rows


def test_an_ask_that_two_overlapping_sidecars_both_hold_counts_once():
    rows = [*wr.accepted_asks(2), *wr.accepted_asks(2)]

    assert accepted_groups(rows, END) == []


def test_an_ask_of_the_overlap_beside_three_others_still_counts_once():
    rows = [*wr.accepted_asks(3), wr.accepted_row(id="H0002", line=2)]

    assert accepted_groups(rows, END) == [wr.group(count=3)]


def test_two_accepted_asks_are_too_few_to_list():
    assert accepted_groups(wr.accepted_asks(2), END) == []


def test_asks_older_than_the_window_do_not_count_toward_the_three():
    rows = [*wr.accepted_asks(2), wr.accepted_row(line=9, ts="2026-10-18T23:59Z")]

    assert accepted_groups(rows, END) == []


@pytest.mark.parametrize(
    "outcome",
    [
        pytest.param("accepted_amended", id="accepted with a change"),
        pytest.param("other_option", id="the other option taken"),
        pytest.param("rejected_redirected", id="rejected"),
        pytest.param("open_answered", id="answered in the user's words"),
        pytest.param("unclear", id="unclear"),
    ],
)
def test_one_ask_not_accepted_keeps_the_whole_group_off(outcome):
    rows = [*wr.accepted_asks(3), wr.accepted_row(line=9, outcome=outcome)]

    assert accepted_groups(rows, END) == []


def test_unlabelled_rows_count_as_neither_asks_nor_changes():
    rows = [*wr.accepted_asks(3), wr.unlabelled_row(line=9, ts=wr.accepted_row()["ts"])]

    assert accepted_groups(rows, END) == [wr.group()]


def test_a_row_with_no_recommendation_is_not_an_ask_and_does_not_keep_the_group_off():
    rows = [*wr.accepted_asks(3), wr.accepted_row(line=9, rec="no", outcome="unclear")]

    assert accepted_groups(rows, END) == [wr.group()]


def test_a_change_outside_the_window_does_not_keep_the_group_off():
    old = wr.accepted_row(line=9, outcome="rejected_redirected", ts="2026-10-18T23:59Z")

    assert accepted_groups([*wr.accepted_asks(3), old], END) == [wr.group()]


def test_a_change_under_another_mechanism_does_not_keep_the_group_off():
    other = wr.accepted_row(line=9, mechanism="ask_tool", outcome="other_option")

    assert accepted_groups([*wr.accepted_asks(3), other], END) == [wr.group()]


def test_a_change_under_another_category_does_not_keep_the_group_off():
    other = wr.accepted_row(line=9, asked="scope", outcome="other_option")

    assert accepted_groups([*wr.accepted_asks(3), other], END) == [wr.group()]


def test_a_null_mechanism_is_the_group_named_unknown():
    rows = wr.accepted_asks(3, mechanism=None)

    assert accepted_groups(rows, END) == [wr.group(mechanism="unknown")]


def test_the_group_takes_its_question_section_and_place_from_the_latest_ask():
    rows = [
        wr.accepted_row(line=1, ts="2026-11-01T09:00Z", question="old"),
        wr.accepted_row(
            line=2, ts="2026-11-12T09:00Z", question="newest", section="reply go"
        ),
        wr.accepted_row(line=3, ts="2026-11-05T09:00Z", question="middle"),
    ]

    assert accepted_groups(rows, END) == [
        wr.group(question="newest", section="reply go", line=2)
    ]


def test_asks_of_the_same_instant_give_the_highest_path_then_line():
    rows = [
        wr.accepted_row(path="/a.jsonl", line=9),
        wr.accepted_row(path="/b.jsonl", line=1),
        wr.accepted_row(path="/b.jsonl", line=4),
    ]

    assert accepted_groups(rows, END) == [wr.group(path="/b.jsonl", line=4)]


def test_a_row_of_an_older_sidecar_with_no_section_key_has_no_section():
    rows = [
        {k: v for k, v in row.items() if k != "section"} for row in wr.accepted_asks(3)
    ]

    assert accepted_groups(rows, END) == [wr.group(section=None)]


def test_groups_are_ordered_by_count_then_category_then_mechanism():
    rows = [
        *wr.accepted_asks(3, asked="scope", mechanism="b"),
        *[wr.accepted_row(line=n, asked="scope", mechanism="a") for n in (11, 12, 13)],
        *[wr.accepted_row(line=n, asked="process") for n in (21, 22, 23, 24)],
        *[wr.accepted_row(line=n, asked="commit_land") for n in (31, 32, 33)],
    ]

    got = accepted_groups(rows, END)

    assert [(g.category, g.mechanism, g.count) for g in got] == [
        ("process", "skill_message", 4),
        ("commit_land", "skill_message", 3),
        ("scope", "a", 3),
        ("scope", "b", 3),
    ]


def test_no_rows_make_no_groups():
    assert accepted_groups([], END) == []


@pytest.mark.parametrize(
    "earliest, want",
    [
        pytest.param(wr.utc(2026, 11, 9), "over 7 days of labels", id="a week"),
        pytest.param(wr.utc(2026, 11, 9, 12), "over 6 days of labels", id="whole days"),
        pytest.param(
            wr.utc(2026, 10, 19, 0, 1), "over 27 days of labels", id="27 days"
        ),
        pytest.param(wr.utc(2026, 10, 19), None, id="exactly 28 days"),
        pytest.param(wr.utc(2026, 10, 1), None, id="more than 28 days"),
    ],
)
def test_the_lead_line_says_how_many_days_of_labels_there_are_only_under_28(
    earliest, want
):
    assert lead_line(earliest, END) == want


def test_a_group_is_one_line_with_its_counts_and_latest_question():
    assert group_line(wr.group()) == LINE


def test_a_group_with_a_section_names_where_it_was_asked_from():
    got = group_line(wr.group(section="Open for you"))

    assert got == LINE + ' (asked from "Open for you")'


def test_a_group_with_an_empty_question_leaves_out_the_example():
    got = group_line(wr.group(question=""))

    assert got == "commit_land via skill_message: 3 asks, all accepted"


def test_the_section_is_still_named_when_the_question_is_empty():
    got = group_line(wr.group(question="", section="reply go"))

    assert got == (
        'commit_land via skill_message: 3 asks, all accepted (asked from "reply go")'
    )


def test_the_lead_is_in_the_heading_and_a_line_per_group_follows():
    got = render_accepted(
        [wr.group(), wr.group(category="scope", count=4)], [], "over 7 days of labels"
    )

    assert got == (
        "## Accepted every time (over 7 days of labels)\n"
        "\n"
        f"{LINE}\n"
        "scope via skill_message: 4 asks, all accepted,"
        ' e.g. "Shall I merge wf-x1 to main?"\n'
    )


def test_the_section_with_no_lead_has_the_plain_heading_and_starts_with_the_groups():
    got = render_accepted([wr.group()], [], None)

    assert got == f"## Accepted every time\n\n{LINE}\n"


def test_the_section_with_a_lead_and_no_groups_says_none_under_the_heading_with_the_lead():
    got = render_accepted([], [], "over 7 days of labels")

    assert got == "## Accepted every time (over 7 days of labels)\n\nnone\n"


def test_the_section_with_no_groups_says_none():
    assert render_accepted([], [], None) == "## Accepted every time\n\nnone\n"


def test_each_skipped_sidecar_is_named_after_the_groups():
    got = render_accepted([], ["a.labels.jsonl", "b.labels.jsonl"], None)

    assert got == (
        "## Accepted every time\n"
        "\n"
        "none\n"
        "skipped a.labels.jsonl: labels unreadable\n"
        "skipped b.labels.jsonl: labels unreadable\n"
    )


def test_each_group_proposes_stopping_the_ask_with_its_latest_ask_as_evidence():
    got = accepted_proposals([wr.group(), wr.group(category="scope", count=4, line=7)])

    assert got == [
        {
            "line": "Stop asking commit_land via skill_message? 3 of 3 accepted in 28 days",
            "evidence": f"{PATH}:3",
        },
        {
            "line": "Stop asking scope via skill_message? 4 of 4 accepted in 28 days",
            "evidence": f"{PATH}:7",
        },
    ]


def test_no_groups_make_no_proposals():
    assert accepted_proposals([]) == []
