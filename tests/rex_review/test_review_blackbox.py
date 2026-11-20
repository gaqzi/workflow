"""Black-box: the real helper, real vim, a fake terminal. The story's pair.

Why the file is small: the epic's pair is ":wq submits the notes" end to end
and the REX_SESSION refusal. The refusal table, the message building, the
state and the quit table are proven in the layers beneath (unit, sociable and
the vim script tests); one more end-to-end case, ":q! then the next open
sends the abort notice exactly once", covers the wiring those cannot: vim's
own call to the helper reaching the same state the next command reads.

What is real: the helper's code (run through tests/rex_review/run_helper.py,
which only swaps RexTerminal for the fake), the `review edit` that execs vim,
review.vim, and vim in a pseudo-terminal that the test types into.
What is faked: only the terminal port, whose state file all processes share.

The `vim` on PATH is a shim: the helper runs plain `vim`, and the shim adds
-N -u NONE -i NONE -n so the machine's vimrc, plugins and swap files cannot
change the result. A python3 shim makes the launcher's shebang use the
interpreter that runs the suite.
"""

import os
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

LAUNCHER = Path(__file__).parent / "run_helper.py"
THREAD = "wf-X: Rex review"
SESSION = "S"
BLOCK = "P"
NOTES_TYPED = "T1: cut step 3"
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


def review(**overrides):
    clean = Review(
        opened=run(),
        tabs_while_open=["Terminal", "review: open"],
        received="\x1b[200~# wf-X: Rex review\nT1: cut step 3\x1b[201~\r",
        tabs_after_close=["Terminal"],
    )
    return replace(clean, **overrides)


@dataclass(frozen=True)
class Refusal:
    run: Run
    fake_state: object


def refusal(**overrides):
    clean = Refusal(
        run=run(
            code=1, stdout="", stderr="review: not inside Rex (REX_SESSION is unset)\n"
        ),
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
class Sandbox:
    root: Path
    fake: FakeTerminal

    def env(self, **overrides):
        # nothing of the real environment but PATH: REX_SESSION must not leak in
        base = {
            "PATH": f"{self.root / 'bin'}{os.pathsep}{os.environ['PATH']}",
            "HOME": str(self.root / "home"),
            "XDG_STATE_HOME": str(self.root / "state"),
            "REVIEW_FAKE_STATE": str(self.root / "fake.json"),
            "REX_SESSION": SESSION,
            "REX_BLOCK": BLOCK,
            "TERM": "xterm",
        }
        merged = {**base, **overrides}
        return {k: v for k, v in merged.items() if v is not None}


@pytest.fixture
def sandbox(tmp_path):
    (tmp_path / "home").mkdir()
    (tmp_path / "plan.md").write_text("the plan\n")
    (tmp_path / "b.md").write_text("the next plan\n")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    shim = bin_dir / "vim"
    shim.write_text(
        f'#!/bin/sh\nexec {shutil.which("vim")} -N -u NONE -i NONE -n "$@"\n'
    )
    shim.chmod(0o755)
    (bin_dir / "python3").symlink_to(sys.executable)
    return Sandbox(root=tmp_path, fake=FakeTerminal(tmp_path / "fake.json"))


def review_cli(sandbox, *args, **env):
    done = subprocess.run(
        [str(LAUNCHER), *args],
        check=False,
        cwd=sandbox.root,
        env=sandbox.env(**env),
        capture_output=True,
        text=True,
        timeout=10,
    )
    return Run(done.returncode, done.stdout, done.stderr)


def labels(sandbox):
    return [tab["label"] for tab in sandbox.fake.tabs(SESSION)]


def review_tab(sandbox):
    return next(
        t for t in sandbox.fake.tabs(SESSION) if t["label"].startswith("review: ")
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
    )
    assert got == review()


def test_open_outside_rex_is_refused_and_touches_nothing(sandbox):
    got = Refusal(
        run=review_cli(
            sandbox, "open", "plan.md", "--thread", THREAD, REX_SESSION=None
        ),
        fake_state=sandbox.fake.snapshot(),
    )

    assert got == refusal()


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
        # what closing the tab sends to the process; the session's process is vim itself
        terminal._process.send_signal(signal.SIGHUP)
        terminal.wait_exit()
    finally:
        terminal.close()
    sandbox.fake.close_tab(SESSION, tab["id"])

    next_open = review_cli(sandbox, "open", "b.md", "--thread", "wf-B: next")

    got = Abort(received=sandbox.fake.received(SESSION, BLOCK), next_open=next_open)
    assert got == abort()
