"""Solitary unit tests of the pure functions in script/context.

Literals in, literals out, no mocks. The wiring (bd, exit codes) is proved
in test_context_blackbox.py. parse_bulk_read is copied from script/decisions
because each script ships alone; its full table lives in
test_decisions_unit.py, so only the empty answer and the refusals are pinned here.
"""
import pytest

from project_setup.scripts import load_script

context = load_script("context")


def test_an_empty_bd_answer_holds_no_records():
    assert context.parse_bulk_read("") == []


def test_the_decisions_section_of_an_area_with_no_decisions_is_the_heading_and_how_to_read_one():
    assert context.render_decisions(["api"]) == (
        "━━ Decisions for: api\n"
        "\n"
        "Read a decision in full, with its rationale: bd show <id>\n"
    )


def refusal_of(answer):
    with pytest.raises(context.NotBeadRecords) as refused:
        context.parse_bulk_read(answer)
    return refused.value.line_number, refused.value.excerpt


@pytest.mark.parametrize(
    "answer, line_number, excerpt",
    [
        pytest.param("not json", 1, "not json", id="text_that_is_not_json_is_refused_at_line_1"),
        pytest.param("7", 1, "7", id="a_json_number_is_refused_as_it_stands"),
        pytest.param('{"id": 5}', 1, '{"id": 5}', id="an_object_whose_id_is_not_a_string_is_refused"),
        pytest.param(
            '{"id": "rb-a"}\n"x"\n', 2, '"x"',
            id="a_bad_line_after_a_record_is_line_2",
        ),
        pytest.param("x" * 500, 1, "x" * 200, id="a_500_character_line_is_cut_to_200"),
    ],
)
def test_parse_bulk_read_refuses_a_non_record_answer_and_names_the_line(answer, line_number, excerpt):
    assert refusal_of(answer) == (line_number, excerpt)
