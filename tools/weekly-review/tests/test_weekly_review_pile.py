"""Solitary units: pile.waiting_pile and pile.render_pile.

waiting_pile is pure: the parsed `bd export` records and `now` in, the pile out.
The default records are the default feedback bead (wf-a1) and the awaiting-use
bead (wf-b1) at 2026-11-23 07:00 UTC.
"""

import pytest
import wr
from weekly_review.pile import render_pile, waiting_pile
from weekly_review.shape import Refusal


def refused(call):
    with pytest.raises(Refusal) as caught:
        call()
    return caught.value.code, caught.value.message


def piled(*beads):
    return waiting_pile([b.build() for b in beads], wr.NOW)


def feedback(*labels):
    return wr.bead().with_labels("feedback", "triage", *labels)


def test_the_default_records_make_the_default_pile():
    assert piled(wr.bead(), wr.bead().awaiting_use()) == wr.pile()


def test_the_feedback_pile_is_listed_by_area_with_the_oldest_bead_of_each():
    got = piled(
        wr.bead(),
        wr.bead()
        .with_id("wf-a2")
        .with_title("Shorter asks")
        .with_created_at("2026-11-10T09:00:00Z"),
        wr.bead()
        .with_id("wf-a3")
        .with_title("Tidy")
        .with_labels("feedback", "triage", "area:dispatch")
        .with_created_at("2026-11-05T09:00:00Z"),
        wr.bead()
        .with_id("wf-a4")
        .with_labels("feedback", "triage", "area:dispatch")
        .closed(),
    )

    assert got == wr.pile(
        feedback=[
            wr.area_row(count=2),
            wr.area_row(
                area="dispatch",
                oldest_id="wf-a3",
                oldest_title="Tidy",
                oldest_created="2026-11-05",
            ),
        ],
        awaiting_use=[],
    )


def test_areas_are_ordered_by_count_descending_then_by_name():
    got = piled(
        feedback("area:b").with_id("wf-1"),
        feedback("area:a").with_id("wf-2"),
        feedback("area:c").with_id("wf-3"),
        feedback("area:c").with_id("wf-4"),
    )

    assert got == wr.pile(
        feedback=[
            wr.area_row(area="c", count=2, oldest_id="wf-3"),
            wr.area_row(area="a", oldest_id="wf-2"),
            wr.area_row(area="b", oldest_id="wf-1"),
        ],
        awaiting_use=[],
    )


def test_a_bead_with_no_area_label_is_counted_under_no_area():
    got = piled(feedback())

    assert got == wr.pile(feedback=[wr.area_row(area="no area")], awaiting_use=[])


def test_a_bead_with_two_area_labels_is_counted_under_each():
    got = piled(feedback("area:b", "area:a"))

    assert got == wr.pile(
        feedback=[wr.area_row(area="a"), wr.area_row(area="b")], awaiting_use=[]
    )


def test_the_oldest_bead_of_an_area_is_the_one_created_first_whatever_the_order():
    got = piled(
        feedback("area:x")
        .with_id("wf-new")
        .with_title("Newer")
        .with_created_at("2026-11-10T09:00:00Z"),
        feedback("area:x")
        .with_id("wf-old")
        .with_title("Older")
        .with_created_at("2026-10-30T23:59:00Z"),
    )

    assert got == wr.pile(
        feedback=[
            wr.area_row(
                area="x",
                count=2,
                oldest_id="wf-old",
                oldest_title="Older",
                oldest_created="2026-10-30",
            )
        ],
        awaiting_use=[],
    )


def test_two_beads_created_at_the_same_time_are_told_apart_by_id():
    got = piled(
        feedback("area:x").with_id("wf-a2"), feedback("area:x").with_id("wf-a1")
    )

    assert got == wr.pile(feedback=[wr.area_row(area="x", count=2)], awaiting_use=[])


@pytest.mark.parametrize(
    "bead",
    [
        pytest.param(wr.bead().closed(), id="a closed feedback bead"),
        pytest.param(
            wr.bead().with_status("in_progress"), id="a claimed feedback bead"
        ),
        pytest.param(
            wr.bead().awaiting_use().closed(), id="a closed awaiting-use bead"
        ),
        pytest.param(
            wr.bead().awaiting_use().with_status("in_progress"),
            id="a claimed awaiting-use bead",
        ),
    ],
)
def test_only_open_beads_are_in_the_pile(bead):
    assert piled(bead) == wr.pile(feedback=[], awaiting_use=[])


@pytest.mark.parametrize(
    "labels",
    [
        pytest.param(("feedback",), id="feedback without triage"),
        pytest.param(("triage",), id="triage without feedback"),
        pytest.param(("area:majordomo",), id="an area label alone"),
        pytest.param((), id="no labels at all"),
    ],
)
def test_feedback_needs_both_the_feedback_and_the_triage_label(labels):
    assert piled(wr.bead().with_labels(*labels)) == wr.pile(
        feedback=[], awaiting_use=[]
    )


def test_awaiting_use_beads_are_listed_oldest_updated_first():
    got = piled(
        wr.bead()
        .awaiting_use()
        .with_id("wf-b2")
        .with_title("Other")
        .with_updated_at("2026-11-10T00:00:00Z"),
        wr.bead().awaiting_use(),
    )

    assert got == wr.pile(
        feedback=[],
        awaiting_use=[
            wr.awaiting_row(),
            wr.awaiting_row(id="wf-b2", title="Other", days=13),
        ],
    )


@pytest.mark.parametrize(
    "updated_at, days",
    [
        pytest.param("2026-11-03T07:00:00Z", 20, id="exactly 20 days"),
        pytest.param("2026-11-03T06:59:00Z", 20, id="20 days and a minute"),
        pytest.param("2026-11-03T07:01:00Z", 19, id="a minute short of 20 days"),
        pytest.param("2026-11-23T06:00:00Z", 0, id="an hour ago"),
    ],
)
def test_the_age_is_counted_in_whole_days_rounded_down(updated_at, days):
    got = piled(wr.bead().awaiting_use().with_updated_at(updated_at))

    assert got == wr.pile(feedback=[], awaiting_use=[wr.awaiting_row(days=days)])


def test_beads_the_pile_does_not_list_may_lack_timestamps():
    got = piled(
        wr.bead().closed().without("created_at").without("updated_at"),
        wr.bead().with_labels().without("created_at").without("updated_at"),
        wr.bead().without("updated_at"),
    )

    assert got == wr.pile(awaiting_use=[])


@pytest.mark.parametrize(
    "bead, message",
    [
        pytest.param(
            wr.bead().without("created_at"),
            "bead wf-a1 has no usable created_at",
            id="a feedback bead without created_at",
        ),
        pytest.param(
            wr.bead().with_created_at("yesterday"),
            "bead wf-a1 has no usable created_at",
            id="a feedback bead with a created_at that is no time",
        ),
        pytest.param(
            wr.bead().awaiting_use().without("updated_at"),
            "bead wf-b1 has no usable updated_at",
            id="an awaiting-use bead without updated_at",
        ),
        pytest.param(
            wr.bead().awaiting_use().with_updated_at(""),
            "bead wf-b1 has no usable updated_at",
            id="an awaiting-use bead with an empty updated_at",
        ),
    ],
)
def test_a_bead_the_pile_needs_a_time_from_is_refused_with_status_1(bead, message):
    assert refused(lambda: piled(bead)) == (1, message)


def test_the_default_pile_renders_one_block_per_list():
    got = render_pile(wr.pile())

    assert got.strip("\n").splitlines() == [
        "### Feedback to triage",
        'majordomo: 1 (oldest wf-a1 "Ask fewer", 2026-11-02)',
        "",
        "### Awaiting use",
        'awaiting use: wf-b1 "Commit freely", 20 days since updated',
    ]


def test_two_areas_render_in_the_order_given_one_line_each():
    got = render_pile(
        wr.pile(
            feedback=[
                wr.area_row(count=2),
                wr.area_row(
                    area="dispatch",
                    oldest_id="wf-a3",
                    oldest_title="Tidy",
                    oldest_created="2026-11-05",
                ),
            ],
            awaiting_use=[],
        )
    )

    assert got.strip("\n").splitlines()[:3] == [
        "### Feedback to triage",
        'majordomo: 2 (oldest wf-a1 "Ask fewer", 2026-11-02)',
        'dispatch: 1 (oldest wf-a3 "Tidy", 2026-11-05)',
    ]


def test_an_empty_feedback_list_reads_none():
    got = render_pile(wr.pile(feedback=[]))

    assert got.strip("\n").splitlines() == [
        "### Feedback to triage",
        "none",
        "",
        "### Awaiting use",
        'awaiting use: wf-b1 "Commit freely", 20 days since updated',
    ]


def test_an_empty_awaiting_use_list_reads_none():
    got = render_pile(wr.pile(awaiting_use=[]))

    assert got.strip("\n").splitlines() == [
        "### Feedback to triage",
        'majordomo: 1 (oldest wf-a1 "Ask fewer", 2026-11-02)',
        "",
        "### Awaiting use",
        "none",
    ]


@pytest.mark.parametrize(
    "days, text",
    [
        pytest.param(0, "0 days since updated", id="no days is plural"),
        pytest.param(1, "1 day since updated", id="one day is singular"),
        pytest.param(2, "2 days since updated", id="two days is plural"),
    ],
)
def test_the_age_is_worded_in_the_singular_for_one_day(days, text):
    got = render_pile(wr.pile(feedback=[], awaiting_use=[wr.awaiting_row(days=days)]))

    assert (
        got.strip("\n").splitlines()[-1]
        == f'awaiting use: wf-b1 "Commit freely", {text}'
    )
