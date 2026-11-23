"""Black-box: "## Asks" and the labels sidecar, script/weekly-review run as a process.

The transcripts are written under a temp HOME from the W46 fixture
(tests/fixtures/w46-labels.jsonl, 124 label rows of 56 turns), the claude on PATH
is tests/fake_claude.py (it checks its argv is weekly_review.model.COMMAND and
answers from the fixture, under the ids the extract gives the turns), and bd is
the fake from tests/project_setup. Five cases, one per scenario of the story:

- the "all" row of the per-category outline (the other rows are asks.py's
  solitary table tests);
- asks per landed story, with three landed beads and one ruling;
- the previous run's share beside this run's;
- the previous run's labels unreadable, and left as they were;
- a row the model does not label: the "unlabelled" line and its sidecar row.

The file is small because every rule is tested in the lowest layer that can see
it. The table's arithmetic, ordering and "–", the landed-story rule, the previous
run's choice and the line wording are asks.py's and period.py's solitary tests;
the extract's skips, windows and numbering are transcripts.py's; the batches,
parsing the answer and the sidecar rows are batches.py's and labels.py's; the
order of the steps and the refusals are cli.py's sociable test. What only a real
process proves is here: the claude call (argv and stdin), HOME's transcripts,
the page and the sidecar written side by side. The real claude's side of that
call is tests/test_weekly_review_claude_contract.py. All run in the slow set so
that script/test --full proves the wiring (decisions wf-38x, wf-ml0).
"""

import json

import pytest
import wr
from wr_resources import Project, w46_rows

pytestmark = pytest.mark.slow

PERIOD_ARGS = ("--from", "2026-11-09", "--to", "2026-11-15")
PAGE = "2026-11-09T0000Z_2026-11-16T0000Z.md"
LABELS = "2026-11-09T0000Z_2026-11-16T0000Z.labels.jsonl"
PREVIOUS_PAGE = "2026-11-02T0000Z_2026-11-09T0000Z.md"
PREVIOUS_LABELS = "2026-11-02T0000Z_2026-11-09T0000Z.labels.jsonl"


def label_row(overrides):
    """One row of a labels sidecar, a clean accepted ask by default."""
    return {
        "id": "H0001",
        "sub": 1,
        "asked": "scope",
        "rec": "yes",
        "outcome": "accepted",
        "mechanism": "ask_dialog",
        "ts": "2026-11-03T09:00:00.000Z",
        "project": "-Users-ba-workspace-skills--private",
        "path": "/home/session.jsonl",
        "line": 1,
        **overrides,
    }


def previous_sidecar(changed, accepted):
    rows = [label_row({"outcome": "other_option"})] * changed + [
        label_row({})
    ] * accepted
    return "".join(json.dumps(row) + "\n" for row in rows)


def closed_task(id):
    return wr.bead().with_id(id).with_labels().closed()


def reviewed_w46(project, unanswered=()):
    rows = w46_rows()
    extract_ids = project.hold_transcripts(rows)
    project.model_answers(rows, extract_ids, unanswered)
    return project.run(*PERIOD_ARGS)


def asks_lines(project, prefix):
    page = project.pages()[PAGE]
    section = page[page.index("## Asks\n") :].split("\n## ")[0]
    return [line for line in section.splitlines() if line.startswith(prefix)]


def sidecar_labels(project, id):
    rows = [json.loads(line) for line in project.pages()[LABELS].splitlines()]
    return [
        {key: row[key] for key in ("id", "sub", "asked", "rec", "outcome", "mechanism")}
        for row in rows
        if row["id"] == id
    ]


def test_the_all_row_counts_the_weeks_asks_and_the_share_changed(tmp_path):
    project = Project(tmp_path)

    reviewed_w46(project)

    assert asks_lines(project, "all |") == ["all | 92 | 69 | 48 | 20 | 29%"]


def test_asks_are_counted_per_landed_story_not_counting_a_ruling(tmp_path):
    project = Project(tmp_path)
    project.export(
        closed_task("wf-c1").with_closed_at("2026-11-11T09:00:00Z").build(),
        closed_task("wf-c2").with_closed_at("2026-11-11T09:00:00Z").build(),
        closed_task("wf-c3").with_closed_at("2026-11-11T09:00:00Z").build(),
        closed_task("wf-c4")
        .with_labels("ruling")
        .with_closed_at("2026-11-12T09:00:00Z")
        .build(),
    )

    reviewed_w46(project)

    assert asks_lines(project, "asks per landed story:") == [
        "asks per landed story: 17.0 (51 asks in this repo, 3 stories)"
    ]


def test_the_previous_runs_share_is_shown_beside_this_runs(tmp_path):
    project = Project(tmp_path)
    project.hold_page(PREVIOUS_PAGE, "old")
    project.hold_page(PREVIOUS_LABELS, previous_sidecar(changed=204, accepted=351))

    reviewed_w46(project)

    assert asks_lines(project, "changed:") == [
        "changed: 29% this run, 37% previous run (2026-11-02T0000Z to 2026-11-09T0000Z)"
    ]


def test_the_previous_runs_unreadable_labels_are_named_and_left_as_they_were(tmp_path):
    project = Project(tmp_path)
    project.hold_page(PREVIOUS_PAGE, "old")
    project.hold_page(PREVIOUS_LABELS, "not json")

    reviewed_w46(project)

    assert (asks_lines(project, "changed:"), project.pages()[PREVIOUS_LABELS]) == (
        [
            "changed: 29% this run; previous run's labels unreadable: tmp/weekly-review/2026-11-02T0000Z_2026-11-09T0000Z.labels.jsonl"
        ],
        "not json",
    )


def test_a_row_the_model_does_not_label_is_counted_unlabelled_and_kept(tmp_path):
    project = Project(tmp_path)

    reviewed_w46(project, unanswered=("H0001",))

    assert (asks_lines(project, "unlabelled:"), sidecar_labels(project, "H0001")) == (
        ["unlabelled: 1"],
        [
            {
                "id": "H0001",
                "sub": 1,
                "asked": None,
                "rec": None,
                "outcome": None,
                "mechanism": None,
            }
        ],
    )
