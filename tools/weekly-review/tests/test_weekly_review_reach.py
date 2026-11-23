"""Solitary units: reach.py, did the deciding agent have a workflow skill loaded.

Pure. `loads_skill` reads one transcript line, `project_label` shortens a
project directory name, `reach_line` takes the labels sidecar's rows and, per
transcript path, the line numbers that load a workflow skill (None when the
transcript could not be read). A changed answer (`rec == "yes"` and an outcome
`asks.CHANGED_OUTCOMES` names) is "none loaded" when no load line is before the
row's own line. Projects are ordered by label; unreadable transcripts are left
out of the share and of its "of N", and counted after it.
"""

import pytest
import wr
from weekly_review.reach import loads_skill, project_label, reach_line

SKILLS = "-Users-ba-workspace-skills--private"
PATH_1 = "/h/.claude/projects/p/one.jsonl"
PATH_2 = "/h/.claude/projects/p/two.jsonl"
PATH_3 = "/h/.claude/projects/p/three.jsonl"
PATH_4 = "/h/.claude/projects/p/four.jsonl"


def changed_row(**overrides):
    return wr.sidecar_row(
        **{
            "rec": "yes",
            "outcome": "rejected_redirected",
            "project": SKILLS,
            "path": PATH_1,
            "line": 10,
            **overrides,
        }
    )


def four_changed_one_without_a_load():
    return {
        "rows": [
            changed_row(path=PATH_1),
            changed_row(path=PATH_2),
            changed_row(path=PATH_3),
            changed_row(path=PATH_4),
        ],
        "loads": {PATH_1: [3], PATH_2: [4], PATH_3: [], PATH_4: [9]},
    }


def reach(state):
    return reach_line(state["rows"], state["loads"])


def test_one_of_four_changed_answers_without_a_loaded_skill_is_25_percent():
    assert reach(four_changed_one_without_a_load()) == (
        "changed with no workflow skill loaded: skills--private 25% (1 of 4)"
    )


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(
            '{"type":"x","text":"Launching skill: workflow:dispatch"}',
            id="the launch text",
        ),
        pytest.param(
            "Launching skill: workflow:test-design", id="the launch text alone"
        ),
        pytest.param(
            '{"name":"Skill","input":{"skill":"workflow:dispatch"}}',
            id="a compact skill call",
        ),
        pytest.param(
            '{"name": "Skill", "input": {"skill": "workflow:dispatch"}}',
            id="a spaced skill call",
        ),
    ],
)
def test_a_line_that_loads_a_workflow_skill(line):
    assert loads_skill(line) is True


@pytest.mark.parametrize(
    "line",
    [
        pytest.param("Launching skill: crumb", id="another skill's launch"),
        pytest.param('{"input":{"skill":"claude-api"}}', id="another skill's call"),
        pytest.param("a workflow: note", id="the word workflow"),
        pytest.param("", id="an empty line"),
    ],
)
def test_a_line_that_does_not_load_a_workflow_skill(line):
    assert loads_skill(line) is False


@pytest.mark.parametrize(
    "project, label",
    [
        pytest.param(
            "-Users-ba-workspace-skills--private",
            "skills--private",
            id="under workspace",
        ),
        pytest.param(
            "-Users-ba-code-conf", "Users-ba-code-conf", id="not under workspace"
        ),
        pytest.param("--double", "double", id="every leading dash"),
        pytest.param("plain", "plain", id="no dash"),
    ],
)
def test_a_project_label_drops_the_workspace_prefix_or_the_leading_dashes(
    project, label
):
    assert project_label(project) == label


@pytest.mark.parametrize(
    "loaded_at, share",
    [
        pytest.param([], "100% (1 of 1)", id="no load at all"),
        pytest.param([9], "0% (0 of 1)", id="a load before the row"),
        pytest.param(
            [10], "100% (1 of 1)", id="a load on the row's own line is not before it"
        ),
        pytest.param([11], "100% (1 of 1)", id="a load after the row"),
        pytest.param([2, 11], "0% (0 of 1)", id="one load before and one after"),
    ],
)
def test_a_changed_answer_counts_when_no_load_comes_before_its_line(loaded_at, share):
    got = reach_line([changed_row()], {PATH_1: loaded_at})

    assert got == f"changed with no workflow skill loaded: skills--private {share}"


def test_answers_that_are_not_changed_are_not_counted():
    state = {
        "rows": [
            changed_row(),
            changed_row(outcome="accepted"),
            changed_row(rec="no"),
            changed_row(outcome="unclear"),
            wr.unlabelled_row(),
        ],
        "loads": {PATH_1: []},
    }

    assert reach(state) == (
        "changed with no workflow skill loaded: skills--private 100% (1 of 1)"
    )


def test_each_of_the_three_changed_outcomes_is_a_changed_answer():
    outcomes = ("accepted_amended", "other_option", "rejected_redirected")
    state = {
        "rows": [changed_row(outcome=outcome) for outcome in outcomes],
        "loads": {PATH_1: []},
    }

    assert reach(state) == (
        "changed with no workflow skill loaded: skills--private 100% (3 of 3)"
    )


def test_with_no_changed_answer_the_line_says_so():
    state = {"rows": [changed_row(outcome="accepted")], "loads": {}}

    assert reach(state) == "changed with no workflow skill loaded: no changed answers"


def test_with_no_rows_the_line_says_no_changed_answers():
    assert reach_line([], {}) == (
        "changed with no workflow skill loaded: no changed answers"
    )


def test_projects_are_listed_by_label_whatever_the_order_of_the_rows():
    state = {
        "rows": [
            changed_row(project="-Users-ba-workspace-b", path=PATH_2),
            changed_row(project="-Users-ba-workspace-a", path=PATH_1),
            changed_row(project="-Users-ba-workspace-a", path=PATH_3),
            changed_row(project="-Users-ba-workspace-a", path=PATH_3),
            changed_row(project="-Users-ba-workspace-a", path=PATH_3),
        ],
        "loads": {PATH_1: [], PATH_2: [1], PATH_3: [1]},
    }

    assert reach(state) == (
        "changed with no workflow skill loaded: a 25% (1 of 4), b 0% (0 of 1)"
    )


def test_an_unreadable_transcript_is_left_out_of_the_share_and_counted_after_it():
    state = {
        "rows": [
            changed_row(path=PATH_1),
            changed_row(path=PATH_2),
            changed_row(path=PATH_3),
        ],
        "loads": {PATH_1: [], PATH_2: [1], PATH_3: None},
    }

    assert reach(state) == (
        "changed with no workflow skill loaded: skills--private 50% (1 of 2, 1 unreadable)"
    )


def test_a_project_whose_transcripts_are_all_unreadable_has_no_share():
    state = {
        "rows": [changed_row(path=PATH_1), changed_row(path=PATH_2)],
        "loads": {PATH_1: None, PATH_2: None},
    }

    assert reach(state) == (
        "changed with no workflow skill loaded: skills--private – (0 of 0, 2 unreadable)"
    )
