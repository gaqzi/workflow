"""Solitary unit tests of the bead half of script/context.

Literals in, literals out, no mocks. render_bead turns a bead record into
its heading line, labels and the text fields; bead_by_id and
listed_area_labels choose the bead and which of its labels may select
decisions; render_context joins the bead to the decisions of its areas.
The wiring (bd, exit codes) is proved in test_context_blackbox.py.
"""
import pytest

from project_setup import a
from project_setup.scripts import load_script

context = load_script("context")

LISTED = ["api", "web"]


def amounts():
    return a.decision().with_id("rb-d1").with_title("Amounts are stored in cents").accepted()


def pages():
    return (
        a.decision().with_id("rb-d3").with_title("Pages render on the server")
        .with_labels("area:web").accepted()
    )


def context_of(record, records):
    areas = context.listed_area_labels(record, LISTED)
    return context.render_context(record, areas, context.current_decisions(records, areas))


def test_a_bead_with_a_description_is_its_heading_line_its_labels_and_the_description():
    assert context.render_bead(a.bead().build()) == (
        "rb-b1 [OPEN] Export one order\n"
        "Labels: area:api\n"
        "\n"
        "DESCRIPTION\n"
        "  Write one order as JSON.\n"
    )


@pytest.mark.parametrize(
    "record, want",
    [
        pytest.param(
            a.bead().with_design("Use a stream.").with_acceptance_criteria("One file per order.")
            .with_notes("Ask billing.").build(),
            "rb-b1 [OPEN] Export one order\n"
            "Labels: area:api\n"
            "\n"
            "DESCRIPTION\n"
            "  Write one order as JSON.\n"
            "\n"
            "DESIGN\n"
            "  Use a stream.\n"
            "\n"
            "ACCEPTANCE CRITERIA\n"
            "  One file per order.\n"
            "\n"
            "NOTES\n"
            "  Ask billing.\n",
            id="all_four_text_fields_print_in_order_each_under_its_heading",
        ),
        pytest.param(
            a.bead().with_design("").build(),
            "rb-b1 [OPEN] Export one order\n"
            "Labels: area:api\n"
            "\n"
            "DESCRIPTION\n"
            "  Write one order as JSON.\n",
            id="an_empty_design_prints_no_heading",
        ),
        pytest.param(
            a.bead().with_description("").with_notes("Ask billing.").build(),
            "rb-b1 [OPEN] Export one order\n"
            "Labels: area:api\n"
            "\n"
            "NOTES\n"
            "  Ask billing.\n",
            id="an_empty_description_prints_no_heading_and_the_next_field_still_prints",
        ),
        pytest.param(
            a.bead().with_description("Line one.\nLine two.").build(),
            "rb-b1 [OPEN] Export one order\n"
            "Labels: area:api\n"
            "\n"
            "DESCRIPTION\n"
            "  Line one.\n"
            "  Line two.\n",
            id="every_line_of_a_multi_line_field_is_indented_two_spaces",
        ),
    ],
)
def test_render_bead_prints_each_non_empty_text_field_under_its_heading(record, want):
    assert context.render_bead(record) == want


def test_a_bead_with_no_labels_prints_no_labels_line():
    assert context.render_bead(a.bead().with_labels().build()) == (
        "rb-b1 [OPEN] Export one order\n"
        "\n"
        "DESCRIPTION\n"
        "  Write one order as JSON.\n"
    )


def test_a_bead_with_two_labels_prints_them_comma_separated_on_one_line():
    assert context.render_bead(a.bead().with_labels("area:api", "urgent").build()) == (
        "rb-b1 [OPEN] Export one order\n"
        "Labels: area:api, urgent\n"
        "\n"
        "DESCRIPTION\n"
        "  Write one order as JSON.\n"
    )


def test_an_in_progress_bead_prints_its_status_upper_case_with_the_underscore():
    assert context.render_bead(a.bead().with_status("in_progress").build()).splitlines()[0] == (
        "rb-b1 [IN_PROGRESS] Export one order"
    )


def test_bead_by_id_finds_the_record_with_that_id():
    records = [a.bead().with_id("rb-b1").build(), a.bead().with_id("rb-b2").build()]

    assert context.bead_by_id(records, "rb-b2") == a.bead().with_id("rb-b2").build()


def test_bead_by_id_finds_no_record_for_an_id_the_export_does_not_hold():
    assert context.bead_by_id([a.bead().with_id("rb-b1").build()], "wf-zzz") is None


@pytest.mark.parametrize(
    "labels, want",
    [
        pytest.param(["area:web", "area:api"], ["api", "web"], id="listed_areas_of_the_bead_come_sorted"),
        pytest.param(
            ["area:api)OR(label=area:web"], [],
            id="a_label_shaped_like_a_query_names_no_listed_area",
        ),
        pytest.param([], [], id="a_bead_with_no_labels_has_no_areas"),
        pytest.param(["area:billing"], [], id="an_area_the_file_does_not_list_is_left_out"),
        pytest.param(["urgent", "area:api"], ["api"], id="labels_that_are_not_area_labels_are_ignored"),
    ],
)
def test_listed_area_labels_are_the_area_names_of_the_bead_that_the_areas_file_lists(labels, want):
    assert context.listed_area_labels(a.bead().with_labels(*labels).build(), LISTED) == want


def test_the_context_of_a_bead_with_two_areas_is_the_bead_then_the_decisions_of_both():
    bead = a.bead().with_labels("area:api", "area:web").build()

    assert context_of(bead, [amounts().build(), pages().build()]) == (
        "rb-b1 [OPEN] Export one order\n"
        "Labels: area:api, area:web\n"
        "\n"
        "DESCRIPTION\n"
        "  Write one order as JSON.\n"
        "\n"
        "━━ Decisions for: api web\n"
        "\n"
        "rb-d1  Amounts are stored in cents\n"
        "rb-d3  Pages render on the server\n"
        "\n"
        "Read a decision in full, with its rationale: bd show <id>\n"
    )


def test_the_context_of_a_bead_with_a_query_shaped_label_starts_with_the_bead_title():
    bead = a.bead().with_labels("area:api)OR(label=area:web").build()

    assert context_of(bead, [amounts().build(), pages().build()]).splitlines()[0] == (
        "rb-b1 [OPEN] Export one order"
    )


def test_the_context_of_a_bead_with_a_query_shaped_label_lists_no_decision():
    bead = a.bead().with_labels("area:api)OR(label=area:web").build()
    got = context_of(bead, [amounts().build(), pages().build()])

    assert [line for line in got.splitlines() if line.startswith("rb-d")] == []


def test_the_context_of_a_bead_with_no_labels_still_starts_with_the_bead_title():
    got = context_of(a.bead().with_labels().build(), [amounts().build()])

    assert got.splitlines()[0] == "rb-b1 [OPEN] Export one order"
