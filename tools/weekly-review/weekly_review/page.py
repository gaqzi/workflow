"""The whole page, from the period and the pile."""

from .period import TIME_FORMAT
from .pile import render_pile


def render_page(start, end, pile):
    return (
        f"# Review {start.strftime(TIME_FORMAT)} to {end.strftime(TIME_FORMAT)}\n"
        "\n"
        "## Waiting on you\n"
        "\n"
        f"{render_pile(pile)}"
        "\n"
        "## Your decisions\n"
        "\n"
        "Nothing to decide.\n"
    )
