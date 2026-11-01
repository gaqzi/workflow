"""Solitary unit tests of the bead half of script/context.

Literals in, literals out, no mocks. render_bead turns a bead record into
its heading line, labels and the text fields; bead_by_id and
listed_areas_of choose the bead and which of its labels may select
decisions; bead_context joins the bead to the current decisions of its
listed areas, or is None for an id the export does not hold;
no_bead_message words the refusal for that id on one line. Records are
shaped as bd export writes them: a bead with no labels has no "labels"
key and an empty text field is absent. The wiring (bd, exit codes) is
proved in test_context_blackbox.py.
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
def test_listed_areas_of_are_the_area_names_of_the_bead_that_the_areas_file_lists(labels, want):
    assert context.listed_areas_of(a.bead().with_labels(*labels).build(), LISTED) == want


def test_the_context_of_a_bead_with_two_areas_is_the_bead_then_the_decisions_of_both():
    bead = a.bead().with_labels("area:web", "area:api").build()

    assert context.bead_context([bead, amounts().build(), pages().build()], "rb-b1", LISTED) == (
        "rb-b1 [OPEN] Export one order\n"
        "Labels: area:web, area:api\n"
        "\n"
        "DESCRIPTION\n"
        "  Write one order as JSON.\n"
        "\n"
        "━━ Dependencies\n"
        "\n"
        "(none)\n"
        "\n"
        "━━ Decisions for: api web\n"
        "\n"
        "rb-d1  Amounts are stored in cents\n"
        "rb-d3  Pages render on the server\n"
        "\n"
        "Read a decision in full, with its rationale: bd show <id>\n"
    )


def test_the_context_of_a_bead_with_a_query_shaped_label_is_the_bead_and_an_empty_decisions_section():
    bead = a.bead().with_labels("area:api)OR(label=area:web").build()

    assert context.bead_context([bead, amounts().build(), pages().build()], "rb-b1", LISTED) == (
        "rb-b1 [OPEN] Export one order\n"
        "Labels: area:api)OR(label=area:web\n"
        "\n"
        "DESCRIPTION\n"
        "  Write one order as JSON.\n"
        "\n"
        "━━ Dependencies\n"
        "\n"
        "(none)\n"
        "\n"
        "━━ Decisions for: \n"
        "\n"
        "Read a decision in full, with its rationale: bd show <id>\n"
    )


def test_the_context_of_a_bead_with_no_labels_is_the_bead_and_an_empty_decisions_section():
    bead = a.bead().with_labels().build()

    assert context.bead_context([bead, amounts().build()], "rb-b1", LISTED) == (
        "rb-b1 [OPEN] Export one order\n"
        "\n"
        "DESCRIPTION\n"
        "  Write one order as JSON.\n"
        "\n"
        "━━ Dependencies\n"
        "\n"
        "(none)\n"
        "\n"
        "━━ Decisions for: \n"
        "\n"
        "Read a decision in full, with its rationale: bd show <id>\n"
    )


@pytest.mark.parametrize(
    "listed, labels, want_decisions",
    [
        pytest.param(
            ["web"], ["area:api", "area:web"],
            "━━ Decisions for: web\n"
            "\n"
            "rb-d3  Pages render on the server\n"
            "\n",
            id="an_area_the_file_does_not_list_selects_no_decision_and_is_not_in_the_heading",
        ),
        pytest.param(
            ["web"], ["area:api"],
            "━━ Decisions for: \n"
            "\n",
            id="a_bead_whose_areas_are_all_unlisted_falls_back_to_no_area_not_to_the_listed_ones",
        ),
        pytest.param(
            [], ["area:api", "area:web"],
            "━━ Decisions for: \n"
            "\n",
            id="a_file_that_lists_no_area_selects_no_decision",
        ),
    ],
)
def test_only_the_areas_the_file_lists_select_decisions_for_a_bead(listed, labels, want_decisions):
    bead = a.bead().with_labels(*labels).build()
    records = [bead, amounts().build(), pages().build()]

    assert context.bead_context(records, "rb-b1", listed) == (
        context.render_bead(bead)
        + "\n━━ Dependencies\n\n(none)\n"
        + "\n"
        + want_decisions
        + "Read a decision in full, with its rationale: bd show <id>\n"
    )


def test_the_context_of_an_id_the_export_does_not_hold_is_none():
    assert context.bead_context([a.bead().build(), amounts().build()], "wf-zzz", LISTED) is None


@pytest.mark.parametrize(
    "bead_id, want",
    [
        pytest.param("wf-zzz", "script/context: no bead wf-zzz\n", id="a_plain_id_is_named_as_it_is"),
        pytest.param(
            "wf-zzz\nforged", "script/context: no bead wf-zzz forged\n",
            id="a_newline_in_the_id_becomes_a_space_so_the_message_stays_one_line",
        ),
        pytest.param(
            "wf-zzz\u2028forged", "script/context: no bead wf-zzz forged\n",
            id="a_unicode_line_separator_in_the_id_becomes_a_space",
        ),
        pytest.param(
            "wf-zzz\x1b[31m", "script/context: no bead wf-zzz [31m\n",
            id="an_escape_character_in_the_id_becomes_a_space",
        ),
    ],
)
def test_no_bead_message_names_the_id_on_one_line(bead_id, want):
    assert context.no_bead_message(bead_id) == want
