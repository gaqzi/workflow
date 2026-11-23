"""Solitary units: asks.py, the "## Asks" section from the labels sidecar rows.

All pure: sidecar rows (wr.sidecar_row), landed-story records (wr.bead) and the
previous run come in as arguments, the table, the shares and the section text
are the return values. An ask is a row whose `asked` is not null; a row the model
did not label (wr.unlabelled_row) is counted only as "unlabelled".
"""

from pathlib import PurePosixPath

import pytest
import wr
from weekly_review.asks import (
    Previous,
    ask_table,
    changed_share,
    landed_stories,
    own_project,
    render_asks,
    share_text,
)
from wr_resources import w46_rows

OWN = "-srv-weekly"
START = wr.utc(2026, 11, 9)
END = wr.utc(2026, 11, 16)
PREVIOUS_PATH = "tmp/weekly-review/2026-11-02T0000Z_2026-11-09T0000Z.labels.jsonl"
PREVIOUS_PERIOD = "2026-11-02T0000Z to 2026-11-09T0000Z"


KEYS = ("id", "sub", "asked", "rec", "outcome", "mechanism", "ts", "project")


def ask(**overrides):
    return wr.sidecar_row(**overrides)


def asks_of(
    asked,
    accepted=0,
    amended=0,
    other_option=0,
    rejected=0,
    unclear=0,
    no_rec=0,
):
    """Rows of one category: those with a recommendation, then those without."""
    with_rec = (
        ["accepted"] * accepted
        + ["accepted_amended"] * amended
        + ["other_option"] * other_option
        + ["rejected_redirected"] * rejected
        + ["unclear"] * unclear
    )
    rows = [ask(asked=asked, rec="yes", outcome=outcome) for outcome in with_rec]
    return rows + [
        ask(asked=asked, rec="no", outcome="open_answered") for _ in range(no_rec)
    ]


def category(name, asks, with_rec, accepted, changed, share):
    return {
        "category": name,
        "asks": asks,
        "with_rec": with_rec,
        "accepted": accepted,
        "changed": changed,
        "share": share,
    }


def story():
    """A landed story: a closed task in the period, labelled with an area only."""
    return (
        wr.bead()
        .with_id("wf-c1")
        .with_issue_type("task")
        .with_labels("area:repo-tooling")
        .closed()
        .with_closed_at("2026-11-11T10:00:00Z")
    )


def default_rows():
    return [
        ask(id="H0001", asked="technical", rec="yes", outcome="accepted", project=OWN),
        ask(
            id="H0002",
            asked="technical",
            rec="yes",
            outcome="rejected_redirected",
            project=OWN,
        ),
        ask(
            id="H0003",
            asked="scope",
            rec="no",
            outcome="open_answered",
            project="-other",
        ),
    ]


def default_stories():
    return [story().with_id("wf-c1").build(), story().with_id("wf-c2").build()]


def previous(**overrides):
    rows = [
        ask(id="H0001", rec="yes", outcome="accepted"),
        ask(id="H0002", rec="yes", outcome="accepted"),
        ask(id="H0003", rec="yes", outcome="rejected_redirected"),
        ask(id="H0004", rec="no", outcome="open_answered"),
    ]
    return Previous(
        **{"period": PREVIOUS_PERIOD, "path": PREVIOUS_PATH, "rows": rows, **overrides}
    )


def rendered(**overrides):
    call = {
        "rows": default_rows(),
        "stories": default_stories(),
        "own_project": OWN,
        "previous": None,
        "failures": [],
        **overrides,
    }
    return render_asks(**call)


def line_with(text, prefix):
    return [line for line in text.splitlines() if line.startswith(prefix)]


def test_the_default_asks_make_the_whole_section():
    assert rendered() == (
        "## Asks\n"
        "\n"
        "category | asks | with rec | accepted | changed | share\n"
        "--- | --- | --- | --- | --- | ---\n"
        "technical | 2 | 2 | 1 | 1 | 50%\n"
        "scope | 1 | 0 | 0 | 0 | –\n"
        "all | 3 | 2 | 1 | 1 | 50%\n"
        "\n"
        "changed: 50% this run\n"
        "asks per landed story: 1.0 (2 asks in this repo, 2 stories)\n"
    )


def test_no_asks_make_a_table_of_the_all_row_with_zeros():
    assert rendered(rows=[], stories=[]) == (
        "## Asks\n"
        "\n"
        "category | asks | with rec | accepted | changed | share\n"
        "--- | --- | --- | --- | --- | ---\n"
        "all | 0 | 0 | 0 | 0 | –\n"
        "\n"
        "changed: – this run\n"
        "asks per landed story: – (0 asks in this repo, 0 stories)\n"
    )


def test_a_previous_run_with_readable_labels_is_shown_beside_this_runs_share():
    got = rendered(previous=previous())

    assert line_with(got, "changed:") == [
        "changed: 50% this run, 33% previous run (2026-11-02T0000Z to 2026-11-09T0000Z)"
    ]


def test_a_previous_run_with_unreadable_labels_names_the_file():
    got = rendered(previous=previous(rows=None))

    assert line_with(got, "changed:") == [
        (
            "changed: 50% this run; previous run's labels unreadable: "
            "tmp/weekly-review/2026-11-02T0000Z_2026-11-09T0000Z.labels.jsonl"
        )
    ]


def test_a_previous_run_without_a_recommendation_shows_a_dash_for_its_share():
    got = rendered(previous=previous(rows=[ask(rec="no", outcome="open_answered")]))

    assert line_with(got, "changed:") == [
        "changed: 50% this run, – previous run (2026-11-02T0000Z to 2026-11-09T0000Z)"
    ]


def test_a_dash_for_this_runs_share_is_printed_as_a_dash():
    got = rendered(rows=[ask(rec="no", outcome="open_answered", project=OWN)])

    assert line_with(got, "changed:") == ["changed: – this run"]


def test_a_row_the_model_did_not_label_is_counted_on_the_unlabelled_line_last():
    got = rendered(rows=[*default_rows(), wr.unlabelled_row(id="H0004")])

    assert got.splitlines()[-1] == "unlabelled: 1"


def test_a_row_the_model_did_not_label_is_not_an_ask():
    got = rendered(rows=[*default_rows(), wr.unlabelled_row(id="H0004", project=OWN)])

    assert line_with(got, "all |") == ["all | 3 | 2 | 1 | 1 | 50%"]


def test_a_failed_batch_adds_a_line_after_the_unlabelled_line_with_its_row_count_and_message():
    got = rendered(
        rows=[*default_rows(), wr.unlabelled_row(id="H0004")],
        failures=[(50, "claude failed with exit code 1")],
    )

    assert got.splitlines()[-2:] == [
        "unlabelled: 1",
        "labelling failed for 50 rows: claude failed with exit code 1",
    ]


def test_each_failed_batch_has_its_own_line_in_order():
    got = rendered(
        failures=[(50, "claude failed with exit code 1"), (1, "cannot run claude: x")]
    )

    assert line_with(got, "labelling failed") == [
        "labelling failed for 50 rows: claude failed with exit code 1",
        "labelling failed for 1 rows: cannot run claude: x",
    ]


def test_there_is_no_unlabelled_line_when_every_row_is_labelled():
    assert line_with(rendered(), "unlabelled") == []


@pytest.mark.parametrize(
    "own_asks, stories, line",
    [
        pytest.param(
            3,
            2,
            "asks per landed story: 1.5 (3 asks in this repo, 2 stories)",
            id="a half",
        ),
        pytest.param(
            1,
            3,
            "asks per landed story: 0.3 (1 asks in this repo, 3 stories)",
            id="a third rounds down",
        ),
        pytest.param(
            2,
            3,
            "asks per landed story: 0.7 (2 asks in this repo, 3 stories)",
            id="two thirds round up",
        ),
        pytest.param(
            2,
            0,
            "asks per landed story: – (2 asks in this repo, 0 stories)",
            id="no stories show a dash",
        ),
    ],
)
def test_the_asks_per_landed_story_line_has_one_decimal_or_a_dash(
    own_asks, stories, line
):
    got = rendered(
        rows=[ask(id=f"H{n:04d}", project=OWN) for n in range(own_asks)],
        stories=[story().build() for _ in range(stories)],
    )

    assert line_with(got, "asks per landed story:") == [line]


def test_asks_per_landed_story_count_only_the_asks_of_the_repos_own_project():
    got = rendered(rows=[ask(project=OWN), ask(project="-other-project")])

    assert line_with(got, "asks per landed story:") == [
        "asks per landed story: 0.5 (1 asks in this repo, 2 stories)"
    ]


@pytest.mark.parametrize(
    "changed, with_rec, want",
    [
        pytest.param(4, 23, "17%", id="a share rounds down below a half"),
        pytest.param(9, 17, "53%", id="a share rounds up above a half"),
        pytest.param(1, 8, "13%", id="a share of exactly a half rounds up"),
        pytest.param(204, 555, "37%", id="the previous run of the story"),
        pytest.param(0, 7, "0%", id="none changed is 0%"),
        pytest.param(5, 5, "100%", id="all changed is 100%"),
        pytest.param(0, 0, "–", id="no recommendation is a dash"),
    ],
)
def test_the_share_is_the_changed_over_those_with_a_recommendation_as_a_whole_percent(
    changed, with_rec, want
):
    assert share_text(changed, with_rec) == want


@pytest.mark.parametrize(
    "rows, row",
    [
        pytest.param(
            asks_of("technical", accepted=19, amended=2, rejected=2, no_rec=6),
            category("technical", 29, 23, 19, 4, "17%"),
            id="technical",
        ),
        pytest.param(
            asks_of(
                "scope", accepted=7, other_option=5, rejected=4, unclear=1, no_rec=3
            ),
            category("scope", 20, 17, 7, 9, "53%"),
            id="scope, where an unclear answer has a recommendation but is not changed",
        ),
        pytest.param(
            asks_of("other", accepted=7, no_rec=3),
            category("other", 10, 7, 7, 0, "0%"),
            id="other",
        ),
        pytest.param(
            asks_of("intent_why", no_rec=9),
            category("intent_why", 9, 0, 0, 0, "–"),
            id="intent_why, with no recommendation at all",
        ),
        pytest.param(
            asks_of("process", accepted=6, amended=2, no_rec=1),
            category("process", 9, 8, 6, 2, "25%"),
            id="process",
        ),
        pytest.param(
            asks_of("freeze_text", accepted=4, other_option=3),
            category("freeze_text", 7, 7, 4, 3, "43%"),
            id="freeze_text",
        ),
        pytest.param(
            asks_of("commit_land", accepted=4),
            category("commit_land", 4, 4, 4, 0, "0%"),
            id="commit_land",
        ),
        pytest.param(
            asks_of("cost_gate", accepted=1, no_rec=1),
            category("cost_gate", 2, 1, 1, 0, "0%"),
            id="cost_gate",
        ),
        pytest.param(
            asks_of("taste_wording", rejected=1),
            category("taste_wording", 1, 1, 0, 1, "100%"),
            id="taste_wording",
        ),
        pytest.param(
            asks_of("undefined_behaviour", other_option=1),
            category("undefined_behaviour", 1, 1, 0, 1, "100%"),
            id="undefined_behaviour",
        ),
    ],
)
def test_a_category_row_counts_its_asks_those_with_a_recommendation_and_the_changed(
    rows, row
):
    assert ask_table(rows) == [row, {**row, "category": "all"}]


def test_the_table_is_ordered_by_asks_descending_then_category_name_with_all_last():
    rows = [
        *asks_of("scope", accepted=1),
        *asks_of("technical", accepted=2),
        *asks_of("process", accepted=1),
        *asks_of("cost_gate", accepted=1),
    ]

    assert [row["category"] for row in ask_table(rows)] == [
        "technical",
        "cost_gate",
        "process",
        "scope",
        "all",
    ]


def test_no_rows_make_only_the_all_row_with_zeros_and_a_dash():
    assert ask_table([]) == [category("all", 0, 0, 0, 0, "–")]


def test_a_row_the_model_did_not_label_is_left_out_of_the_table():
    rows = [*asks_of("technical", accepted=1), wr.unlabelled_row()]

    assert ask_table(rows) == [
        category("technical", 1, 1, 1, 0, "0%"),
        category("all", 1, 1, 1, 0, "0%"),
    ]


@pytest.mark.parametrize(
    "rows, want",
    [
        pytest.param([], "–", id="no rows"),
        pytest.param(
            [*asks_of("scope", accepted=1), *asks_of("scope", rejected=1)],
            "50%",
            id="rejected is changed",
        ),
        pytest.param(
            [*asks_of("scope", accepted=1), *asks_of("scope", amended=1)],
            "50%",
            id="amended is changed",
        ),
        pytest.param(
            [*asks_of("scope", accepted=1), *asks_of("scope", other_option=1)],
            "50%",
            id="another option is changed",
        ),
        pytest.param(
            asks_of("scope", accepted=1, no_rec=5),
            "0%",
            id="asks without a recommendation do not count",
        ),
        pytest.param(
            [*asks_of("scope", accepted=1), wr.unlabelled_row()],
            "0%",
            id="a row the model did not label does not count",
        ),
    ],
)
def test_the_changed_share_alone_counts_as_the_table_does(rows, want):
    assert changed_share(rows) == want


@pytest.mark.parametrize(
    "bead",
    [
        pytest.param(story(), id="a task closed in the period"),
        pytest.param(story().with_issue_type("bug"), id="a bug"),
        pytest.param(story().with_labels(), id="a bead with no labels"),
        pytest.param(
            story().with_closed_at("2026-11-09T00:00:00Z"),
            id="closed exactly at the start",
        ),
    ],
)
def test_a_closed_task_or_bug_in_the_period_without_ruling_or_feedback_is_landed(bead):
    got = landed_stories([bead.build()], START, END)

    assert [record["id"] for record in got] == ["wf-c1"]


@pytest.mark.parametrize(
    "bead",
    [
        pytest.param(story().with_issue_type("epic"), id="an epic"),
        pytest.param(story().with_status("open"), id="an open bead"),
        pytest.param(story().with_labels("ruling"), id="a ruling"),
        pytest.param(story().with_labels("feedback", "triage"), id="a feedback bead"),
        pytest.param(
            story().with_closed_at("2026-11-16T00:00:00Z"),
            id="closed exactly at the end",
        ),
        pytest.param(
            story().with_closed_at("2026-11-08T23:59:00Z"),
            id="closed before the start",
        ),
        pytest.param(story().without("closed_at"), id="a bead with no closed_at"),
        pytest.param(
            story().with_closed_at("yesterday"), id="a closed_at that is not a time"
        ),
    ],
)
def test_a_bead_that_is_not_a_closed_task_or_bug_of_the_period_is_not_landed(bead):
    assert landed_stories([bead.build()], START, END) == []


def test_only_the_landed_beads_among_several_records_are_returned_in_order():
    records = [
        story().with_id("wf-c1").build(),
        story().with_id("wf-c2").with_labels("ruling").build(),
        story().with_id("wf-c3").build(),
    ]

    assert [r["id"] for r in landed_stories(records, START, END)] == ["wf-c1", "wf-c3"]


@pytest.mark.parametrize(
    "root, want",
    [
        pytest.param(
            "/Users/ba/workspace/skills--private",
            "-Users-ba-workspace-skills--private",
            id="a path with a double dash",
        ),
        pytest.param("/srv/weekly", "-srv-weekly", id="plain segments"),
        pytest.param(
            "/tmp/pytest-0/a.b_c d/repo",
            "-tmp-pytest-0-a-b-c-d-repo",
            id="dots, underscores and spaces are not letters or digits",
        ),
    ],
)
def test_the_own_project_is_the_root_with_every_other_character_a_dash(root, want):
    assert own_project(PurePosixPath(root)) == want


def test_the_week_46_fixture_gives_the_ten_categories_and_the_all_row_of_the_story():
    rows = [
        wr.sidecar_row(**{key: row[key] for key in KEYS})
        for row in w46_rows()
        if row.get("asked") is not None
    ]

    assert ask_table(rows) == [
        category("technical", 29, 23, 19, 4, "17%"),
        category("scope", 20, 17, 7, 9, "53%"),
        category("other", 10, 7, 7, 0, "0%"),
        category("intent_why", 9, 0, 0, 0, "–"),
        category("process", 9, 8, 6, 2, "25%"),
        category("freeze_text", 7, 7, 4, 3, "43%"),
        category("commit_land", 4, 4, 4, 0, "0%"),
        category("cost_gate", 2, 1, 1, 0, "0%"),
        category("taste_wording", 1, 1, 0, 1, "100%"),
        category("undefined_behaviour", 1, 1, 0, 1, "100%"),
        category("all", 92, 69, 48, 20, "29%"),
    ]
