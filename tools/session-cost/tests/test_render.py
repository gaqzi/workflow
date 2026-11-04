"""render.py: the text view from the output model (solitary, pure)."""

from itertools import takewhile

import a
import pytest
from session_cost import render

FIRST_HEADER = "#1 Load workflow:majordomo. Goal: run the whole-skill eval"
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


def tokens_of(model, output):
    return {model: a.tokens().zero().with_output(output).build()}


def implementer_with_tester():
    subtree = {**tokens_of(a.MODEL, 4000), **tokens_of(a.SONNET, 900)}
    return (
        a.agent()
        .with_subtree(subtree)
        .with_subtree_cost_by_model({a.MODEL: 1.5, a.SONNET: 0.2})
        .with_children([a.agent().test_writer().build()])
        .build()
    )


def turn_six():
    total = {**tokens_of(a.MODEL, 10222), **tokens_of(a.SONNET, 900)}
    return (
        a.turn()
        .with_seq(6)
        .with_headline("1: yes, this is fair")
        .with_total(total)
        .with_total_cost_by_model({a.MODEL: 1.83, a.SONNET: 0.2})
        .with_agents([implementer_with_tester()])
        .build()
    )


def turn_six_text():
    return render.render(a.output().with_turns([turn_six()]).build())


def test_a_turn_with_agents_lists_them_depth_first_under_its_model_lines():
    got = turn_six_text()

    assert got == (
        "Whole-skill eval check for majordomo\n"
        "\n"
        "#6 1: yes, this is fair\n"
        "claude-opus-5-5  in 0  out 10,222  cr 0  cw 0  $1.83\n"
        "claude-sonnet-5-5  in 0  out 900  cr 0  cw 0  $0.20\n"
        "  workflow:implementer Implement zg-bam.15\n"
        "    claude-opus-5-5  in 0  out 4,000  cr 0  cw 0  $1.50\n"
        "    claude-sonnet-5-5  in 0  out 900  cr 0  cw 0  $0.20\n"
        "    workflow:test-writer Write tests zg-bam.15\n"
        "      claude-sonnet-5-5  in 0  out 900  cr 0  cw 0  $0.20\n"
    )


@pytest.mark.parametrize(
    ("index", "indent"),
    [
        pytest.param(5, 2, id="a_depth_1_label_has_2_spaces"),
        pytest.param(6, 4, id="a_depth_1_model_line_has_4_spaces"),
        pytest.param(8, 4, id="a_depth_2_label_has_4_spaces"),
        pytest.param(9, 6, id="a_depth_2_model_line_has_6_spaces"),
    ],
)
def test_an_agent_line_is_indented_by_its_depth(index, indent):
    line = turn_six_text().split("\n")[index]

    assert len(line) - len(line.lstrip(" ")) == indent


def test_a_turn_model_line_takes_its_cost_from_the_per_model_map_not_the_turn_total():
    turn = a.turn().with_total_cost_usd(9.99).with_total_cost_by_model({a.MODEL: 0.29})

    got = block(
        render.render(a.output().with_turns([turn.build()]).build()), FIRST_HEADER
    )

    assert got[1] == "claude-opus-5-5  in 8  out 844  cr 138,217  cw 31,138  $0.29"


def test_an_agent_model_line_takes_its_cost_from_the_subtree_per_model_map():
    agent = (
        a.agent().with_subtree_cost_usd(9.99).with_subtree_cost_by_model({a.MODEL: 1.5})
    )
    turn = a.turn().with_agents([agent.build()])

    got = render.render(a.output().with_turns([turn.build()]).build()).split("\n")[5]

    assert got == "    claude-opus-5-5  in 0  out 4,000  cr 0  cw 0  $1.50"


def test_a_turn_total_over_two_models_has_a_line_per_model_with_that_models_cost():
    total = {**tokens_of(a.MODEL, 10222), **tokens_of(a.SONNET, 900)}
    turn = (
        a.turn()
        .with_total(total)
        .with_total_cost_by_model({a.MODEL: 1.83, a.SONNET: 0.2})
    )

    got = block(
        render.render(a.output().with_turns([turn.build()]).build()), FIRST_HEADER
    )

    assert got[1:] == [
        "claude-opus-5-5  in 0  out 10,222  cr 0  cw 0  $1.83",
        "claude-sonnet-5-5  in 0  out 900  cr 0  cw 0  $0.20",
    ]


def one_turn_with_unlogged(unlogged, cost):
    return (
        a.output()
        .with_turns([a.turn().build()])
        .with_unlogged(unlogged)
        .with_unlogged_cost_usd(cost)
        .build()
    )


def test_unlogged_tokens_follow_the_last_turn_after_a_blank_line_with_their_cost():
    output = one_turn_with_unlogged(tokens_of(a.MODEL, 500), 9.86)

    got = render.render(output)

    assert got == (
        "Whole-skill eval check for majordomo\n"
        "\n"
        "#1 Load workflow:majordomo. Goal: run the whole-skill eval\n"
        "claude-opus-5-5  in 8  out 844  cr 138,217  cw 31,138  $0.29\n"
        "\n"
        "unlogged  $9.86\n"
        "  claude-opus-5-5  in 0  out 500  cr 0  cw 0\n"
    )


def test_unlogged_has_a_line_per_model_without_a_cost():
    unlogged = {**tokens_of(a.MODEL, 500), **tokens_of(a.SONNET, 1234)}

    got = render.render(one_turn_with_unlogged(unlogged, 9.86)).split("\n")[5:]

    assert got == [
        "unlogged  $9.86",
        "  claude-opus-5-5  in 0  out 500  cr 0  cw 0",
        "  claude-sonnet-5-5  in 0  out 1,234  cr 0  cw 0",
        "",
    ]


def test_the_unlogged_cost_has_thousands_separators_and_two_decimals():
    got = render.render(one_turn_with_unlogged(tokens_of(a.MODEL, 500), 1234.5))

    assert "\nunlogged  $1,234.50\n" in got


def test_a_negative_unlogged_gap_is_shown_as_is():
    got = render.render(one_turn_with_unlogged(tokens_of(a.MODEL, -200), 9.86))

    assert got.split("\n")[6] == "  claude-opus-5-5  in 0  out -200  cr 0  cw 0"


def test_no_unlogged_block_when_unlogged_is_empty_even_with_a_nonzero_cost():
    got = render.render(one_turn_with_unlogged({}, 0.25))

    assert got == (
        "Whole-skill eval check for majordomo\n"
        "\n"
        "#1 Load workflow:majordomo. Goal: run the whole-skill eval\n"
        "claude-opus-5-5  in 8  out 844  cr 138,217  cw 31,138  $0.29\n"
    )


CONTROL_CHARACTERS = [
    pytest.param(
        "evil\x1b]0;pwned\x07title", "evil ]0;pwned title", id="escape_and_bell"
    ),
    pytest.param("a\nb\rc", "a b c", id="newline_and_carriage_return"),
    pytest.param("a\tb\x00c", "a b c", id="tab_and_nul"),
    pytest.param("a\x7fb", "a b", id="delete"),
    pytest.param("a\x80b\x9bc\x9fd", "a b c d", id="c1_range_ends_and_csi"),
    pytest.param("a\x1b\x1bb", "a  b", id="each_control_character_becomes_one_space"),
]


@pytest.mark.parametrize(("raw", "want"), CONTROL_CHARACTERS)
def test_control_characters_in_the_session_title_are_each_replaced_by_a_space(
    raw, want
):
    output = a.output().with_session(a.session().with_title(raw).build())

    got = render.render(output.build())

    assert got.split("\n")[0] == want


@pytest.mark.parametrize(("raw", "want"), CONTROL_CHARACTERS)
def test_control_characters_in_a_turn_headline_are_each_replaced_by_a_space(raw, want):
    output = a.output().with_turns([a.turn().with_headline(raw).build()])

    got = render.render(output.build())

    assert got.split("\n")[2:3] == ["#1 " + want]


@pytest.mark.parametrize(("raw", "want"), CONTROL_CHARACTERS)
def test_control_characters_in_an_agent_label_are_each_replaced_by_a_space(raw, want):
    turn = a.turn().with_agents([a.agent().with_label(raw).build()])

    got = render.render(a.output().with_turns([turn.build()]).build())

    assert got.split("\n")[4:5] == ["  " + want]


@pytest.mark.parametrize(("raw", "want"), CONTROL_CHARACTERS)
def test_control_characters_in_a_nested_agent_label_are_each_replaced_by_a_space(
    raw, want
):
    child = a.agent().with_label(raw).build()
    turn = a.turn().with_agents([a.agent().with_children([child]).build()])

    got = render.render(a.output().with_turns([turn.build()]).build())

    assert got.split("\n")[6:7] == ["    " + want]


def test_a_headline_is_sanitized_before_it_is_cut_to_60_characters():
    headline = "x" * 59 + "\n" + "y" * 10
    output = a.output().with_turns([a.turn().with_headline(headline).build()])

    got = render.render(output.build()).split("\n")[2]

    assert got == "#1 " + "x" * 59 + " "
