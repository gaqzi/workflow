"""render.py: the text view from the output model (solitary, pure)."""

from itertools import takewhile

import a
from session_cost import render

BEAD_HEADER = "#2 the evals are supposed to be run because of a bead"


def block(text, header):
    lines = text.split("\n")
    return list(takewhile(bool, lines[lines.index(header) :]))


def test_render_prints_the_title_then_a_block_per_turn():
    got = render.render(a.output().build())

    assert got == (
        "Whole-skill eval check for majordomo\n"
        "\n"
        "#1 Load workflow:majordomo. Goal: run the whole-skill eval\n"
        "claude-opus-5-5  in 8  out 844  cr 138,217  cw 31,138  $0.29\n"
        "\n"
        f"{BEAD_HEADER}\n"
        "claude-opus-5-5  in 10  out 2,093  cr 184,083  cw 4,288  $0.11\n"
    )


def test_the_first_line_is_the_session_title():
    got = render.render(a.output().build()).split("\n")[0]

    assert got == "Whole-skill eval check for majordomo"


def test_a_live_session_has_still_running_after_its_title():
    output = a.output().with_session(a.session().with_live(True).build())

    got = render.render(output.build()).split("\n")[0]

    assert got == "Whole-skill eval check for majordomo (still running)"


def test_a_turn_block_has_a_line_per_model_with_its_tokens():
    got = block(render.render(a.output().build()), BEAD_HEADER)

    assert got == [
        BEAD_HEADER,
        "claude-opus-5-5  in 10  out 2,093  cr 184,083  cw 4,288  $0.11",
    ]


def test_a_headline_is_cut_to_60_characters():
    headline = "x" * 59 + "y" * 11
    output = a.output().with_turns([a.turn().with_headline(headline).build()])

    got = render.render(output.build()).split("\n")[2]

    assert got == "#1 " + "x" * 59 + "y"


def test_numbers_above_a_thousand_have_separators():
    tokens = a.tokens().with_output(1234567)
    output = a.output().with_turns([a.turn().with_tokens(tokens.build()).build()])

    got = render.render(output.build()).split("\n")[3]

    assert got == "claude-opus-5-5  in 8  out 1,234,567  cr 138,217  cw 31,138  $0.29"
