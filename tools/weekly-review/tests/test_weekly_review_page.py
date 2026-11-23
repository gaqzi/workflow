"""Solitary units: page.render_page, the whole page from a period, a pile and four section texts.

Pure. Headings are `#` for the title, `##` for sections (a blank line after),
`###` for the two lists in the waiting pile (the lines directly under). The
asks, accepted, loaded-texts and decisions sections come in as text (each with
its own heading, ending in a newline), in that order after the waiting section,
with one blank line between sections. The file ends with one newline, and
"## Your decisions" is the last section.
"""

import wr
from weekly_review.page import render_page

START = wr.utc(2026, 11, 16, 7, 0)
ASKS = "## Asks\n\nthe asks table\n"
ACCEPTED = "## Accepted every time\n\nthe accepted asks\n"
LOADED = "## Loaded texts\n\nthe loaded texts\n"
DECISIONS = "## Your decisions\n\nNothing to decide.\n"


def test_the_default_pile_makes_the_whole_page():
    got = render_page(START, wr.NOW, wr.pile(), ASKS, ACCEPTED, LOADED, DECISIONS)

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
        "## Accepted every time\n"
        "\n"
        "the accepted asks\n"
        "\n"
        "## Loaded texts\n"
        "\n"
        "the loaded texts\n"
        "\n"
        "## Your decisions\n"
        "\n"
        "Nothing to decide.\n"
    )


def test_an_empty_pile_makes_a_page_whose_lists_read_none():
    got = render_page(
        START,
        wr.NOW,
        wr.pile(feedback=[], awaiting_use=[]),
        ASKS,
        ACCEPTED,
        LOADED,
        DECISIONS,
    )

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
        "## Accepted every time\n"
        "\n"
        "the accepted asks\n"
        "\n"
        "## Loaded texts\n"
        "\n"
        "the loaded texts\n"
        "\n"
        "## Your decisions\n"
        "\n"
        "Nothing to decide.\n"
    )


def test_the_heading_names_the_period_by_its_start_and_end():
    got = render_page(
        wr.utc(2026, 11, 9),
        wr.utc(2026, 11, 16),
        wr.pile(),
        ASKS,
        ACCEPTED,
        LOADED,
        DECISIONS,
    )

    assert got.splitlines()[0] == "# Review 2026-11-09T0000Z to 2026-11-16T0000Z"


def test_the_sections_follow_waiting_asks_accepted_loaded_and_decisions():
    got = render_page(START, wr.NOW, wr.pile(), ASKS, ACCEPTED, LOADED, DECISIONS)

    assert [line for line in got.splitlines() if line.startswith("## ")] == [
        "## Waiting on you",
        "## Asks",
        "## Accepted every time",
        "## Loaded texts",
        "## Your decisions",
    ]


def test_the_decisions_section_is_placed_as_given_after_the_loaded_texts():
    got = render_page(
        START,
        wr.NOW,
        wr.pile(),
        ASKS,
        ACCEPTED,
        LOADED,
        "## Your decisions\n\n1 proposal\n",
    )

    assert got.endswith("the loaded texts\n\n## Your decisions\n\n1 proposal\n")
