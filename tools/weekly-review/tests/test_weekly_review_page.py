"""Solitary units: page.render_page, the whole page from a period, a pile and the asks section.

Pure. Headings are `#` for the title, `##` for sections (a blank line after),
`###` for the two lists in the waiting pile (the lines directly under). The
asks section comes in as text, between the waiting section and
"## Your decisions", with one blank line on each side. The file ends with one
newline, and "## Your decisions" is the last section.
"""

import wr
from weekly_review.page import render_page

START = wr.utc(2026, 11, 16, 7, 0)
ASKS = "## Asks\n\nthe asks table\n"


def test_the_default_pile_makes_the_whole_page():
    got = render_page(START, wr.NOW, wr.pile(), ASKS)

    assert got == (
        "# Review 2026-11-16T0700Z to 2026-11-23T0700Z\n"
        "\n"
        "## Waiting on you\n"
        "\n"
        "### Feedback to triage\n"
        'majordomo: 1 (oldest wf-a1 "Ask fewer", 2026-11-02)\n'
        "\n"
        "### Awaiting use\n"
        'awaiting use: wf-b1 "Commit freely", 20 days since updated\n'
        "\n"
        "## Asks\n"
        "\n"
        "the asks table\n"
        "\n"
        "## Your decisions\n"
        "\n"
        "Nothing to decide.\n"
    )


def test_an_empty_pile_makes_a_page_whose_lists_read_none():
    got = render_page(START, wr.NOW, wr.pile(feedback=[], awaiting_use=[]), ASKS)

    assert got == (
        "# Review 2026-11-16T0700Z to 2026-11-23T0700Z\n"
        "\n"
        "## Waiting on you\n"
        "\n"
        "### Feedback to triage\n"
        "none\n"
        "\n"
        "### Awaiting use\n"
        "none\n"
        "\n"
        "## Asks\n"
        "\n"
        "the asks table\n"
        "\n"
        "## Your decisions\n"
        "\n"
        "Nothing to decide.\n"
    )


def test_the_heading_names_the_period_by_its_start_and_end():
    got = render_page(wr.utc(2026, 11, 9), wr.utc(2026, 11, 16), wr.pile(), ASKS)

    assert got.splitlines()[0] == "# Review 2026-11-09T0000Z to 2026-11-16T0000Z"
