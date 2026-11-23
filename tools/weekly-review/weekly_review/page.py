"""The whole page, from the period, the pile and the section texts."""

from .period import TIME_FORMAT
from .pile import render_pile


def render_page(start, end, pile, asks, accepted, loaded, decisions):
    return (
        f"# Review {start.strftime(TIME_FORMAT)} to {end.strftime(TIME_FORMAT)}\n"
        "\n"
        "## Waiting on you\n"
        "\n"
        f"{render_pile(pile)}"
        "\n"
        f"{asks}"
        "\n"
        f"{accepted}"
        "\n"
        f"{loaded}"
        "\n"
        f"{decisions}"
    )
