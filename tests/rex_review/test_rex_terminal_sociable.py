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
    ' {"window_id": "w3", "label": "review: foo-bar (1)"},'
    ' {"window_id": "w4", "label": "review: foo (2) from build"},'
    ' {"window_id": "w5", "label": "review: foo (1)"}]'
)
NO_REVIEW = '[{"window_id": "w1", "label": "sh"}]'
SESSIONS = '[{"session_id": "S1", "label": "planning"}, {"session_id": "S2", "label": "build"}]'
LS_CALL = (["rex", "ls", "--json"], None)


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


def ok_(helper, stdout=""):
    return helper.RunResult(code=0, stdout=stdout, stderr="")


def test_find_review_tab_lists_the_sessions_then_the_windows_of_each_as_json(helper):
    runner = ScriptedRunner(
        ok_(helper, SESSIONS), ok_(helper, NO_REVIEW), ok_(helper, NO_REVIEW)
    )

    helper.RexTerminal(runner).find_review_tab("foo")

    assert runner.calls == [
        LS_CALL,
        (["rex", "window", "ls", "-s", "S1", "--json"], None),
        (["rex", "window", "ls", "-s", "S2", "--json"], None),
    ]


def test_find_review_tab_takes_the_first_label_starting_with_review_colon_project_paren(
    helper,
):
    runner = ScriptedRunner(
        ok_(helper, SESSIONS), ok_(helper, WINDOWS), ok_(helper, WINDOWS)
    )

    tab = helper.RexTerminal(runner).find_review_tab("foo")

    assert (tab.id, tab.label, tab.session) == (
        "w4",
        "review: foo (2) from build",
        "S1",
    )


def test_find_review_tab_returns_the_session_of_a_tab_found_in_a_later_session(helper):
    runner = ScriptedRunner(
        ok_(helper, SESSIONS), ok_(helper, NO_REVIEW), ok_(helper, WINDOWS)
    )

    tab = helper.RexTerminal(runner).find_review_tab("foo")

    assert (tab.id, tab.session) == ("w4", "S2")


def test_find_review_tab_prefers_the_first_session_listed_when_two_have_one(helper):
    first = '[{"window_id": "w7", "label": "review: foo (1)"}]'
    second = '[{"window_id": "w8", "label": "review: foo (1)"}]'
    runner = ScriptedRunner(
        ok_(helper, SESSIONS), ok_(helper, first), ok_(helper, second)
    )

    tab = helper.RexTerminal(runner).find_review_tab("foo")

    assert (tab.id, tab.session) == ("w7", "S1")


def test_find_review_tab_finds_none_when_no_session_has_a_matching_label(helper):
    runner = ScriptedRunner(
        ok_(helper, SESSIONS), ok_(helper, WINDOWS), ok_(helper, NO_REVIEW)
    )

    assert helper.RexTerminal(runner).find_review_tab("baz") is None


def test_find_review_tab_finds_none_when_there_are_no_sessions(helper):
    runner = ScriptedRunner(ok_(helper, "[]"))

    assert helper.RexTerminal(runner).find_review_tab("foo") is None


def test_find_review_tab_reads_sessions_under_a_sessions_key(helper):
    runner = ScriptedRunner(
        ok_(helper, '{"sessions": [{"session_id": "S9", "label": "x"}]}'),
        ok_(helper, WINDOWS),
    )

    tab = helper.RexTerminal(runner).find_review_tab("foo")

    assert (tab.id, tab.session) == ("w4", "S9")


def test_find_review_tab_fails_when_listing_the_sessions_exits_non_zero(helper):
    runner = ScriptedRunner(helper.RunResult(code=2, stdout="", stderr="boom"))

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).find_review_tab("foo")


def test_find_review_tab_fails_when_listing_a_sessions_windows_exits_non_zero(helper):
    runner = ScriptedRunner(
        ok_(helper, SESSIONS), helper.RunResult(code=2, stdout="", stderr="boom")
    )

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).find_review_tab("foo")


def test_find_review_tab_fails_on_window_output_it_does_not_know(helper):
    runner = ScriptedRunner(ok_(helper, SESSIONS), ok_(helper, "no windows"))

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).find_review_tab("foo")


UNKNOWN_SESSION_LISTS = [
    pytest.param("", id="empty_output"),
    pytest.param("not json", id="output_that_is_not_json"),
    pytest.param('{"x": 1}', id="an_object_without_a_sessions_key"),
    pytest.param('"S1"', id="a_json_string"),
    pytest.param("[1]", id="a_session_that_is_not_an_object"),
    pytest.param('[{"label": "a"}]', id="a_session_without_an_id"),
    pytest.param('[{"session_id": "S1"}]', id="a_session_without_a_label"),
    pytest.param('[{"session_id": 7, "label": "a"}]', id="an_id_that_is_not_text"),
    pytest.param('[{"session_id": "S1", "label": 7}]', id="a_label_that_is_not_text"),
]


@pytest.mark.parametrize("stdout", UNKNOWN_SESSION_LISTS)
def test_find_review_tab_fails_on_a_session_list_it_does_not_know(helper, stdout):
    runner = ScriptedRunner(ok_(helper, stdout))

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).find_review_tab("foo")


def test_session_name_lists_the_sessions_as_json_and_returns_the_name_of_the_id(helper):
    runner = ScriptedRunner(ok_(helper, SESSIONS))

    name = helper.RexTerminal(runner).session_name("S2")

    assert (name, runner.calls) == ("build", [LS_CALL])


def test_session_name_fails_for_a_session_id_that_is_not_listed(helper):
    runner = ScriptedRunner(ok_(helper, SESSIONS))

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).session_name("S3")


def test_session_name_fails_when_rex_exits_non_zero(helper):
    runner = ScriptedRunner(helper.RunResult(code=1, stdout="", stderr="boom"))

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).session_name("S1")


@pytest.mark.parametrize("stdout", UNKNOWN_SESSION_LISTS)
def test_session_name_fails_on_a_session_list_it_does_not_know(helper, stdout):
    runner = ScriptedRunner(ok_(helper, stdout))

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).session_name("S1")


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


def test_pane_exists_is_true_when_inspecting_the_block_succeeds(helper):
    runner = ScriptedRunner(ok(helper, INSPECT))

    got = helper.RexTerminal(runner).pane_exists("S1", "B1")

    assert (got, runner.calls) == (True, [INSPECT_CALL])


def test_pane_exists_is_false_when_inspecting_says_the_block_is_not_found(helper):
    runner = ScriptedRunner(failed(helper, NOT_FOUND))

    got = helper.RexTerminal(runner).pane_exists("S1", "B1")

    assert got is False


@pytest.mark.parametrize(
    "stderr",
    [
        pytest.param("boom", id="another failure"),
        pytest.param(NOT_ACCEPTING, id="remote control off"),
    ],
)
def test_pane_exists_raises_terminal_error_on_any_other_failure(helper, stderr):
    runner = ScriptedRunner(failed(helper, stderr))

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).pane_exists("S1", "B1")


SESSION_INSPECT_CALL = (["rex", "session", "inspect", "S1", "--json"], None)
WINDOW_INSPECT_CALL = (["rex", "window", "inspect", "-s", "S1", "w9", "--json"], None)
ACTIVE_W9 = '{"active_window_id": "w9"}'
FOCUSED_B4 = '{"focused_block_id": "b4"}'


def test_active_pane_inspects_the_session_then_that_window_and_returns_its_focused_block(
    helper,
):
    runner = ScriptedRunner(ok(helper, ACTIVE_W9), ok(helper, FOCUSED_B4))

    got = helper.RexTerminal(runner).active_pane("S1")

    assert (got, runner.calls) == (
        "b4",
        [SESSION_INSPECT_CALL, WINDOW_INSPECT_CALL],
    )


def test_active_pane_makes_no_window_call_when_the_session_inspect_fails(helper):
    runner = ScriptedRunner(failed(helper, "boom"))

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).active_pane("S1")

    assert runner.calls == [SESSION_INSPECT_CALL]


def test_active_pane_fails_when_the_window_inspect_fails(helper):
    runner = ScriptedRunner(ok(helper, ACTIVE_W9), failed(helper, "boom"))

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).active_pane("S1")


def test_tab_pane_inspects_only_the_window_and_returns_its_focused_block(helper):
    runner = ScriptedRunner(ok(helper, FOCUSED_B4))

    got = helper.RexTerminal(runner).tab_pane("S1", "w9")

    assert (got, runner.calls) == ("b4", [WINDOW_INSPECT_CALL])


def test_tab_pane_fails_when_the_window_inspect_fails(helper):
    runner = ScriptedRunner(failed(helper, "boom"))

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).tab_pane("S1", "w9")


def test_the_markers_are_the_helpers_bytes_and_cost_no_rex_call(helper):
    runner = ScriptedRunner()
    terminal = helper.RexTerminal(runner)

    got = (terminal.waiting_marker("wf-X: Rex review"), terminal.clear_marker())

    assert (got, runner.calls) == (
        (
            (
                "\x1b]7501;state=blocked:kind=question:app=rex-review:id=review:"
                "msg=d2YtWDogUmV4IHJldmlldw==\x1b\\"
            ),
            "\x1b]7501;state=clear:id=review\x1b\\",
        ),
        [],
    )


def test_whoami_runs_rex_whoami_json_and_returns_the_session_and_block_ids(helper):
    runner = ScriptedRunner(
        helper.RunResult(
            code=0,
            stdout='{"account": "ba", "session_id": "S1", "window_id": "w1", "block_id": "B1"}',
            stderr="",
        )
    )

    got = helper.RexTerminal(runner).whoami()

    assert (got, runner.calls) == (
        {"session_id": "S1", "block_id": "B1"},
        [(["rex", "whoami", "--json"], None)],
    )


def test_whoami_gives_no_ids_when_rex_prints_none_as_outside_a_pane(helper):
    runner = ScriptedRunner(
        helper.RunResult(code=0, stdout='{"account": "ba", "pid": 7}', stderr="")
    )

    got = helper.RexTerminal(runner).whoami()

    assert got == {"session_id": None, "block_id": None}


def test_whoami_fails_when_rex_exits_non_zero(helper):
    runner = ScriptedRunner(helper.RunResult(code=1, stdout="", stderr="boom"))

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).whoami()


@pytest.mark.parametrize(
    "stdout",
    [
        pytest.param("not json", id="not_json"),
        pytest.param("[]", id="a_list"),
    ],
)
def test_whoami_fails_when_rex_prints_something_unparseable(helper, stdout):
    runner = ScriptedRunner(helper.RunResult(code=0, stdout=stdout, stderr=""))

    with pytest.raises(helper.TerminalError):
        helper.RexTerminal(runner).whoami()
