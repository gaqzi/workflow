"""The whole page, from the period, the pile and the asks section."""

from .period import TIME_FORMAT
from .pile import render_pile


def render_page(start, end, pile, asks):
    return (
        f"# Review {start.strftime(TIME_FORMAT)} to {end.strftime(TIME_FORMAT)}\n"
        "\n"
        "## Waiting on you\n"
        "\n"
        f"{render_pile(pile)}"
        "\n"
        f"{asks}"
        "\n"
        "## Your decisions\n"
        "\n"
        "Nothing to decide.\n"
    )
