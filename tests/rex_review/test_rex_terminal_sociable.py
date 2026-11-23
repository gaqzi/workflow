"""Sociable tests of RexTerminal with an injected runner.

RexTerminal(run): run(argv, stdin=None) -> RunResult(code, stdout, stderr).
The runner is scripted: it hands out the results a test lists, in order, and
fails the test when asked for more. The rex JSON shapes are UNVERIFIED against
real rex; the real-rex contract run is a later step.

The argv and stdin the adapter sends are read back from the runner. Reason:
they are the adapter's whole effect on the outside, and no return value
carries them. stdin is text (str); None when nothing is piped.
"""

import pytest


class ScriptedRunner:
    def __init__(self, *results):
        self.results = list(results)
        self.calls = []

    def __call__(self, argv, stdin=None):
        self.calls.append((list(argv), stdin))
        if not self.results:
            raise AssertionError(f"unscripted rex call: {argv}")
        return self.results.pop(0)


WINDOWS = (
    '[{"window_id": "w1", "label": "review"},'
    ' {"window_id": "w2", "label": "review:x"},'
    ' {"window_id": "w3", "label": "review: open"},'
    ' {"window_id": "w4", "label": "review: other"}]'
)


def test_open_review_tab_runs_window_new_without_focus_and_returns_the_id(helper):
    runner = ScriptedRunner(
        helper.RunResult(code=0, stdout='{"window_id": "w5"}', stderr="")
    )

    tab_id = helper.RexTerminal(runner).open_review_tab(
        "S1", "review: open", ["/p/review", "edit", "/d/i1"]
    )

    assert (tab_id, runner.calls) == (
        "w5",
        [
            (
                [
                    "rex",
                    "window",
                    "new",
                    "-s",
                    "S1",
                    "review: open",
                    "--focus=false",
                    "--json",
                    "--",
                    "/p/review",
                    "edit",
                    "/d/i1",
                ],
                None,
            )
        ],
    )


def test_open_review_tab_fails_when_rex_exits_non_zero(helper):
    runner = ScriptedRunner(helper.RunResult(code=1, stdout="", stderr="boom"))

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).open_review_tab("S1", "review: open", ["x"])


def test_open_review_tab_fails_when_rex_prints_no_window_id(helper):
    runner = ScriptedRunner(helper.RunResult(code=0, stdout="created", stderr=""))

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).open_review_tab("S1", "review: open", ["x"])


def test_find_review_tab_lists_the_sessions_windows_as_json(helper):
    runner = ScriptedRunner(helper.RunResult(code=0, stdout="[]", stderr=""))

    helper.RexTerminal(runner).find_review_tab("S1")

    assert runner.calls == [(["rex", "window", "ls", "-s", "S1", "--json"], None)]


def test_find_review_tab_takes_the_first_label_starting_with_review_colon_space(helper):
    runner = ScriptedRunner(helper.RunResult(code=0, stdout=WINDOWS, stderr=""))

    tab = helper.RexTerminal(runner).find_review_tab("S1")

    assert (tab.id, tab.label) == ("w3", "review: open")


def test_find_review_tab_finds_none_when_no_label_matches(helper):
    stdout = (
        '[{"window_id": "w1", "label": "review"}, {"window_id": "w2", "label": "sh"}]'
    )
    runner = ScriptedRunner(helper.RunResult(code=0, stdout=stdout, stderr=""))

    assert helper.RexTerminal(runner).find_review_tab("S1") is None


def test_find_review_tab_fails_when_rex_exits_non_zero(helper):
    runner = ScriptedRunner(helper.RunResult(code=2, stdout="", stderr="boom"))

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).find_review_tab("S1")


def test_find_review_tab_fails_on_output_it_does_not_know(helper):
    runner = ScriptedRunner(helper.RunResult(code=0, stdout="no windows", stderr=""))

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).find_review_tab("S1")


def test_send_notes_pastes_with_markers_then_presses_enter(helper):
    runner = ScriptedRunner(
        helper.RunResult(code=0, stdout="", stderr=""),
        helper.RunResult(code=0, stdout="", stderr=""),
    )

    helper.RexTerminal(runner).send_notes_to_asker("S1", "B1", "# T\nT1: cut")

    assert runner.calls == [
        (["rex", "send", "-s", "S1", "-b", "B1"], "\x1b[200~# T\nT1: cut\x1b[201~"),
        (["rex", "send-key", "-s", "S1", "-b", "B1", "enter"], None),
    ]


def test_send_notes_presses_no_enter_when_the_paste_fails(helper):
    runner = ScriptedRunner(helper.RunResult(code=1, stdout="", stderr="boom"))

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).send_notes_to_asker("S1", "B1", "# T")

    assert [argv[1] for argv, _ in runner.calls] == ["send"]


def test_send_notes_fails_when_enter_fails(helper):
    runner = ScriptedRunner(
        helper.RunResult(code=0, stdout="", stderr=""),
        helper.RunResult(code=1, stdout="", stderr="boom"),
    )

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).send_notes_to_asker("S1", "B1", "# T")


INSPECT = '{"block": {"window_id": "w2", "block_id": "B1"}}'


def test_place_tab_inspects_the_asker_block_then_moves_the_tab_after_its_window(
    helper,
):
    runner = ScriptedRunner(
        helper.RunResult(code=0, stdout=INSPECT, stderr=""),
        helper.RunResult(code=0, stdout="", stderr=""),
    )

    helper.RexTerminal(runner).place_tab_after_asker("S1", "B1", "w9")

    assert runner.calls == [
        (["rex", "block", "inspect", "-s", "S1", "B1", "--json"], None),
        (["rex", "window", "move", "-s", "S1", "w9", "--after", "w2"], None),
    ]


@pytest.mark.parametrize(
    "inspected",
    [
        pytest.param(
            lambda helper: helper.RunResult(code=1, stdout="", stderr="boom"),
            id="inspect_exits_non_zero",
        ),
        pytest.param(
            lambda helper: helper.RunResult(code=0, stdout="found", stderr=""),
            id="inspect_prints_no_json",
        ),
        pytest.param(
            lambda helper: helper.RunResult(code=0, stdout='{"block": {}}', stderr=""),
            id="inspect_has_no_window_id",
        ),
        pytest.param(
            lambda helper: helper.RunResult(
                code=0, stdout='{"block": {"window_id": 7}}', stderr=""
            ),
            id="window_id_is_not_a_string",
        ),
    ],
)
def test_place_tab_fails_and_moves_nothing_when_the_asker_window_is_unknown(
    helper, inspected
):
    runner = ScriptedRunner(inspected(helper))

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).place_tab_after_asker("S1", "B1", "w9")

    assert [argv[1:3] for argv, _ in runner.calls] == [["block", "inspect"]]


def test_place_tab_fails_when_the_move_fails(helper):
    runner = ScriptedRunner(
        helper.RunResult(code=0, stdout=INSPECT, stderr=""),
        helper.RunResult(code=1, stdout="", stderr="boom"),
    )

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).place_tab_after_asker("S1", "B1", "w9")


def test_label_tab_renames_the_window_in_the_session(helper):
    runner = ScriptedRunner(helper.RunResult(code=0, stdout="", stderr=""))

    helper.RexTerminal(runner).label_tab("S1", "w9", "review: proj (2)")

    assert runner.calls == [
        (["rex", "window", "rename", "-s", "S1", "w9", "review: proj (2)"], None)
    ]


def test_label_tab_fails_when_rex_exits_non_zero(helper):
    runner = ScriptedRunner(helper.RunResult(code=1, stdout="", stderr="boom"))

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).label_tab("S1", "w9", "review: proj (2)")


def ok(helper, stdout=""):
    return helper.RunResult(code=0, stdout=stdout, stderr="")


def failed(helper, stderr):
    return helper.RunResult(code=1, stdout="", stderr=stderr)


NOT_ACCEPTING = (
    "Error: Rex.app is not accepting actions. "
    "Turn on Remote Control in its Settings under Rex Server."
)
NOT_FOUND = "Error: block B1 not found"

INSPECT_CALL = (["rex", "block", "inspect", "-s", "S1", "B1", "--json"], None)
SELECT_CALL = (
    ["rex", "do", "session.select", "session_id=S1", "window_id=w2"],
    None,
)
FOCUS_CALL = (["rex", "focus", "-s", "S1", "B1"], None)


def test_show_pane_inspects_the_block_selects_its_window_then_focuses_the_block(
    helper,
):
    runner = ScriptedRunner(ok(helper, INSPECT), ok(helper), ok(helper))

    helper.RexTerminal(runner).show_pane("S1", "B1")

    assert runner.calls == [INSPECT_CALL, SELECT_CALL, FOCUS_CALL]


SHOW_FAILURES = [
    pytest.param(
        [lambda h: failed(h, NOT_ACCEPTING)],
        "RemoteControlOff",
        1,
        id="inspect_not_accepting_actions",
    ),
    pytest.param(
        [lambda h: ok(h, INSPECT), lambda h: failed(h, NOT_ACCEPTING)],
        "RemoteControlOff",
        2,
        id="select_not_accepting_actions",
    ),
    pytest.param(
        [
            lambda h: ok(h, INSPECT),
            lambda h: ok(h),
            lambda h: failed(h, NOT_ACCEPTING),
        ],
        "RemoteControlOff",
        3,
        id="focus_not_accepting_actions",
    ),
    pytest.param(
        [lambda h: failed(h, NOT_FOUND)],
        "PaneGone",
        1,
        id="inspect_not_found",
    ),
    pytest.param(
        [lambda h: ok(h, INSPECT), lambda h: ok(h), lambda h: failed(h, NOT_FOUND)],
        "PaneGone",
        3,
        id="focus_not_found",
    ),
    pytest.param(
        [lambda h: ok(h, INSPECT), lambda h: failed(h, NOT_FOUND)],
        "TerminalError",
        2,
        id="select_not_found_is_not_a_gone_pane",
    ),
    pytest.param(
        [lambda h: failed(h, "boom")],
        "TerminalError",
        1,
        id="inspect_fails_otherwise",
    ),
    pytest.param(
        [lambda h: ok(h, INSPECT), lambda h: failed(h, "boom")],
        "TerminalError",
        2,
        id="select_fails_otherwise",
    ),
    pytest.param(
        [lambda h: ok(h, INSPECT), lambda h: ok(h), lambda h: failed(h, "boom")],
        "TerminalError",
        3,
        id="focus_fails_otherwise",
    ),
    pytest.param(
        [lambda h: ok(h, "found")],
        "TerminalError",
        1,
        id="inspect_prints_no_json",
    ),
]


@pytest.mark.parametrize(("results", "raised", "calls_made"), SHOW_FAILURES)
def test_show_pane_raises_the_error_its_failure_means_and_makes_no_later_call(
    helper, results, raised, calls_made
):
    runner = ScriptedRunner(*[result(helper) for result in results])

    with pytest.raises(helper.TerminalError) as caught:
        helper.RexTerminal(runner).show_pane("S1", "B1")

    assert (caught.type, len(runner.calls)) == (getattr(helper, raised), calls_made)
