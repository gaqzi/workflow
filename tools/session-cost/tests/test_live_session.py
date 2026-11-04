"""A live session through build_output and render: only the title line differs (solitary, pure)."""

import a
from session_cost import model, render

LIVE_SHOW = a.show().with_live(True)


def live_output():
    return model.build_output(LIVE_SHOW.build(), a.log().build(), a.models().build())


def test_a_live_session_lists_its_turn_blocks_exactly_as_a_finished_one_does():
    got = render.render(live_output())

    assert got == (
        "Whole-skill eval check for majordomo (still running)\n"
        "\n"
        "#1 Load workflow:majordomo. Goal: run the whole-skill eval\n"
        "claude-opus-5-5  in 8  out 844  cr 138,217  cw 31,138  $0.29\n"
        "\n"
        "#2 the evals are supposed to be run because of a bead\n"
        "claude-opus-5-5  in 10  out 2,093  cr 184,083  cw 4,288  $0.11\n"
    )


def test_a_live_session_reads_live_true_in_the_json_output():
    got = live_output()

    assert got == a.output().with_session(a.session().with_live(True).build()).build()
