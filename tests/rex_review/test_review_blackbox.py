"""Black-box: the real helper, real vim, a fake terminal. The stories' pairs.

Why the file is small: the epic's pair is ":wq submits the notes" end to end
and the REX_SESSION refusal. The refusal table, the message building, the
state, the queue order and rules, the edit loop's decisions and the quit
table are proven in the layers beneath (unit, sociable and the vim script
tests). The cases here cover the wiring those cannot:
  - ":q! then the next open sends the abort notice exactly once": vim's own
    call to the helper reaching the same state the next command reads;
  - the queue story's pair: a second request queues without a second tab,
    then :wq on the first shows the second in the same tab process, whose
    notes go to its own pane, and the tab process exits after the last;
  - two helpers started at the same moment create one tab and both queue
    (the queue lock, which no fake of the lock could prove);
  - the shared-queue story's pair: a request made from a git worktree of the
    checkout queues behind the review open from the checkout and creates no
    second tab, which only a real `git worktree add` and the real
    `git rev-parse` can prove. Cross-session finding, the label's session
    suffix and other projects are proven in the unit, sociable and contract
    layers.
  - the hold story's pair: after :wq the asking pane's other queued items are
    held, the tab shows the waiting screen and stays running, and the key r
    on it opens the held items in the same tab process. Which items are held,
    the other-pane, release and replace cases are proven in the layers beneath.
The hang-up tests send SIGHUP to the tab's process, the helper's edit loop,
which forwards it to vim.

What is real: the helper's code (run through tests/rex_review/run_helper.py,
which only swaps RexTerminal for the fake), the `review edit` loop that runs
vim, review.vim, and vim in a pseudo-terminal that the test types into.
What is faked: only the terminal port, whose state file all processes share.

The `vim` on PATH is a shim: the helper runs plain `vim`, and the shim adds
-N -u NONE -i NONE -n so the machine's vimrc, plugins and swap files cannot
change the result. A python3 shim makes the launcher's shebang use the
interpreter that runs the suite.
"""

import os
import re
import shutil
import signal
import subprocess
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

from rex_review.fake_terminal import FakeTerminal
from rex_review.tty_session import TtySession

pytestmark = pytest.mark.slow

# wide enough that the saved file's long path is not wrapped on the screen
WIDE = 400

LAUNCHER = Path(__file__).parent / "run_helper.py"
THREAD = "wf-X: Rex review"
SESSION = "S"
BLOCK = "P"
PROJECT = "proj-bb"
NOTES_TYPED = "T1: cut step 3"
NOT_IN_REX = (
    "review: not inside Rex (REX_SESSION is unset and rex whoami gave no session_id);"
    " run this session in a Rex pane,"
    " or set REX_SESSION and REX_BLOCK from rex whoami --json run in that pane\n"
)
ABORT_PASTE = "\x1b[200~# wf-X: Rex review\nreview: aborted, no notes\x1b[201~\r"


@dataclass(frozen=True)
class Run:
    code: int
    stdout: str
    stderr: str


def run(**overrides):
    clean = Run(code=0, stdout="review: opened wf-X: Rex review\n", stderr="")
    return replace(clean, **overrides)


@dataclass(frozen=True)
class Review:
    opened: Run
    tabs_while_open: list
    received: str
    tabs_after_close: list
    unsent_files: list


def review(**overrides):
    clean = Review(
        opened=run(),
        tabs_while_open=["Terminal", "review: proj-bb (1) from S"],
        received="\x1b[200~# wf-X: Rex review\nT1: cut step 3\x1b[201~\r",
        tabs_after_close=["Terminal"],
        unsent_files=[],
    )
    return replace(clean, **overrides)


@dataclass(frozen=True)
class Refusal:
    run: Run
    fake_state: object


def refusal(**overrides):
    clean = Refusal(
        run=run(code=1, stdout="", stderr=NOT_IN_REX),
        fake_state=None,
    )
    return replace(clean, **overrides)


@dataclass(frozen=True)
class Abort:
    received: str
    next_open: Run


def abort(**overrides):
    clean = Abort(
        received=ABORT_PASTE,
        next_open=run(stdout="review: opened wf-B: next\n"),
    )
    return replace(clean, **overrides)


@dataclass(frozen=True)
class Forgery:
    attempt: Run
    received: str


def forgery(**overrides):
    clean = Forgery(
        attempt=run(code=2, stdout="", stderr="review: not this queue's review tab\n"),
        received="\x1b[200~# wf-X: Rex review\nT1: cut step 3\x1b[201~\r",
    )
    return replace(clean, **overrides)


@dataclass(frozen=True)
class Queueing:
    second_request: Run
    tabs_while_queued: list
    received_when_b_shows: dict
    tab_running_when_b_shows: bool
    received_at_the_end: dict
    tab_exit_code: int


def queueing(**overrides):
    clean = Queueing(
        second_request=run(stdout="review: queued wf-B: second (2 in queue)\n"),
        tabs_while_queued=["Terminal", "review: proj-bb (2) from S"],
        received_when_b_shows={
            "P": "\x1b[200~# wf-A: first\nA1\x1b[201~\r",
            "Q": "",
        },
        tab_running_when_b_shows=True,
        received_at_the_end={
            "P": "\x1b[200~# wf-A: first\nA1\x1b[201~\r",
            "Q": "\x1b[200~# wf-B: second\nB1\x1b[201~\r",
        },
        tab_exit_code=0,
    )
    return replace(clean, **overrides)


@dataclass(frozen=True)
class Hold:
    received_by_asker: str
    waiting_screen: list
    tab_running_while_waiting: bool
    held_listing: Run
    held_listing_after_r: Run
    tab_running_after_r: bool


def hold(**overrides):
    clean = Hold(
        received_by_asker=(
            "\x1b[200~# wf-A: first\nA1\n"
            "review: held 2 items for recheck; run review held\x1b[201~\r"
        ),
        waiting_screen=["waiting: wf-A: first rechecking 2 items (r releases all)"],
        tab_running_while_waiting=True,
        held_listing=run(stdout="", stderr=""),
        held_listing_after_r=run(stdout="", stderr=""),
        tab_running_after_r=True,
    )
    return replace(clean, **overrides)


@dataclass(frozen=True)
class Race:
    stdouts: list
    exit_codes: list
    review_tabs: int


def race(**overrides):
    clean = Race(
        stdouts=["review: opened\n", "review: queued (2 in queue)\n"],
        exit_codes=[0, 0],
        review_tabs=1,
    )
    return replace(clean, **overrides)


@dataclass(frozen=True)
class Sandbox:
    root: Path
    fake: FakeTerminal

    def env(self, **overrides):
        # nothing of the real environment but PATH: REX_SESSION must not leak in
        base = {
            "PATH": f"{self.root / 'bin'}{os.pathsep}{os.environ['PATH']}",
            "HOME": str(self.root / "home"),
            "REVIEW_TEST_STATE_ROOT": str(self.root / "state" / "rex-review"),
            "REVIEW_FAKE_STATE": str(self.root / "fake.json"),
            "REX_SESSION": SESSION,
            "REX_BLOCK": BLOCK,
            "TERM": "xterm",
        }
        merged = {**base, **overrides}
        return {k: v for k, v in merged.items() if v is not None}


@dataclass(frozen=True)
class ClosedPane:
    saved: dict
    shown: str
    running_before_enter: bool
    exit_code: int


def closed_pane(**overrides):
    clean = ClosedPane(
        saved={"<stamp>-wf-X.md": "# wf-X: Rex review\nT1: cut step 3\n"},
        shown=(
            "review: could not send to pane P; notes saved to <file>. Enter to close."
        ),
        running_before_enter=True,
        exit_code=0,
    )
    return replace(clean, **overrides)


@pytest.fixture
def sandbox(tmp_path):
    # the helper's working directory is a git repository named for the project
    # the tab label shows
    root = tmp_path / PROJECT
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    (root / "home").mkdir()
    (root / "plan.md").write_text("the plan\n")
    (root / "b.md").write_text("the next plan\n")
    bin_dir = root / "bin"
    bin_dir.mkdir()
    shim = bin_dir / "vim"
    shim.write_text(
        f'#!/bin/sh\nexec {shutil.which("vim")} -N -u NONE -i NONE -n "$@"\n'
    )
    shim.chmod(0o755)
    (bin_dir / "python3").symlink_to(sys.executable)
    fake = FakeTerminal(root / "fake.json")
    first_tab = fake.add_session(SESSION)
    fake.put_block_in_tab(SESSION, "P", first_tab)
    fake.put_block_in_tab(SESSION, "Q", first_tab)
    return Sandbox(root=root, fake=fake)


def review_cli(sandbox, *args, cwd=None, **env):
    done = subprocess.run(
        [str(LAUNCHER), *args],
        check=False,
        cwd=cwd or sandbox.root,
        env=sandbox.env(**env),
        capture_output=True,
        text=True,
        timeout=10,
    )
    return Run(done.returncode, done.stdout, done.stderr)


def commit_and_add_worktree(sandbox, name):
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run(
        [*git, "commit", "-q", "--allow-empty", "-m", "init"],
        cwd=sandbox.root,
        check=True,
    )
    worktree = sandbox.root.parent / name
    subprocess.run(
        ["git", "worktree", "add", "-q", "--detach", str(worktree)],
        cwd=sandbox.root,
        check=True,
    )
    return worktree


def labels(sandbox):
    return [tab["label"] for tab in sandbox.fake.tabs(SESSION)]


def review_tab(sandbox):
    return next(
        t for t in sandbox.fake.tabs(SESSION) if t["label"].startswith("review: ")
    )


def unsent_dir(sandbox):
    return sandbox.root / "state" / "rex-review" / "unsent"


def unsent_names(sandbox):
    folder = unsent_dir(sandbox)
    return sorted(f.name for f in folder.iterdir()) if folder.exists() else []


def end_the_review_of_a_closed_pane(sandbox, ending_keys):
    """Open the review, close the asking pane, type notes, end vim, then press Enter."""
    review_cli(sandbox, "open", "plan.md", "--thread", THREAD)
    sandbox.fake.close_block(SESSION, BLOCK)
    tab = review_tab(sandbox)
    # the tab's own block is not the asker's: the message must come from the item
    tab_env = sandbox.env(REX_BLOCK="TAB")
    terminal = TtySession(tab["argv"], tab_env, sandbox.root, columns=WIDE)
    try:
        terminal.wait_for(f"# {THREAD}")
        terminal.send(f"i{NOTES_TYPED}")
        terminal.wait_for(NOTES_TYPED)
        terminal.send(ending_keys)
        terminal.wait_for(f"could not send to pane {BLOCK}")
        terminal.wait_for("Enter to close.")
        seen = terminal.seen()
        running = terminal.running()
        terminal.send("\r")
        exit_code = terminal.wait_exit()
    finally:
        terminal.close()
    sandbox.fake.close_tab(SESSION, tab["id"])
    shown = re.search(r"review: could not send to pane.*?Enter to close\.", seen)
    files = {f: (unsent_dir(sandbox) / f).read_text() for f in unsent_names(sandbox)}
    return ClosedPane(
        saved={
            re.sub(r"\d{8}T\d{6}Z", "<stamp>", name): text
            for name, text in files.items()
        },
        shown=re.sub(
            r"notes saved to \S+\.md\.", "notes saved to <file>.", shown.group(0)
        ),
        running_before_enter=running,
        exit_code=exit_code,
    )


def type_into_the_review_tab(sandbox, ending_keys):
    """What Rex does with the tab: run its argv in a terminal. The human types."""
    tab = review_tab(sandbox)
    terminal = TtySession(tab["argv"], sandbox.env(), sandbox.root)
    try:
        terminal.wait_for(f"# {THREAD}")
        terminal.send(f"i{NOTES_TYPED}")
        terminal.wait_for(NOTES_TYPED)
        terminal.send(ending_keys)
        terminal.wait_exit()
    finally:
        terminal.close()
    sandbox.fake.close_tab(SESSION, tab["id"])


def test_wq_submits_the_notes_and_closes_the_tab(sandbox):
    opened = review_cli(sandbox, "open", "plan.md", "--thread", THREAD)
    tabs_while_open = labels(sandbox)

    type_into_the_review_tab(sandbox, "\x1b:wq\r")

    got = Review(
        opened=opened,
        tabs_while_open=tabs_while_open,
        received=sandbox.fake.received(SESSION, BLOCK),
        tabs_after_close=labels(sandbox),
        unsent_files=unsent_names(sandbox),
    )
    assert got == review()


def test_an_end_call_without_the_tabs_token_is_refused_and_the_humans_save_still_arrives(
    sandbox,
):
    review_cli(sandbox, "open", "plan.md", "--thread", THREAD)
    item_dir = next(
        (sandbox.root / "state" / "rex-review").glob("*/*/item.json")
    ).parent

    attempt = review_cli(sandbox, "end", str(item_dir), "abandoned")
    type_into_the_review_tab(sandbox, "\x1b:wq\r")

    got = Forgery(attempt=attempt, received=sandbox.fake.received(SESSION, BLOCK))
    assert got == forgery()


def test_open_outside_rex_is_refused_and_touches_nothing(sandbox):
    before = sandbox.fake.snapshot()

    got = Refusal(
        run=review_cli(
            sandbox, "open", "plan.md", "--thread", THREAD, REX_SESSION=None
        ),
        fake_state=sandbox.fake.snapshot(),
    )

    assert got == refusal(fake_state=before)


@dataclass(frozen=True)
class Located:
    opened: Run
    tabs: list
    received_by_the_pane_whoami_named: str
    received_by_the_other_pane: str


def test_open_finds_its_session_and_pane_from_rex_whoami_without_the_variables(
    sandbox,
):
    sandbox.fake.set_whoami(SESSION, "Q")

    opened = review_cli(
        sandbox,
        "open",
        "plan.md",
        "--thread",
        THREAD,
        REX_SESSION=None,
        REX_BLOCK=None,
    )
    tabs = labels(sandbox)
    type_into_the_review_tab(sandbox, "\x1b:wq\r")

    got = Located(
        opened=opened,
        tabs=tabs,
        received_by_the_pane_whoami_named=sandbox.fake.received(SESSION, "Q"),
        received_by_the_other_pane=sandbox.fake.received(SESSION, BLOCK),
    )

    assert got == Located(
        opened=run(),
        tabs=["Terminal", "review: proj-bb (1) from S"],
        received_by_the_pane_whoami_named=review().received,
        received_by_the_other_pane="",
    )


def test_q_bang_then_the_next_open_sends_the_abort_notice_exactly_once(sandbox):
    review_cli(sandbox, "open", "plan.md", "--thread", THREAD)
    type_into_the_review_tab(sandbox, "\x1b:q!\r")

    next_open = review_cli(sandbox, "open", "b.md", "--thread", "wf-B: next")

    got = Abort(received=sandbox.fake.received(SESSION, BLOCK), next_open=next_open)

    assert got == abort()


def test_a_vim_hung_up_after_saving_counts_as_an_abort_sent_once(sandbox):
    review_cli(sandbox, "open", "plan.md", "--thread", THREAD)
    tab = review_tab(sandbox)
    terminal = TtySession(tab["argv"], sandbox.env(), sandbox.root)
    try:
        terminal.wait_for(f"# {THREAD}")
        terminal.send(f"i{NOTES_TYPED}")
        terminal.wait_for(NOTES_TYPED)
        terminal.send("\x1b:w\r")
        terminal.wait_for("written")
        # what closing the tab sends to the process: the helper's edit loop, which forwards it to vim
        terminal._process.send_signal(signal.SIGHUP)
        terminal.wait_exit()
    finally:
        terminal.close()
    sandbox.fake.close_tab(SESSION, tab["id"])

    next_open = review_cli(sandbox, "open", "b.md", "--thread", "wf-B: next")

    got = Abort(received=sandbox.fake.received(SESSION, BLOCK), next_open=next_open)
    assert got == abort()


def test_a_vim_hung_up_after_saving_with_the_pane_closed_leaves_the_abort_failure_on_the_next_open(
    sandbox,
):
    review_cli(sandbox, "open", "plan.md", "--thread", THREAD)
    sandbox.fake.close_block(SESSION, BLOCK)
    tab = review_tab(sandbox)
    terminal = TtySession(tab["argv"], sandbox.env(REX_BLOCK="TAB"), sandbox.root)
    try:
        terminal.wait_for(f"# {THREAD}")
        terminal.send(f"i{NOTES_TYPED}")
        terminal.wait_for(NOTES_TYPED)
        terminal.send("\x1b:w\r")
        terminal.wait_for("written")
        terminal._process.send_signal(signal.SIGHUP)
        terminal.wait_exit()
    finally:
        terminal.close()
    sandbox.fake.close_tab(SESSION, tab["id"])

    next_open = review_cli(
        sandbox, "open", "b.md", "--thread", "wf-B: next", REX_BLOCK="Q"
    )

    got = Abort(received=sandbox.fake.received(SESSION, BLOCK), next_open=next_open)
    assert got == abort(
        received="",
        next_open=run(
            stdout="review: opened wf-B: next\n",
            stderr="review: could not send to pane P\n",
        ),
    )


def test_wq_for_a_closed_pane_saves_the_notes_and_shows_where_until_enter(sandbox):
    got = end_the_review_of_a_closed_pane(sandbox, "\x1b:wq\r")

    assert got == closed_pane()


def test_q_bang_for_a_closed_pane_saves_nothing_and_shows_the_abort_failed(sandbox):
    got = end_the_review_of_a_closed_pane(sandbox, "\x1b:q!\r")

    assert got == closed_pane(
        saved={},
        shown="review: could not send to pane P. Enter to close.",
    )


def test_a_queued_request_shows_in_the_same_tab_after_the_first_review_ends(sandbox):
    review_cli(sandbox, "open", "plan.md", "--thread", "wf-A: first")
    second_request = review_cli(
        sandbox, "open", "b.md", "--thread", "wf-B: second", REX_BLOCK="Q"
    )
    tabs_while_queued = labels(sandbox)
    tab = review_tab(sandbox)
    terminal = TtySession(tab["argv"], sandbox.env(REX_BLOCK="TAB"), sandbox.root)
    try:
        terminal.wait_for("# wf-A: first")
        terminal.send("iA1")
        terminal.wait_for("A1")
        terminal.send("\x1b:wq\r")
        terminal.wait_for("# wf-B: second")
        received_when_b_shows = {
            "P": sandbox.fake.received(SESSION, "P"),
            "Q": sandbox.fake.received(SESSION, "Q"),
        }
        tab_running = terminal.running()
        terminal.send("iB1")
        terminal.wait_for("B1")
        terminal.send("\x1b:wq\r")
        tab_exit_code = terminal.wait_exit()
    finally:
        terminal.close()

    got = Queueing(
        second_request=second_request,
        tabs_while_queued=tabs_while_queued,
        received_when_b_shows=received_when_b_shows,
        tab_running_when_b_shows=tab_running,
        received_at_the_end={
            "P": sandbox.fake.received(SESSION, "P"),
            "Q": sandbox.fake.received(SESSION, "Q"),
        },
        tab_exit_code=tab_exit_code,
    )
    assert got == queueing()


def test_two_helpers_started_at_the_same_moment_create_one_tab_and_both_queue(sandbox):
    def start(file, thread, block):
        return subprocess.Popen(
            [str(LAUNCHER), "open", file, "--thread", thread],
            cwd=sandbox.root,
            env=sandbox.env(REX_BLOCK=block),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    processes = [
        start("plan.md", "wf-A: first", "P"),
        start("b.md", "wf-B: second", "Q"),
    ]
    results = [process.communicate(timeout=20) for process in processes]

    got = Race(
        stdouts=sorted(
            re.sub(r"review: (opened|queued) wf-\w: \w+", r"review: \1", out)
            for out, _ in results
        ),
        exit_codes=[process.returncode for process in processes],
        review_tabs=len([t for t in labels(sandbox) if t.startswith("review: ")]),
    )
    assert got == race()


@pytest.mark.parametrize(
    "where",
    ["a worktree named otherwise", "a subdirectory of the checkout"],
)
def test_the_tab_label_names_the_main_checkout_from_a_worktree_or_subdirectory(
    sandbox, where
):
    worktree = commit_and_add_worktree(sandbox, "elsewhere")
    subdirectory = sandbox.root / "home"
    cwd = {
        "a worktree named otherwise": worktree,
        "a subdirectory of the checkout": subdirectory,
    }[where]

    review_cli(
        sandbox, "open", str(sandbox.root / "plan.md"), "--thread", THREAD, cwd=cwd
    )

    assert labels(sandbox) == ["Terminal", "review: proj-bb (1) from S"]


def test_open_outside_a_git_repository_is_refused_and_opens_no_tab(sandbox):
    plain = sandbox.root.parent / "plain"
    plain.mkdir()
    before = sandbox.fake.snapshot()

    got = Refusal(
        run=review_cli(
            sandbox,
            "open",
            str(sandbox.root / "plan.md"),
            "--thread",
            THREAD,
            cwd=plain,
        ),
        fake_state=sandbox.fake.snapshot(),
    )

    assert got == refusal(
        run=run(code=2, stdout="", stderr="review: not in a git repository\n"),
        fake_state=before,
    )


@dataclass(frozen=True)
class WorktreeRequest:
    run: Run
    review_tabs: list


def worktree_request(**overrides):
    clean = WorktreeRequest(
        run=run(stdout="review: queued wf-B: second (2 in queue)\n"),
        review_tabs=["review: proj-bb (2) from S"],
    )
    return replace(clean, **overrides)


def test_a_request_from_a_worktree_queues_behind_the_review_open_from_the_main_checkout(
    sandbox,
):
    worktree = commit_and_add_worktree(sandbox, "elsewhere")
    review_cli(sandbox, "open", "plan.md", "--thread", "wf-A: first")

    second = review_cli(
        sandbox,
        "open",
        str(sandbox.root / "b.md"),
        "--thread",
        "wf-B: second",
        cwd=worktree,
    )

    got = WorktreeRequest(
        run=second,
        review_tabs=[t for t in labels(sandbox) if t.startswith("review: ")],
    )
    assert got == worktree_request()


def test_the_release_key_on_the_waiting_screen_opens_the_held_items(sandbox):
    first = str(sandbox.root / "a.md")
    second = str(sandbox.root / "b.md")
    third = str(sandbox.root / "c.md")
    (sandbox.root / "a.md").write_text("the first plan\n")
    (sandbox.root / "c.md").write_text("the third plan\n")
    review_cli(sandbox, "open", first, "--thread", "wf-A: first")
    review_cli(sandbox, "open", second, "--thread", "wf-B: second")
    review_cli(sandbox, "open", third, "--thread", "wf-C: third")
    tab = review_tab(sandbox)
    terminal = TtySession(tab["argv"], sandbox.env(REX_BLOCK="TAB"), sandbox.root)
    try:
        terminal.wait_for("# wf-A: first")
        terminal.send("iA1")
        terminal.wait_for("A1")
        terminal.send("\x1b:wq\r")
        terminal.wait_for("(r releases all)")
        waiting_screen = sorted(
            set(re.findall(r"waiting: .*?\(r releases all\)", terminal.seen()))
        )
        running_while_waiting = terminal.running()
        held_listing = review_cli(sandbox, "held")
        terminal.send("r")
        terminal.wait_for("# wf-B: second")
        running_after_r = terminal.running()
        held_after_r = review_cli(sandbox, "held")
    finally:
        terminal.close()

    got = Hold(
        received_by_asker=sandbox.fake.received(SESSION, "P"),
        waiting_screen=waiting_screen,
        tab_running_while_waiting=running_while_waiting,
        held_listing=held_listing,
        held_listing_after_r=held_after_r,
        tab_running_after_r=running_after_r,
    )
    assert got == hold(
        held_listing=run(stdout=f"2\twf-B: second\t{second}\n3\twf-C: third\t{third}\n")
    )
