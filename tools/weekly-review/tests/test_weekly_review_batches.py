"""Solitary units: batches.py, the model's input from the decision points.

Pure: points in, model rows, batches and the prompt text out.
"""

import pytest
import wr
from weekly_review.batches import BATCH_SIZE, batches, model_row, prompt


def model_input(**overrides):
    """The model row of wr.point(): the project shortened, the time to the minute."""
    return {
        "id": "H0001",
        "project": "skills--private",
        "ts": "2026-11-18T10:00",
        "cand": True,
        "agent_before": "Which db?",
        "user": "pg",
        **overrides,
    }


def points(count):
    return [wr.point(id=f"H{n:04d}") for n in range(1, count + 1)]


def test_a_point_becomes_the_model_row_with_only_the_fields_the_model_reads():
    assert model_row(wr.point()) == model_input()


@pytest.mark.parametrize(
    "project, want",
    [
        pytest.param(
            "-Users-ba-workspace-skills--private",
            "skills--private",
            id="a workspace repo",
        ),
        pytest.param(
            "-Users-ba-code-conf", "code-conf", id="a project outside workspace"
        ),
        pytest.param("-tmp-pytest-repo", "-tmp-pytest-repo", id="another home is kept"),
    ],
)
def test_the_project_is_shortened_as_the_study_did(project, want):
    assert model_row(wr.point(project=project))["project"] == want


def test_the_batch_size_is_50():
    assert BATCH_SIZE == 50


@pytest.mark.parametrize(
    "count, sizes",
    [
        pytest.param(0, [], id="no points make no batch"),
        pytest.param(1, [1], id="one point"),
        pytest.param(50, [50], id="a full batch"),
        pytest.param(51, [50, 1], id="one over a full batch"),
        pytest.param(120, [50, 50, 20], id="three batches"),
    ],
)
def test_points_are_cut_into_batches_of_at_most_50(count, sizes):
    assert [len(batch) for batch in batches(points(count))] == sizes


def test_rows_are_in_id_order_with_the_human_rows_before_the_dialog_rows():
    given = [
        wr.point(id="A001", kind="A"),
        wr.point(id="H0002"),
        wr.point(id="H0001"),
    ]

    assert [[row["id"] for row in batch] for batch in batches(given)] == [
        ["H0001", "H0002", "A001"]
    ]


def test_a_batch_holds_model_rows():
    assert batches([wr.point()]) == [[model_input()]]


def test_the_prompt_is_the_rubric_a_blank_line_and_the_rows_one_json_object_per_line():
    rows = [
        {
            "id": "H0001",
            "project": "p",
            "ts": "t",
            "cand": True,
            "agent_before": "a",
            "user": "u",
        },
        {
            "id": "H0002",
            "project": "q",
            "ts": "s",
            "cand": False,
            "agent_before": "b",
            "user": "v",
        },
    ]

    assert prompt("RUBRIC TEXT", rows).splitlines() == [
        "RUBRIC TEXT",
        "",
        '{"id": "H0001", "project": "p", "ts": "t", "cand": true, "agent_before": "a", "user": "u"}',
        '{"id": "H0002", "project": "q", "ts": "s", "cand": false, "agent_before": "b", "user": "v"}',
    ]
