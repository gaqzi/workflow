"""Solitary unit tests of the pure functions in script/context.

Literals in, literals out, no mocks. The wiring (bd, exit codes) is proved
in test_context_blackbox.py. parse_bulk_read is copied from script/decisions
because each script ships alone; its full table lives in
test_decisions_unit.py, so only the empty answer is pinned here.
"""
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
