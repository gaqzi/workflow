"""One contract suite for the Terminal port, run against every implementation.

Parametrised over FakeTerminal (runs in the fast suite) and RexTerminal
against real Rex (marked needs_rex: skipped unless REX_REVIEW_REAL_REX=1).

The Rex side ran once against real Rex, at feature head 374218b: 11 passed
(the cases of wf-dylq.1). The cases added since, for RexTerminal methods and
rex commands that run did not exercise, are still UNRUN; the module docstring
of worlds.py lists both. The fake models only what this suite checks
(decision wf-hvf).

Remote Control off cases run against real Rex only when the runner turned
Remote Control off by hand and set REX_REVIEW_REMOTE_CONTROL_OFF=1; every
show_pane case that needs it on skips then. Run that pass with:
REX_REVIEW_REAL_REX=1 REX_REVIEW_REMOTE_CONTROL_OFF=1 script/test
--include=rex_review -k "remote_control". Real-rex runs with it on omit the
second variable.

Each case shows only what differs from the default world: a session S with
an asker block P, a second block Q, and a second session T. The sessions
have names, as `rex ls` shows them.
"""

from contextlib import suppress

import pytest

from rex_review.contract.worlds import REVIEW_ARGV, FakeWorld, RexWorld
from rex_review.scripts import load_helper

REVIEW_LABEL = "review: proj (1)"
PROJECT = "proj"
THREAD = "wf-X: Rex review"
BLOCKED_RECORD = {
    "state": "blocked",
    "kind": "question",
    "app": "rex-review",
    "id": "review",
    "msg": THREAD,
}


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
    return None if tab is None else (tab.id, tab.label, tab.session)


def open_review(world, label=REVIEW_LABEL, session=None):
    return world.terminal.open_review_tab(session or world.session, label, REVIEW_ARGV)


def test_an_opened_review_tab_is_found_by_its_project_with_its_session(world):
    tab_id = open_review(world)

    got = found(world.terminal.find_review_tab(PROJECT))

    assert got == (tab_id, REVIEW_LABEL, world.session)


def test_opening_a_review_tab_leaves_the_active_tab_alone(world):
    before = world.active_tab(world.session)

    open_review(world)

    assert world.active_tab(world.session) == before


def test_no_review_tab_is_found_when_no_session_has_one(world):
    got = found(world.terminal.find_review_tab(PROJECT))

    assert got is None


def test_a_review_tab_of_another_session_is_found_with_that_session(world):
    tab_id = open_review(world, session=world.other_session)

    got = found(world.terminal.find_review_tab(PROJECT))

    assert got == (tab_id, REVIEW_LABEL, world.other_session)


@pytest.mark.parametrize(
    "label",
    [
        pytest.param("review", id="a bare review"),
        pytest.param("review:proj (1)", id="a colon without the space"),
        pytest.param("Review: proj (1)", id="another case"),
        pytest.param("reviews: proj (1)", id="a longer word"),
        pytest.param("my review: proj (1)", id="the prefix not at the start"),
        pytest.param("review: other (1)", id="another project"),
        pytest.param("review: proj", id="no count"),
        pytest.param("review: proj-bar (1)", id="a project whose name starts with it"),
    ],
)
def test_a_tab_whose_label_does_not_start_with_review_project_paren_is_not_found(
    world, label
):
    open_review(world, label=label)

    got = found(world.terminal.find_review_tab(PROJECT))

    assert got is None


def test_a_review_tab_is_found_by_a_project_that_is_a_prefix_of_another_projects_name(
    world,
):
    open_review(world, label="review: proj-bar (1)")
    tab_id = open_review(world, label="review: proj (2) from build")

    got = found(world.terminal.find_review_tab(PROJECT))

    assert got == (tab_id, "review: proj (2) from build", world.session)


def test_the_longer_named_projects_tab_is_found_by_its_own_name(world):
    open_review(world, label="review: proj (1)")
    tab_id = open_review(world, label="review: proj-bar (1)")

    got = found(world.terminal.find_review_tab("proj-bar"))

    assert got == (tab_id, "review: proj-bar (1)", world.session)


def test_a_known_session_has_the_name_rex_ls_shows(world):
    got = {
        "session": world.terminal.session_name(world.session),
        "other": world.terminal.session_name(world.other_session),
    }

    assert got == {"session": world.session_title, "other": world.other_session_title}


def test_asking_the_name_of_an_unknown_session_fails_with_a_terminal_error(world):
    with pytest.raises(load_helper().TerminalError):
        world.terminal.session_name(world.unknown_session)


def test_a_review_tab_whose_command_has_exited_is_no_longer_found(world):
    world.open_review_tab_whose_command_exits(REVIEW_LABEL)

    got = found(world.terminal.find_review_tab(PROJECT))

    assert got is None


def test_notes_reach_the_named_block_as_a_paste_then_enter_and_no_other_block(world):
    world.terminal.send_notes_to_asker(world.session, world.asker, "# T\nT1: cut")

    got = {
        "asker": world.received(world.asker),
        "other": world.received(world.other_block),
    }

    assert got == {"asker": "\x1b[200~# T\nT1: cut\x1b[201~\r", "other": ""}


def test_sending_notes_to_a_closed_block_fails_with_a_terminal_error(world):
    world.close_block(world.asker)

    with pytest.raises(load_helper().TerminalError):
        world.terminal.send_notes_to_asker(world.session, world.asker, "# T\nT1: cut")


def test_a_failed_send_to_a_closed_block_leaves_every_block_without_notes(world):
    world.close_block(world.asker)

    with suppress(load_helper().TerminalError):
        world.terminal.send_notes_to_asker(world.session, world.asker, "# T\nT1: cut")
    got = {
        "other": world.received(world.other_block),
        "asker": world.received(world.asker),
    }

    assert got == {"other": "", "asker": ""}


def test_a_new_review_tab_is_placed_right_after_the_askers_tab(world):
    tab_id = open_review(world)

    world.terminal.place_tab_after_asker(world.session, world.asker, tab_id)

    assert world.tab_order() == ["Terminal", "W2", REVIEW_LABEL, "W3"]


@pytest.mark.parametrize(
    "first_placed_after",
    [
        pytest.param("asker", id="already_right_after_the_asker"),
        pytest.param("other_block", id="after_the_tab_of_another_pane"),
    ],
)
def test_placing_a_review_tab_that_is_already_placed_ends_right_after_the_asker(
    world, first_placed_after
):
    tab_id = open_review(world)
    world.terminal.place_tab_after_asker(
        world.session, getattr(world, first_placed_after), tab_id
    )

    world.terminal.place_tab_after_asker(world.session, world.asker, tab_id)

    assert world.tab_order() == ["Terminal", "W2", REVIEW_LABEL, "W3"]


def test_placing_after_an_unknown_block_fails_with_a_terminal_error(world):
    tab_id = open_review(world)

    with pytest.raises(load_helper().TerminalError):
        world.terminal.place_tab_after_asker(world.session, world.unknown_block, tab_id)


def test_a_failed_placement_leaves_the_tab_order_unchanged(world):
    tab_id = open_review(world)

    with suppress(load_helper().TerminalError):
        world.terminal.place_tab_after_asker(world.session, world.unknown_block, tab_id)

    assert world.tab_order() == ["Terminal", "W2", "W3", REVIEW_LABEL]


def test_placing_after_a_closed_block_fails_with_a_terminal_error(world):
    tab_id = open_review(world)
    world.close_block(world.asker)

    with pytest.raises(load_helper().TerminalError):
        world.terminal.place_tab_after_asker(world.session, world.asker, tab_id)


def test_a_failed_placement_after_a_closed_block_leaves_the_tab_order_unchanged(world):
    tab_id = open_review(world)
    world.close_block(world.asker)
    before = world.tab_order()

    with suppress(load_helper().TerminalError):
        world.terminal.place_tab_after_asker(world.session, world.asker, tab_id)

    assert world.tab_order() == before


def test_a_relabeled_review_tab_is_found_under_its_new_label_with_the_same_id(world):
    tab_id = open_review(world)

    world.terminal.label_tab(world.session, tab_id, "review: proj (2)")

    assert found(world.terminal.find_review_tab(PROJECT)) == (
        tab_id,
        "review: proj (2)",
        world.session,
    )


def test_labeling_a_tab_that_does_not_exist_fails_with_a_terminal_error(world):
    with pytest.raises(load_helper().TerminalError):
        world.terminal.label_tab(world.session, world.unknown_tab, "review: proj (2)")


def test_a_failed_labeling_leaves_the_tab_labels_unchanged(world):
    open_review(world)

    with suppress(load_helper().TerminalError):
        world.terminal.label_tab(world.session, world.unknown_tab, "review: proj (2)")

    assert world.tab_order() == ["Terminal", "W2", "W3", REVIEW_LABEL]


def test_showing_the_askers_pane_makes_its_tab_the_active_tab(world):
    world.require_remote_control_on()

    world.terminal.show_pane(world.session, world.asker)

    assert world.active_tab(world.session) == world.asker_tab


def test_showing_an_unknown_pane_fails_with_pane_gone(world):
    world.require_remote_control_on()

    with pytest.raises(load_helper().PaneGone):
        world.terminal.show_pane(world.session, world.unknown_block)


def test_a_failed_show_of_an_unknown_pane_leaves_the_active_tab_unchanged(world):
    world.require_remote_control_on()

    before = world.active_tab(world.session)

    with suppress(load_helper().PaneGone):
        world.terminal.show_pane(world.session, world.unknown_block)

    assert world.active_tab(world.session) == before


def test_showing_a_closed_pane_fails_with_pane_gone(world):
    world.require_remote_control_on()

    world.close_block(world.asker)

    with pytest.raises(load_helper().PaneGone):
        world.terminal.show_pane(world.session, world.asker)


def test_a_failed_show_of_a_closed_pane_leaves_the_active_tab_unchanged(world):
    world.require_remote_control_on()

    world.close_block(world.asker)
    before = world.active_tab(world.session)

    with suppress(load_helper().PaneGone):
        world.terminal.show_pane(world.session, world.asker)

    assert world.active_tab(world.session) == before


def test_showing_a_pane_with_remote_control_off_fails_with_remote_control_off(world):
    world.turn_remote_control_off()

    with pytest.raises(load_helper().RemoteControlOff):
        world.terminal.show_pane(world.session, world.asker)


def test_a_failed_show_with_remote_control_off_leaves_the_active_tab_unchanged(world):
    world.turn_remote_control_off()
    before = world.active_tab(world.session)

    with suppress(load_helper().RemoteControlOff):
        world.terminal.show_pane(world.session, world.asker)

    assert world.active_tab(world.session) == before


def test_a_pane_in_a_tab_of_the_session_exists(world):
    got = world.terminal.pane_exists(world.session, world.asker)

    assert got is True


@pytest.mark.parametrize(
    "block_after",
    [
        pytest.param("unknown", id="a block that never existed"),
        pytest.param("closed", id="a block that was closed"),
    ],
)
def test_a_pane_that_is_unknown_or_closed_does_not_exist(world, block_after):
    world.close_block(world.asker)
    block = {"unknown": world.unknown_block, "closed": world.asker}[block_after]

    got = world.terminal.pane_exists(world.session, block)

    assert got is False


def test_the_active_pane_of_a_new_session_is_the_pane_of_its_first_tab(world):
    got = world.terminal.active_pane(world.session)

    assert got == world.other_block


def test_showing_a_pane_makes_it_the_active_pane(world):
    world.require_remote_control_on()

    world.terminal.show_pane(world.session, world.asker)

    assert world.terminal.active_pane(world.session) == world.asker


def test_the_pane_of_the_askers_tab_is_the_asker(world):
    got = world.terminal.tab_pane(world.session, world.asker_tab)

    assert got == world.asker


def test_the_pane_of_an_opened_review_tab_is_neither_the_asker_nor_the_other_pane(
    world,
):
    tab_id = open_review(world)

    got = world.terminal.tab_pane(world.session, tab_id)

    assert got not in (world.asker, world.other_block)


def test_showing_the_pane_of_an_opened_review_tab_makes_that_tab_and_pane_active(
    world,
):
    world.require_remote_control_on()
    tab_id = open_review(world)
    review_pane = world.terminal.tab_pane(world.session, tab_id)

    world.terminal.show_pane(world.session, review_pane)

    assert (
        world.active_tab(world.session),
        world.terminal.active_pane(world.session),
    ) == (tab_id, review_pane)


def test_the_active_pane_of_an_unknown_session_fails_with_a_terminal_error(world):
    with pytest.raises(load_helper().TerminalError):
        world.terminal.active_pane(world.unknown_session)


def test_the_pane_of_an_unknown_tab_fails_with_a_terminal_error(world):
    with pytest.raises(load_helper().TerminalError):
        world.terminal.tab_pane(world.session, world.unknown_tab)


def test_the_pane_of_a_tab_of_an_unknown_session_fails_with_a_terminal_error(world):
    with pytest.raises(load_helper().TerminalError):
        world.terminal.tab_pane(world.unknown_session, world.asker_tab)


def test_the_waiting_marker_for_a_thread_is_the_program_status_blocked_record(world):
    got = world.terminal.waiting_marker(THREAD)

    assert got == (
        "\x1b]7501;state=blocked:kind=question:app=rex-review:id=review:"
        "msg=d2YtWDogUmV4IHJldmlldw==\x1b\\"
    )


def test_the_clear_marker_is_the_program_status_clear_of_the_review_id(world):
    got = world.terminal.clear_marker()

    assert got == "\x1b]7501;state=clear:id=review\x1b\\"


@pytest.mark.parametrize(
    "thread",
    [
        pytest.param(THREAD, id="an_ascii_thread"),
        pytest.param("wf-Ö: café ✓", id="a_non_ascii_thread"),
    ],
)
def test_a_block_that_writes_the_waiting_marker_has_a_blocked_status_with_the_thread(
    world, thread
):
    world.write_to_terminal(world.terminal.waiting_marker(thread))

    got = world.program_status()

    assert got == {**BLOCKED_RECORD, "msg": thread}


def test_a_block_that_has_written_nothing_has_no_status(world):
    got = world.program_status()

    assert got is None


def test_a_block_that_writes_the_clear_marker_after_the_waiting_marker_has_no_status(
    world,
):
    world.write_to_terminal(world.terminal.waiting_marker(THREAD))
    world.write_to_terminal(world.terminal.clear_marker())

    got = world.program_status()

    assert got is None


def test_whoami_in_a_pane_gives_the_session_and_the_block(world):
    terminal = world.terminal_in_the_asker_pane()

    got = terminal.whoami()

    assert got == {"session_id": world.session, "block_id": world.asker}


def test_whoami_outside_any_pane_gives_no_ids(world):
    terminal = world.terminal_outside_any_pane()

    got = terminal.whoami()

    assert got == {"session_id": None, "block_id": None}
