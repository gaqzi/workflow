"""Solitary unit tests of the pure functions in script/context.

Literals in, literals out, no mocks. The wiring (bd, exit codes) is proved
in test_context_blackbox.py. parse_bulk_read is copied from script/decisions
because each script ships alone; its full table lives in
test_decisions_unit.py, so only the empty answer and the refusals are pinned here.
current_decisions is the rule for which decisions an area's context lists;
render_decisions turns them into lines.
"""

import json

import pytest

from project_setup import a
from project_setup.scripts import load_script

context = load_script("context")


def test_an_empty_bd_answer_holds_no_records():
    assert context.parse_bulk_read("") == []


def test_a_record_holding_a_raw_next_line_character_in_a_string_is_one_record_with_its_title_intact():
    answer = (
        json.dumps({"id": "rb-t1", "title": "Define\x85schema"}, ensure_ascii=False)
        + "\n"
    )

    assert context.parse_bulk_read(answer) == [
        {"id": "rb-t1", "title": "Define\x85schema"}
    ]


def test_the_decisions_section_of_an_area_with_no_decisions_is_the_heading_and_how_to_read_one():
    assert context.render_decisions(["api"], []) == (
        "━━ Decisions for: api\n"
        "\n"
        "Read a decision in full, with its rationale: bd show <id>\n"
    )


def test_an_argument_naming_two_areas_splits_at_the_comma_into_two_areas():
    assert context.areas_of_argument("api,web") == ["api", "web"]


def test_an_argument_naming_one_area_is_that_one_area():
    assert context.areas_of_argument("api") == ["api"]


def amounts():
    return (
        a.decision()
        .with_id("rb-d1")
        .with_title("Amounts are stored in cents")
        .accepted()
    )


def pages():
    return (
        a.decision()
        .with_id("rb-d3")
        .with_title("Pages render on the server")
        .with_labels("area:web")
        .accepted()
    )


def test_the_decisions_section_lists_each_decision_as_its_id_and_title_in_the_order_given():
    got = context.render_decisions(["api", "web"], [amounts().build(), pages().build()])

    assert got == (
        "━━ Decisions for: api web\n"
        "\n"
        "rb-d1  Amounts are stored in cents\n"
        "rb-d3  Pages render on the server\n"
        "\n"
        "Read a decision in full, with its rationale: bd show <id>\n"
    )


@pytest.mark.parametrize(
    "records, areas, expected",
    [
        pytest.param(
            [amounts().build()],
            ["api"],
            [amounts().build()],
            id="an_accepted_decision_of_the_area_is_current",
        ),
        pytest.param(
            [
                amounts().build(),
                a.decision().with_id("rb-d2").accepted().superseded_by("rb-d1").build(),
            ],
            ["api"],
            [amounts().build()],
            id="a_decision_superseded_by_another_is_not_current",
        ),
        pytest.param(
            [
                amounts().build(),
                a.decision().with_id("rb-d2").closed_as("rejected").build(),
            ],
            ["api"],
            [amounts().build()],
            id="a_rejected_decision_is_not_current",
        ),
        pytest.param(
            [amounts().build(), a.decision().with_id("rb-d2").build()],
            ["api"],
            [amounts().build()],
            id="an_open_decision_is_not_current",
        ),
        pytest.param(
            [amounts().build(), a.decision().with_id("rb-d2").in_progress().build()],
            ["api"],
            [amounts().build()],
            id="an_in_progress_decision_is_not_current",
        ),
        pytest.param(
            [
                amounts().build(),
                a.decision()
                .with_id("rb-d2")
                .with_issue_type("task")
                .accepted()
                .build(),
            ],
            ["api"],
            [amounts().build()],
            id="an_accepted_task_of_the_area_is_not_current",
        ),
        pytest.param(
            [
                amounts().build(),
                a.decision()
                .with_id("rb-d2")
                .closed_as("accepted")
                .with_status("open")
                .build(),
            ],
            ["api"],
            [amounts().build()],
            id="a_decision_with_an_accepted_reason_that_is_not_closed_is_not_current",
        ),
        pytest.param(
            [
                amounts().build(),
                a.decision()
                .with_id("rb-d2")
                .with_labels("area:web")
                .accepted()
                .build(),
            ],
            ["api"],
            [amounts().build()],
            id="an_accepted_decision_of_another_area_is_not_current",
        ),
        pytest.param(
            [amounts().build(), pages().build()],
            ["api", "web"],
            [amounts().build(), pages().build()],
            id="decisions_of_each_named_area_are_current",
        ),
        pytest.param(
            [pages().build(), amounts().build()],
            ["api", "web"],
            [amounts().build(), pages().build()],
            id="current_decisions_come_in_id_order",
        ),
    ],
)
def test_current_decisions_are_the_accepted_unsuperseded_decisions_of_the_named_areas(
    records, areas, expected
):
    assert context.current_decisions(records, areas) == expected


def refusal_of(answer):
    with pytest.raises(context.NotBeadRecords) as refused:
        context.parse_bulk_read(answer)
    return refused.value.line_number, refused.value.excerpt


@pytest.mark.parametrize(
    "answer, line_number, excerpt",
    [
        pytest.param(
            "not json", 1, "not json", id="text_that_is_not_json_is_refused_at_line_1"
        ),
        pytest.param("7", 1, "7", id="a_json_number_is_refused_as_it_stands"),
        pytest.param(
            '{"id": 5}',
            1,
            '{"id": 5}',
            id="an_object_whose_id_is_not_a_string_is_refused",
        ),
        pytest.param(
            '{"id": "rb-a"}\n"x"\n',
            2,
            '"x"',
            id="a_bad_line_after_a_record_is_line_2",
        ),
        pytest.param("x" * 500, 1, "x" * 200, id="a_500_character_line_is_cut_to_200"),
    ],
)
def test_parse_bulk_read_refuses_a_non_record_answer_and_names_the_line(
    answer, line_number, excerpt
):
    assert refusal_of(answer) == (line_number, excerpt)


@pytest.mark.parametrize(
    "keys, want",
    [
        pytest.param(["web", "api"], ["api", "web"], id="listed_areas_come_sorted"),
        pytest.param(
            ["api", "Api", "bill ing"],
            ["api"],
            id="a_badly_formed_key_is_not_a_listed_area",
        ),
    ],
)
def test_listed_areas(keys, want):
    assert context.listed_areas(a.areas_file(*keys)) == want


def test_area_keys_are_every_key_of_the_file_sorted_the_badly_formed_ones_too():
    assert context.area_keys(a.areas_file("web", "o ps", "Api", "api")) == [
        "Api",
        "api",
        "o ps",
        "web",
    ]


@pytest.mark.parametrize(
    "areas_text",
    [
        pytest.param("not json", id="text_that_is_not_json_is_not_an_areas_file"),
        pytest.param(
            '{"areas": ["api","web"]}',
            id="an_areas_value_that_is_a_list_is_not_an_areas_file",
        ),
    ],
)
def test_listed_areas_refuses_text_that_is_not_an_areas_file(areas_text):
    with pytest.raises(context.NotAreasFile):
        context.listed_areas(areas_text)


def test_a_missing_areas_file_is_refused_as_not_an_areas_file(tmp_path):
    with pytest.raises(context.NotAreasFile):
        context.read_areas_text(tmp_path / "workflow-project-areas.json")


def test_an_areas_file_that_exists_is_read_as_its_text(tmp_path):
    path = tmp_path / "workflow-project-areas.json"
    path.write_text('{"areas": {}}\n')

    assert context.read_areas_text(path) == '{"areas": {}}\n'


@pytest.mark.parametrize(
    "names, want",
    [
        pytest.param(
            ["api", "web"], "", id="areas_that_are_all_listed_are_not_refused"
        ),
        pytest.param(["api"], "", id="a_listed_area_is_not_refused"),
        pytest.param(
            ["billing"],
            "billing is not listed; valid areas: api, web\n",
            id="an_area_the_file_does_not_list_is_refused_with_the_valid_areas",
        ),
        pytest.param(
            ["api", "billing"],
            "billing is not listed; valid areas: api, web\n",
            id="only_the_unlisted_one_of_two_areas_is_named",
        ),
        pytest.param(
            ["Api"],
            "Api is not listed; valid areas: api, web\n",
            id="a_badly_formed_name_is_unlisted_and_named_as_given",
        ),
        pytest.param(
            ["bill\u2028ing"],
            "bill ing is not listed; valid areas: api, web\n",
            id="a_line_separator_in_a_name_is_printed_as_a_space",
        ),
        pytest.param(
            ["a\x07b\x85c\u2029d"],
            "a b c d is not listed; valid areas: api, web\n",
            id="control_characters_in_a_name_are_printed_as_spaces",
        ),
        pytest.param(
            ["billing", "ops"],
            "billing is not listed; valid areas: api, web\n"
            "ops is not listed; valid areas: api, web\n",
            id="each_unlisted_name_gets_its_own_line_in_the_order_given",
        ),
    ],
)
def test_unlisted_refusal_names_each_area_the_file_does_not_list(names, want):
    assert context.unlisted_refusal(names, ["api", "web"]) == want


def test_an_unreadable_areas_file_exits_2_naming_the_file_and_printing_no_decisions(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)

    with pytest.raises(SystemExit) as exited:
        context.read_areas()

    captured = capsys.readouterr()
    assert (exited.value.code, captured.out, captured.err) == (
        2,
        "",
        "script/context: cannot read .beads/workflow-project-areas.json; no decisions printed\n",
    )


def test_main_reads_the_areas_file_of_the_repo_the_script_lives_in_when_run_from_a_subdirectory(
    tmp_path, monkeypatch, capsys
):
    repo = tmp_path / "repo"
    (repo / "script").mkdir(parents=True)
    (repo / "sub").mkdir()
    (repo / ".beads").mkdir()
    (repo / ".beads" / "workflow-project-areas.json").write_text(
        a.areas_file("api", "web")
    )
    monkeypatch.setattr(context, "__file__", str(repo / "script" / "context.py"))
    monkeypatch.chdir(repo / "sub")

    with pytest.raises(SystemExit) as exited:
        context.main(["script/context", "--area", "billing"])

    captured = capsys.readouterr()
    assert (exited.value.code, captured.out, captured.err) == (
        2,
        "",
        "billing is not listed; valid areas: api, web\n",
    )
