"""Sociable tests of the helper's coordinators: open, end, edit, through main.

main(argv, env, terminal, helper_path, out, err, now=None) -> exit code.
now is a callable returning an aware UTC datetime; these tests pass a fixed one. argv has no
program name. The Terminal port is a scripted fake: it answers only what a
test scripted and fails the test on any other call. The state directory and
the files are real (tmp_path), since they are not collaborators.

The state of a run is one Outcome: exit code, stdout, stderr, the terminal
calls, the item.json of every item in the queue, and the files under
<state>/unsent/ (None while that directory does not exist). Item ids are not
predictable, so the observer shows an id equal to its directory name as
"<id>", and a directory under the queue in an argv as "<item>".

Terminal calls are read back from the fake. Reason: the coordinator's effects
on the terminal (open a tab, paste notes) leave no return value, and the
effects are what the story is about.

Item files follow the design: queue key dir = <XDG_STATE_HOME>/rex-review/<session>,
item dir inside it, item.json {id, file, thread, session, block, state,
abort_sent}, notes.md beside it.
"""

import io
import json
import os
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path

import pytest

from rex_review.scripts import VIM_SCRIPT_PATH

THREAD = "wf-X: Rex review"
HELPER = "/plugins/rex-review/scripts/review"
USAGE = "usage: review open <file> --thread <text>"
ABORT = f"# {THREAD}\nreview: aborted, no notes"
ITEM_ID = "i1"
NOW = datetime(2026, 11, 23, 9, 5, 7, tzinfo=timezone.utc)
STAMP = "20261123T090507Z"


class Exec(BaseException):
    """What the faked os.execvp raises: a real exec never returns."""

    def __init__(self, file, args, env):
        self.file, self.argv, self.env = file, args, env


class ScriptedTerminal:
    """Answers only what the test scripted; any other call fails the test."""

    def __init__(self, **scripted):
        self.scripted = scripted
        self.calls = []

    def _answer(self, call):
        self.calls.append(call)
        if call[0] not in self.scripted:
            raise AssertionError(f"unscripted terminal call: {call}")
        answer = self.scripted[call[0]]
        if isinstance(answer, Exception):
            raise answer
        return answer

    def open_review_tab(self, session, label, argv):
        return self._answer(("open_review_tab", session, label, list(argv)))

    def find_review_tab(self, session):
        return self._answer(("find_review_tab", session))

    def send_notes_to_asker(self, session, block, text):
        return self._answer(("send_notes_to_asker", session, block, text))


@dataclass(frozen=True)
class Outcome:
    exit_code: int
    stdout: str
    stderr: str
    terminal_calls: list = field(default_factory=list)
    items: list = field(default_factory=list)
    unsent: object = None


def outcome(**overrides):
    clean = Outcome(
        exit_code=0, stdout="", stderr="", terminal_calls=[], items=[], unsent=None
    )
    return replace(clean, **overrides)


def item(**overrides):
    return {
        "id": "<id>",
        "file": "/work/plan.md",
        "thread": THREAD,
        "session": "S1",
        "block": "B1",
        "state": "open",
        "abort_sent": False,
        **overrides,
    }


OPEN_CALL = ("open_review_tab", "S1", "review: open", [HELPER, "edit", "<item>"])
FIND_CALL = ("find_review_tab", "S1")


def send_call(text, block="B1"):
    return ("send_notes_to_asker", "S1", block, text)


def new_item(root, **overrides):
    return item(**{"file": str(root / "plan.md"), **overrides})


def opened(root, **overrides):
    """The happy path of `review open plan.md --thread <THREAD>`."""
    return outcome(
        **{
            "stdout": f"review: opened {THREAD}\n",
            "terminal_calls": [FIND_CALL, OPEN_CALL],
            "items": [new_item(root)],
            **overrides,
        }
    )


def refused(stderr, code, **overrides):
    return outcome(**{"exit_code": code, "stderr": stderr, **overrides})


def environment(tmp_path, **overrides):
    env = {
        "REX_SESSION": "S1",
        "REX_BLOCK": "B1",
        "XDG_STATE_HOME": str(tmp_path / "state"),
        **overrides,
    }
    return {k: v for k, v in env.items() if v is not None}


def unsent_dir(env):
    return Path(env["XDG_STATE_HOME"]) / "rex-review" / "unsent"


def saved_message(env, name, block="B1"):
    return (
        f"review: could not send to pane {block}; "
        f"notes saved to {unsent_dir(env) / name}. Enter to close.\n"
    )


def store_unsent(env, name, content):
    """A file an earlier failed send left under <state>/unsent/."""
    unsent_dir(env).mkdir(parents=True, exist_ok=True)
    (unsent_dir(env) / name).write_text(content)


def queue_dir(env):
    return Path(env["XDG_STATE_HOME"]) / "rex-review" / "S1"


def store(env, stored, notes=None):
    """Write an item as an earlier command left it, under the id i1."""
    directory = queue_dir(env) / ITEM_ID
    directory.mkdir(parents=True)
    (directory / "item.json").write_text(json.dumps({**stored, "id": ITEM_ID}))
    if notes is not None:
        (directory / "notes.md").write_text(notes)
    return directory


@pytest.fixture
def workdir(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    (root / "plan.md").write_text("plan\n")
    (root / "b.md").write_text("b\n")
    (root / "somedir").mkdir()
    monkeypatch.chdir(root)
    return root


def observe(code, out, err, terminal, env):
    queue = queue_dir(env)
    directories = sorted(queue.iterdir()) if queue.exists() else []
    items = []
    for directory in directories:
        data = json.loads((directory / "item.json").read_text())
        items.append(
            {**data, "id": "<id>" if data["id"] == directory.name else data["id"]}
        )
    calls = []
    for call in terminal.calls:
        if call[0] == "open_review_tab":
            argv = ["<item>" if Path(p).parent == queue else p for p in call[3]]
            call = call[:3] + (argv,)
        calls.append(call)
    saved = unsent_dir(env)
    return Outcome(
        exit_code=code,
        stdout=out.getvalue(),
        stderr=err.getvalue(),
        terminal_calls=calls,
        items=sorted(items, key=lambda i: i["thread"]),
        unsent=(
            {f.name: f.read_text() for f in sorted(saved.iterdir())}
            if saved.exists()
            else None
        ),
    )


def run(helper, argv, env, terminal):
    out, err = io.StringIO(), io.StringIO()
    code = helper.main(argv, env, terminal, HELPER, out, err, now=lambda: NOW)
    return observe(code, out, err, terminal, env)


def open_argv(file="plan.md", thread=THREAD):
    return ["open", file, "--thread", thread]


def end_argv(env, outcome_word):
    return ["end", str(queue_dir(env) / ITEM_ID), outcome_word]


def test_open_creates_the_item_the_tab_and_reports_it(helper, tmp_path, workdir):
    env = environment(tmp_path)
    terminal = ScriptedTerminal(find_review_tab=None, open_review_tab="w9")

    got = run(helper, open_argv(), env, terminal)

    assert got == opened(workdir)


def test_open_stores_the_absolute_path_of_a_relative_file(helper, tmp_path, workdir):
    env = environment(tmp_path)
    terminal = ScriptedTerminal(find_review_tab=None, open_review_tab="w9")

    got = run(helper, open_argv(file="b.md"), env, terminal)

    assert got == opened(workdir, items=[new_item(workdir, file=str(workdir / "b.md"))])


@pytest.mark.parametrize(
    "argv, env_overrides, stderr, code",
    [
        pytest.param(
            open_argv(),
            {"REX_SESSION": None},
            "review: not inside Rex (REX_SESSION is unset)\n",
            1,
            id="without_a_session_open_refuses",
        ),
        pytest.param(
            open_argv(),
            {"REX_BLOCK": None},
            "review: not inside Rex (REX_BLOCK is unset)\n",
            1,
            id="without_a_block_open_refuses",
        ),
        pytest.param(
            open_argv(file="nope.md"),
            {"REX_SESSION": None},
            "review: not inside Rex (REX_SESSION is unset)\n",
            1,
            id="the_missing_session_is_reported_before_a_missing_file",
        ),
        pytest.param(
            open_argv(file="nope.md"),
            {},
            "review: no such file: nope.md\n",
            2,
            id="a_missing_file_is_refused_as_given",
        ),
        pytest.param(
            open_argv(file="nope.md", thread=""),
            {},
            "review: no such file: nope.md\n",
            2,
            id="a_missing_file_is_reported_before_a_bad_thread",
        ),
        pytest.param(
            open_argv(file="somedir"),
            {},
            "review: cannot read somedir\n",
            2,
            id="a_directory_cannot_be_read",
        ),
        pytest.param(
            ["open", "plan.md"],
            {},
            USAGE + "\n",
            2,
            id="a_missing_thread_option_is_the_usage_line",
        ),
        pytest.param(
            ["open", "plan.md", "--thread"],
            {},
            USAGE + "\n",
            2,
            id="a_thread_option_without_a_value_is_the_usage_line",
        ),
        pytest.param(
            open_argv(thread=""),
            {},
            USAGE + "\n",
            2,
            id="an_empty_thread_is_the_usage_line",
        ),
        pytest.param(
            open_argv(thread="a\nb"),
            {},
            USAGE + "\n",
            2,
            id="a_thread_with_a_newline_is_the_usage_line",
        ),
        pytest.param(
            open_argv(thread="a\rb"),
            {},
            USAGE + "\n",
            2,
            id="a_thread_with_a_carriage_return_is_the_usage_line",
        ),
        pytest.param(
            open_argv(thread="a\x1bb"),
            {},
            USAGE + "\n",
            2,
            id="a_thread_with_escape_is_the_usage_line",
        ),
        pytest.param(
            open_argv(thread="a\x1b[201~b"),
            {},
            USAGE + "\n",
            2,
            id="a_thread_that_closes_the_paste_is_the_usage_line",
        ),
        pytest.param(
            ["open", "--thread", THREAD],
            {},
            USAGE + "\n",
            2,
            id="a_missing_file_argument_is_the_usage_line",
        ),
        pytest.param(
            open_argv() + ["--bogus"],
            {},
            USAGE + "\n",
            2,
            id="an_unknown_option_is_the_usage_line",
        ),
    ],
)
def test_open_refuses_before_any_terminal_action_and_prints_nothing_on_stdout(
    helper, tmp_path, workdir, argv, env_overrides, stderr, code
):
    env = environment(tmp_path, **env_overrides)
    terminal = ScriptedTerminal()

    got = run(helper, argv, env, terminal)

    assert got == refused(stderr, code)


def test_a_second_open_while_a_review_tab_exists_is_refused(helper, tmp_path, workdir):
    env = environment(tmp_path)
    store(env, item())
    terminal = ScriptedTerminal(
        find_review_tab=helper.Tab(id="w3", label="review: open")
    )

    got = run(helper, open_argv(file="b.md", thread="wf-B: next"), env, terminal)

    assert got == refused(
        "review: a review is already open\n",
        1,
        terminal_calls=[FIND_CALL],
        items=[item()],
    )


def test_a_review_tab_with_no_earlier_item_also_refuses_the_open(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    terminal = ScriptedTerminal(
        find_review_tab=helper.Tab(id="w3", label="review: open")
    )

    got = run(helper, open_argv(), env, terminal)

    assert got == refused(
        "review: a review is already open\n",
        1,
        terminal_calls=[FIND_CALL],
        items=[],
    )


def test_open_removes_the_item_when_the_terminal_cannot_open_the_tab(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    terminal = ScriptedTerminal(
        find_review_tab=None, open_review_tab=helper.TerminalError("boom")
    )

    got = run(helper, open_argv(), env, terminal)

    assert got == refused(
        "review: cannot open the review tab: boom\n",
        1,
        terminal_calls=[FIND_CALL, OPEN_CALL],
        items=[],
    )


def test_open_sends_the_abort_notice_of_a_review_closed_by_hand_then_opens(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, item(block="B7"))
    terminal = ScriptedTerminal(
        find_review_tab=None, send_notes_to_asker=None, open_review_tab="w9"
    )

    got = run(helper, open_argv(file="b.md", thread="wf-B: next"), env, terminal)

    assert got == opened(
        workdir,
        stdout="review: opened wf-B: next\n",
        terminal_calls=[FIND_CALL, send_call(ABORT, block="B7"), OPEN_CALL],
        items=[
            new_item(workdir, file=str(workdir / "b.md"), thread="wf-B: next"),
            item(block="B7", state="aborted", abort_sent=True),
        ],
    )


def test_open_does_not_resend_an_abort_notice_the_ending_vim_already_sent(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, item(state="aborted", abort_sent=True))
    terminal = ScriptedTerminal(find_review_tab=None, open_review_tab="w9")

    got = run(helper, open_argv(file="b.md", thread="wf-B: next"), env, terminal)

    assert got == opened(
        workdir,
        stdout="review: opened wf-B: next\n",
        items=[
            new_item(workdir, file=str(workdir / "b.md"), thread="wf-B: next"),
            item(state="aborted", abort_sent=True),
        ],
    )


def test_open_records_a_sent_notice_without_sending_it_again(helper, tmp_path, workdir):
    env = environment(tmp_path)
    store(env, item(abort_sent=True))
    terminal = ScriptedTerminal(find_review_tab=None, open_review_tab="w9")

    got = run(helper, open_argv(file="b.md", thread="wf-B: next"), env, terminal)

    assert got == opened(
        workdir,
        stdout="review: opened wf-B: next\n",
        terminal_calls=[FIND_CALL, OPEN_CALL],
        items=[
            new_item(workdir, file=str(workdir / "b.md"), thread="wf-B: next"),
            item(state="aborted", abort_sent=True),
        ],
    )


def test_open_prints_the_notice_on_stderr_when_the_abort_cannot_be_sent_then_opens(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, item(block="B7"))
    terminal = ScriptedTerminal(
        find_review_tab=None,
        send_notes_to_asker=helper.TerminalError("boom"),
        open_review_tab="w9",
    )

    got = run(helper, open_argv(file="b.md", thread="wf-B: next"), env, terminal)

    assert got == opened(
        workdir,
        stdout="review: opened wf-B: next\n",
        stderr="review: could not send to pane B7\n",
        terminal_calls=[FIND_CALL, send_call(ABORT, block="B7"), OPEN_CALL],
        items=[
            new_item(workdir, file=str(workdir / "b.md"), thread="wf-B: next"),
            item(block="B7", state="aborted", abort_sent=True),
        ],
    )


def test_open_does_not_retry_the_notice_of_a_failed_discard_it_prints_it_once(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, item(block="B7", state="aborted", abort_sent=False))
    terminal = ScriptedTerminal(find_review_tab=None, open_review_tab="w9")

    got = run(helper, open_argv(file="b.md", thread="wf-B: next"), env, terminal)

    assert got == opened(
        workdir,
        stdout="review: opened wf-B: next\n",
        stderr="review: could not send to pane B7\n",
        items=[
            new_item(workdir, file=str(workdir / "b.md"), thread="wf-B: next"),
            item(block="B7", state="aborted", abort_sent=True),
        ],
    )


def test_open_prints_the_notice_of_a_failed_discard_before_the_already_open_refusal(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, item(block="B7", state="aborted", abort_sent=False))
    terminal = ScriptedTerminal(
        find_review_tab=helper.Tab(id="w3", label="review: open")
    )

    got = run(helper, open_argv(file="b.md", thread="wf-B: next"), env, terminal)

    assert got == refused(
        "review: could not send to pane B7\nreview: a review is already open\n",
        1,
        terminal_calls=[FIND_CALL],
        items=[item(block="B7", state="aborted", abort_sent=True)],
    )


def test_end_saved_sends_the_notes_and_marks_the_item_submitted(helper, tmp_path):
    env = environment(tmp_path)
    store(env, item(block="B7"), notes=f"# {THREAD}\nT1: cut step 3\n")
    terminal = ScriptedTerminal(send_notes_to_asker=None)

    got = run(helper, end_argv(env, "saved"), env, terminal)

    assert got == outcome(
        terminal_calls=[send_call(f"# {THREAD}\nT1: cut step 3", block="B7")],
        items=[item(block="B7", state="submitted")],
    )


def test_end_saved_with_only_the_header_sends_the_header_alone(helper, tmp_path):
    env = environment(tmp_path)
    store(env, item(), notes=f"# {THREAD}\n\n")
    terminal = ScriptedTerminal(send_notes_to_asker=None)

    got = run(helper, end_argv(env, "saved"), env, terminal)

    assert got == outcome(
        terminal_calls=[send_call(f"# {THREAD}")],
        items=[item(state="submitted")],
    )


def test_end_discarded_sends_the_abort_notice_and_records_it(helper, tmp_path):
    env = environment(tmp_path)
    store(env, item(), notes=f"# {THREAD}\nT1: cut step 3\n")
    terminal = ScriptedTerminal(send_notes_to_asker=None)

    got = run(helper, end_argv(env, "discarded"), env, terminal)

    assert got == outcome(
        terminal_calls=[send_call(ABORT)],
        items=[item(state="aborted", abort_sent=True)],
    )


@pytest.mark.parametrize(
    "word, stored",
    [
        pytest.param(
            "saved",
            item(state="aborted", abort_sent=True),
            id="saving_an_aborted_item_does_nothing",
        ),
        pytest.param(
            "discarded",
            item(state="submitted"),
            id="discarding_a_submitted_item_does_nothing",
        ),
        pytest.param(
            "discarded",
            item(state="aborted", abort_sent=True),
            id="discarding_an_aborted_item_sends_no_second_notice",
        ),
        pytest.param(
            "abandoned",
            item(state="aborted", abort_sent=True),
            id="abandoning_an_aborted_item_sends_no_second_notice",
        ),
        pytest.param(
            "abandoned",
            item(state="submitted"),
            id="abandoning_a_submitted_item_does_nothing",
        ),
    ],
)
def test_end_leaves_an_item_that_is_no_longer_open_alone(
    helper, tmp_path, word, stored
):
    env = environment(tmp_path)
    store(env, stored, notes=f"# {THREAD}\nT1\n")
    terminal = ScriptedTerminal()

    got = run(helper, end_argv(env, word), env, terminal)

    assert got == outcome(items=[stored])


def test_end_saved_keeps_the_notes_in_a_file_when_they_cannot_be_sent(helper, tmp_path):
    env = environment(tmp_path)
    store(env, item(), notes=f"# {THREAD}\nT1: cut step 3\n\n")
    terminal = ScriptedTerminal(send_notes_to_asker=helper.TerminalError("boom"))

    got = run(helper, end_argv(env, "saved"), env, terminal)

    assert got == outcome(
        exit_code=1,
        stdout=saved_message(env, f"{STAMP}-wf-X.md"),
        terminal_calls=[send_call(f"# {THREAD}\nT1: cut step 3")],
        items=[item(state="unsent")],
        unsent={f"{STAMP}-wf-X.md": f"# {THREAD}\nT1: cut step 3\n"},
    )


def test_end_saved_names_the_pane_the_item_recorded(helper, tmp_path):
    env = environment(tmp_path)
    store(env, item(block="B7"), notes=f"# {THREAD}\nT1\n")
    terminal = ScriptedTerminal(send_notes_to_asker=helper.TerminalError("boom"))

    got = run(helper, end_argv(env, "saved"), env, terminal)

    assert got.stdout == saved_message(env, f"{STAMP}-wf-X.md", block="B7")


def test_end_saved_with_only_the_header_saves_the_header_alone(helper, tmp_path):
    env = environment(tmp_path)
    store(env, item(), notes=f"# {THREAD}\n\n")
    terminal = ScriptedTerminal(send_notes_to_asker=helper.TerminalError("boom"))

    got = run(helper, end_argv(env, "saved"), env, terminal)

    assert got.unsent == {f"{STAMP}-wf-X.md": f"# {THREAD}\n"}


@pytest.mark.parametrize(
    "existing, saved_as",
    [
        pytest.param(
            [f"{STAMP}-wf-X.md"],
            f"{STAMP}-wf-X-2.md",
            id="a_name_that_exists_gets_2",
        ),
        pytest.param(
            [f"{STAMP}-wf-X.md", f"{STAMP}-wf-X-2.md"],
            f"{STAMP}-wf-X-3.md",
            id="a_name_and_its_2_that_exist_get_3",
        ),
        pytest.param(
            [f"{STAMP}-wf-X.md", f"{STAMP}-wf-X-3.md"],
            f"{STAMP}-wf-X-2.md",
            id="the_first_free_suffix_is_taken",
        ),
    ],
)
def test_end_saved_never_overwrites_a_file_that_exists(
    helper, tmp_path, existing, saved_as
):
    env = environment(tmp_path)
    store(env, item(), notes=f"# {THREAD}\nT1\n")
    for name in existing:
        store_unsent(env, name, "earlier notes\n")
    terminal = ScriptedTerminal(send_notes_to_asker=helper.TerminalError("boom"))

    got = run(helper, end_argv(env, "saved"), env, terminal)

    assert got.unsent == {
        **{name: "earlier notes\n" for name in existing},
        saved_as: f"# {THREAD}\nT1\n",
    }


@pytest.mark.parametrize(
    "thread, name",
    [
        pytest.param("../../etc: x", f"{STAMP}-....etc.md", id="a_path_up_the_tree"),
        pytest.param("/etc/cron.d: x", f"{STAMP}-etccron.d.md", id="an_absolute_path"),
        pytest.param("..: x", f"{STAMP}-...md", id="two_dots_alone"),
        pytest.param("///: x", f"{STAMP}-thread.md", id="only_slashes"),
        pytest.param(
            "a/b\\c", f"{STAMP}-abc.md", id="slashes_and_a_backslash_without_a_colon"
        ),
    ],
)
def test_end_saved_keeps_a_thread_with_path_characters_inside_the_unsent_directory(
    helper, tmp_path, thread, name
):
    env = environment(tmp_path)
    store(env, item(thread=thread), notes=f"# {thread}\nT1\n")
    terminal = ScriptedTerminal(send_notes_to_asker=helper.TerminalError("boom"))

    got = run(helper, end_argv(env, "saved"), env, terminal)

    assert got.unsent == {name: f"# {thread}\nT1\n"}


def test_end_saved_leaves_no_unsent_directory_when_the_notes_are_sent(helper, tmp_path):
    env = environment(tmp_path)
    store(env, item(), notes=f"# {THREAD}\nT1\n")
    terminal = ScriptedTerminal(send_notes_to_asker=None)

    got = run(helper, end_argv(env, "saved"), env, terminal)

    assert got.unsent is None


def test_end_discarded_saves_nothing_and_says_the_abort_could_not_be_sent(
    helper, tmp_path
):
    env = environment(tmp_path)
    store(env, item(block="B7"), notes=f"# {THREAD}\nT1: cut step 3\n")
    terminal = ScriptedTerminal(send_notes_to_asker=helper.TerminalError("boom"))

    got = run(helper, end_argv(env, "discarded"), env, terminal)

    assert got == outcome(
        exit_code=1,
        stdout="review: could not send to pane B7. Enter to close.\n",
        terminal_calls=[send_call(ABORT, block="B7")],
        items=[item(block="B7", state="aborted", abort_sent=True)],
    )


def test_end_abandoned_sends_the_abort_notice_and_records_it(helper, tmp_path):
    env = environment(tmp_path)
    store(env, item(), notes=f"# {THREAD}\nT1: cut step 3\n")
    terminal = ScriptedTerminal(send_notes_to_asker=None)

    got = run(helper, end_argv(env, "abandoned"), env, terminal)

    assert got == outcome(
        terminal_calls=[send_call(ABORT)],
        items=[item(state="aborted", abort_sent=True)],
    )


def test_end_abandoned_leaves_the_failed_abort_for_the_next_command_to_report(
    helper, tmp_path
):
    env = environment(tmp_path)
    store(env, item(block="B7"), notes=f"# {THREAD}\nT1: cut step 3\n")
    terminal = ScriptedTerminal(send_notes_to_asker=helper.TerminalError("boom"))

    got = run(helper, end_argv(env, "abandoned"), env, terminal)

    assert got == outcome(
        exit_code=1,
        stdout="review: could not send to pane B7. Enter to close.\n",
        terminal_calls=[send_call(ABORT, block="B7")],
        items=[item(block="B7", state="aborted", abort_sent=False)],
    )


def test_a_failed_discard_was_shown_in_the_tab_so_the_next_open_prints_nothing_for_it(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, item(block="B7"), notes=f"# {THREAD}\nT1\n")
    run(
        helper,
        end_argv(env, "discarded"),
        env,
        ScriptedTerminal(send_notes_to_asker=helper.TerminalError("boom")),
    )
    terminal = ScriptedTerminal(find_review_tab=None, open_review_tab="w9")

    got = run(helper, open_argv(file="b.md", thread="wf-B: next"), env, terminal)

    assert got == opened(
        workdir,
        stdout="review: opened wf-B: next\n",
        items=[
            new_item(workdir, file=str(workdir / "b.md"), thread="wf-B: next"),
            item(block="B7", state="aborted", abort_sent=True),
        ],
    )


def test_a_failed_abandon_is_reported_on_stderr_by_the_next_open_without_a_resend(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, item(block="B7"), notes=f"# {THREAD}\nT1\n")
    run(
        helper,
        end_argv(env, "abandoned"),
        env,
        ScriptedTerminal(send_notes_to_asker=helper.TerminalError("boom")),
    )
    terminal = ScriptedTerminal(find_review_tab=None, open_review_tab="w9")

    got = run(helper, open_argv(file="b.md", thread="wf-B: next"), env, terminal)

    assert got == opened(
        workdir,
        stdout="review: opened wf-B: next\n",
        stderr="review: could not send to pane B7\n",
        items=[
            new_item(workdir, file=str(workdir / "b.md"), thread="wf-B: next"),
            item(block="B7", state="aborted", abort_sent=True),
        ],
    )


@pytest.mark.parametrize("word", ["bogus", "", "Abandoned", "saved discarded"])
def test_end_with_any_other_word_is_the_usage_line(helper, tmp_path, word):
    env = environment(tmp_path)
    store(env, item(), notes=f"# {THREAD}\nT1\n")
    terminal = ScriptedTerminal()

    got = run(helper, end_argv(env, word), env, terminal)

    assert got == refused(USAGE + "\n", 2, items=[item()])


def exec_edit(helper, tmp_path, monkeypatch, fake_execvp):
    """Run `edit` with os.execvp replaced and os.environ the env main is given."""
    env = environment(tmp_path)
    directory = store(env, item(file="/work/plan.md", block="B7"))
    monkeypatch.setattr(os, "environ", env)
    monkeypatch.setattr(os, "execvp", fake_execvp)
    out, err = io.StringIO(), io.StringIO()
    terminal = ScriptedTerminal(send_notes_to_asker=None)
    return env, directory, terminal, out, err


def recording_execvp(file, args):
    keys = [
        "REVIEW_HELPER",
        "REVIEW_ITEM",
        "REVIEW_FILE",
        "REVIEW_NOTES",
        "REVIEW_THREAD",
    ]
    raise Exec(file, list(args), {k: os.environ.get(k) for k in keys})


def test_edit_runs_vim_with_the_review_script_on_the_file(
    helper, tmp_path, monkeypatch
):
    env, directory, terminal, out, err = exec_edit(
        helper, tmp_path, monkeypatch, recording_execvp
    )

    with pytest.raises(Exec) as ran:
        helper.main(["edit", str(directory)], env, terminal, HELPER, out, err)

    assert (ran.value.file, ran.value.argv) == (
        "vim",
        ["vim", "-S", str(VIM_SCRIPT_PATH), "--", "/work/plan.md"],
    )


def test_edit_hands_the_item_to_vim_through_the_environment(
    helper, tmp_path, monkeypatch
):
    env, directory, terminal, out, err = exec_edit(
        helper, tmp_path, monkeypatch, recording_execvp
    )

    with pytest.raises(Exec) as ran:
        helper.main(["edit", str(directory)], env, terminal, HELPER, out, err)

    assert ran.value.env == {
        "REVIEW_HELPER": HELPER,
        "REVIEW_ITEM": str(directory),
        "REVIEW_FILE": "/work/plan.md",
        "REVIEW_NOTES": str(directory / "notes.md"),
        "REVIEW_THREAD": THREAD,
    }


def test_edit_ends_the_review_as_aborted_when_vim_cannot_run(
    helper, tmp_path, monkeypatch
):
    def vim_missing(file, args):
        raise FileNotFoundError("no vim here")

    env, directory, terminal, out, err = exec_edit(
        helper, tmp_path, monkeypatch, vim_missing
    )

    code = helper.main(["edit", str(directory)], env, terminal, HELPER, out, err)

    assert observe(code, out, err, terminal, env) == refused(
        "review: cannot run vim: no vim here\n",
        1,
        terminal_calls=[send_call(ABORT, block="B7")],
        items=[
            item(file="/work/plan.md", block="B7", state="aborted", abort_sent=True)
        ],
    )


def test_edit_says_on_stderr_that_the_abort_could_not_be_sent_when_vim_cannot_run(
    helper, tmp_path, monkeypatch
):
    def vim_missing(file, args):
        raise FileNotFoundError("no vim here")

    env, directory, _, out, err = exec_edit(helper, tmp_path, monkeypatch, vim_missing)
    terminal = ScriptedTerminal(send_notes_to_asker=helper.TerminalError("boom"))

    code = helper.main(
        ["edit", str(directory)], env, terminal, HELPER, out, err, now=lambda: NOW
    )

    assert observe(code, out, err, terminal, env) == refused(
        "review: cannot run vim: no vim here\n"
        "review: could not send to pane B7. Enter to close.\n",
        1,
        terminal_calls=[send_call(ABORT, block="B7")],
        items=[
            item(file="/work/plan.md", block="B7", state="aborted", abort_sent=True)
        ],
    )
