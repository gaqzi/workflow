"""One contract suite for the Terminal port, run against every implementation.

Parametrised over FakeTerminal (runs in the fast suite) and RexTerminal
against real Rex (marked needs_rex: skipped unless REX_REVIEW_REAL_REX=1).

THE REX SIDE IS UNRUN. It is written from `rex skill show` and the CLI
help only; executing rex was not possible where it was written. The
real-rex run (wf-61gh, wf-cj8y) is where it gets its first execution and
where the JSON shapes in worlds.py and in RexTerminal are confirmed. The
fake models only what this suite checks (decision wf-hvf).

Each case shows only what differs from the default world: a session S with
an asker block P, a second block Q, and a second session T.
"""

import pytest

from rex_review.contract.worlds import REVIEW_ARGV, FakeWorld, RexWorld

REVIEW_LABEL = "review: open"


@pytest.fixture(
    params=[
        pytest.param(FakeWorld, id="fake"),
        pytest.param(RexWorld, id="rex", marks=pytest.mark.needs_rex),
    ]
)
def world(request, tmp_path):
    made = request.param(tmp_path)
    yield made
    made.close()


def found(tab):
    return None if tab is None else (tab.id, tab.label)


def open_review(world, label=REVIEW_LABEL, session=None):
    return world.terminal.open_review_tab(session or world.session, label, REVIEW_ARGV)


def test_an_opened_review_tab_is_found_by_its_label(world):
    tab_id = open_review(world)

    got = found(world.terminal.find_review_tab(world.session))

    assert got == (tab_id, REVIEW_LABEL)


def test_opening_a_review_tab_leaves_the_active_tab_alone(world):
    before = world.active_tab(world.session)

    open_review(world)

    assert world.active_tab(world.session) == before


def test_no_review_tab_is_found_when_the_session_has_none(world):
    got = found(world.terminal.find_review_tab(world.session))

    assert got is None


@pytest.mark.parametrize(
    "label",
    [
        pytest.param("review", id="a bare review"),
        pytest.param("review:open", id="a colon without the space"),
        pytest.param("Review: open", id="another case"),
        pytest.param("reviews: open", id="a longer word"),
        pytest.param("my review: open", id="the prefix not at the start"),
    ],
)
def test_a_tab_whose_label_does_not_start_with_review_colon_space_is_not_found(
    world, label
):
    open_review(world, label=label)

    got = found(world.terminal.find_review_tab(world.session))

    assert got is None


def test_a_review_tab_of_another_session_is_not_found(world):
    open_review(world, session=world.other_session)

    got = found(world.terminal.find_review_tab(world.session))

    assert got is None


def test_a_review_tab_whose_command_has_exited_is_no_longer_found(world):
    world.open_review_tab_whose_command_exits(REVIEW_LABEL)

    got = found(world.terminal.find_review_tab(world.session))

    assert got is None


def test_notes_reach_the_named_block_as_a_paste_then_enter_and_no_other_block(world):
    world.terminal.send_notes_to_asker(world.session, world.asker, "# T\nT1: cut")

    got = {
        "asker": world.received(world.asker),
        "other": world.received(world.other_block),
    }

    assert got == {"asker": "\x1b[200~# T\nT1: cut\x1b[201~\r", "other": ""}
