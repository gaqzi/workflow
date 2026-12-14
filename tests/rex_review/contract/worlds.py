"""The two worlds the Terminal contract suite runs in.

A world is a terminal under test plus the observers the contract needs and
cannot get from the port: the session's active tab, what a block received,
and the order of the session's tabs by label.

Both worlds start a session S with tabs Terminal (holding Q), W2 (holding the
asker P) and W3, in that order, and a second session T. Each session has
a name, as `rex ls` shows it: session_title and other_session_title.

FakeWorld is checked on every run. RexWorld builds a real Rex session and
real blocks through the rex CLI. It only runs under the needs_rex marker:
tests/rex_review/conftest.py skips those cases unless REX_REVIEW_REAL_REX=1.

Run against real Rex at feature head 374218b (stories up to wf-dylq.1; 11
needs_rex cases passed). That run confirmed:
- RexTerminal.open_review_tab: `rex window new -s S LABEL --focus=false --json
  -- ARGV`, and the window_id key of its JSON.
- RexTerminal.find_review_tab (then per session): `rex window ls -s S --json`,
  and its window_id and label keys.
- RexTerminal.send_notes_to_asker: `rex send -s S -b B` with the paste on stdin,
  then `rex send-key -s S -b B enter`.
- RexWorld setup: `rex new NAME --window Terminal --shell=none --json -- CMD`
  (session_id, initial_windows[0].block_ids[0]), `rex split -s S -b B
  --split=below --focus=false --shell=none --json -- CMD` (block_ids[0]),
  `rex new NAME --window Terminal --json` (session_id), `rex session inspect
  S --json` (active_window_id), `rex kill`.

The first feature-end run with Remote Control on (ruling wf-cj8y) failed on the
spellings below (37 failed, 15 passed, 2 skipped). After they were fixed, the
next run passed 52 needs_rex cases, with the 2 Remote Control off cases
skipped:
- `rex ls --json` names a session by `label`, not `name`.
- `rex block inspect` and `rex block close` take the block as an argument
  (`-s S B`), not `-b`.
- `rex window ls --json` is the session object, with the tabs under
  `windows`; `rex block call -s S -b B program_status` answers
  `{"records": [...]}`, empty when the block has none.
- The writer block of RexWorld has a tab of its own, W4, which tab_order leaves
  out because FakeWorld's writer is the asker's block.

The whoami cases ran against real Rex at b077c79 (`rex whoami --json` run with
REX_BLOCK set to the asker block and REX_SESSION unset, then with neither set,
as outside any pane: the answer has session_id and block_id, and with no
variable set it exits 0 with neither key). Still unrun against real Rex: the
Remote Control off cases ("not accepting actions").

Remote Control cannot be toggled from the CLI. To run the Remote Control off
cases against real Rex, turn it off by hand in Rex Settings, under Rex Server,
and run: REX_REVIEW_REAL_REX=1 REX_REVIEW_REMOTE_CONTROL_OFF=1 script/test
--include=rex_review -k "remote_control". A real-rex run with Remote Control
on omits the second variable; the off cases then skip.
"""

REMOTE_CONTROL_OFF_VAR = "REX_REVIEW_REMOTE_CONTROL_OFF"


def remote_control_is_off():
    return os.environ.get(REMOTE_CONTROL_OFF_VAR) == "1"


import json
import os
import subprocess
import sys
import time
import uuid

import pytest

from rex_review.fake_terminal import FakeTerminal
from rex_review.scripts import load_helper

ASKER = "P"
OTHER_BLOCK = "Q"
WRITER_TAB = "W4"  # real Rex only: the fake writes in the asker block
OTHER_SESSION = "T"
SESSION = "S"
UNKNOWN_BLOCK = "no-such-block"
UNKNOWN_TAB = "no-such-tab"
UNKNOWN_SESSION = "no-such-session"
SESSION_TITLE = "planning"
OTHER_SESSION_TITLE = "build"
PROJECT = "proj"
REVIEW_ARGV = ["sleep", "300"]
EXITING_ARGV = ["true"]


class FakeWorld:
    session = SESSION
    other_session = OTHER_SESSION
    asker = ASKER
    writer = ASKER
    other_block = OTHER_BLOCK
    unknown_block = UNKNOWN_BLOCK
    unknown_tab = UNKNOWN_TAB
    unknown_session = UNKNOWN_SESSION
    session_title = SESSION_TITLE
    other_session_title = OTHER_SESSION_TITLE

    def __init__(self, tmp_path):
        self.fake = FakeTerminal(tmp_path / "fake.json")
        first = self.fake.add_session(SESSION, SESSION_TITLE)
        self.fake.put_block_in_tab(SESSION, OTHER_BLOCK, first)
        second = self.fake.add_tab(SESSION, "W2")
        self.asker_tab = second
        self.fake.add_tab(SESSION, "W3")
        self.fake.put_block_in_tab(SESSION, ASKER, second)
        self.fake.add_session(OTHER_SESSION, OTHER_SESSION_TITLE)
        self.terminal = self.fake

    def active_tab(self, session):
        return self.fake.active_tab(session)

    def received(self, block):
        return self.fake.received(SESSION, block)

    def tab_order(self):
        return [tab["label"] for tab in self.fake.tabs(SESSION)]

    def close_block(self, block):
        self.fake.close_block(SESSION, block)

    def write_to_terminal(self, data):
        """A process in the writer block writes the bytes to its own terminal."""
        self.fake.write_to_terminal(SESSION, self.writer, data)

    def program_status(self):
        """The writer block's program status record, or None."""
        return self.fake.program_status(SESSION, self.writer)

    def turn_remote_control_off(self):
        self.fake.turn_remote_control_off()

    def require_remote_control_on(self):
        pass

    def open_review_tab_whose_command_exits(self, label):
        """The fake closes the tab at once, as Rex does when the command exits."""
        tab_id = self.fake.open_review_tab(SESSION, label, REVIEW_ARGV)
        self.fake.close_tab(SESSION, tab_id)

    def terminal_in_the_asker_pane(self):
        """A terminal whose process runs in the asker block, as `rex whoami` sees it."""
        self.fake.set_whoami(SESSION, ASKER)
        return self.fake

    def terminal_outside_any_pane(self):
        """A terminal whose process runs in no pane, which rex whoami still answers."""
        self.fake.set_whoami(None, None)
        return self.fake

    def close(self):
        pass


WRITER = """\
import os, sys
while True:
    with open(sys.argv[1], "rb") as pipe:
        data = pipe.read()
    os.write(1, data)
"""

RECORDER = """\
import os, sys, tty
tty.setraw(0)
with open(sys.argv[1], "wb", buffering=0) as out:
    while True:
        data = os.read(0, 4096)
        if not data:
            break
        out.write(data)
"""


class RexWorld:
    """A real Rex session whose blocks record the bytes they receive.

    Its setup, active_tab, received and close ran at 374218b (see the module
    docstring); the rest is UNRUN. The active pane and a tab's pane are read through the port
    (`rex session inspect` .active_window_id, `rex window inspect`
    .focused_block_id); the world assumes the session's first tab, holding Q, is
    active and that Q is its focused block.
    """

    other_session = None
    unknown_block = UNKNOWN_BLOCK
    unknown_tab = UNKNOWN_TAB
    unknown_session = UNKNOWN_SESSION

    def __init__(self, tmp_path):
        self._tmp = tmp_path
        recorder = tmp_path / "recorder.py"
        recorder.write_text(RECORDER)
        self._recorder = recorder
        writer = tmp_path / "writer.py"
        writer.write_text(WRITER)
        self._writer = writer
        self._pipe = tmp_path / "writer.pipe"
        os.mkfifo(self._pipe)
        self.terminal = load_helper().RexTerminal()
        # UNRUN: the name given to `rex new` is assumed to be what `rex ls --json`
        # shows as "name"
        self.session_title = f"contract-{uuid.uuid4().hex[:8]}"
        self.other_session_title = f"contract-{uuid.uuid4().hex[:8]}"
        created = self._json(
            "new",
            self.session_title,
            "--window",
            "Terminal",
            "--shell=none",
            "--json",
            "--",
            *self._record(OTHER_BLOCK),
        )
        self.session = created["session_id"]
        self._blocks = {OTHER_BLOCK: created["initial_windows"][0]["block_ids"][0]}
        # UNRUN: the shape of `rex window new --json` (block_ids) is a guess
        second = self._json(
            "window",
            "new",
            "-s",
            self.session,
            "W2",
            "--focus=false",
            "--shell=none",
            "--json",
            "--",
            *self._record(ASKER),
        )
        self._blocks[ASKER] = second["block_ids"][0]
        self.asker_tab = second["window_id"]
        self._json("window", "new", "-s", self.session, "W3", "--focus=false", "--json")
        # UNRUN: a block whose process copies what it reads from a pipe to its own
        # terminal, so a test can have "a process in a block" write bytes
        third = self._json(
            "window",
            "new",
            "-s",
            self.session,
            WRITER_TAB,
            "--focus=false",
            "--shell=none",
            "--json",
            "--",
            sys.executable,
            str(self._writer),
            str(self._pipe),
        )
        self.writer = third["block_ids"][0]
        other = self._json(
            "new",
            self.other_session_title,
            "--window",
            "Terminal",
            "--json",
        )
        self.other_session = other["session_id"]
        self.asker = self._blocks[ASKER]
        self.other_block = self._blocks[OTHER_BLOCK]
        self._names = {v: k for k, v in self._blocks.items()}
        self._wait_for_recorders()

    def active_tab(self, session):
        return self._json("session", "inspect", session, "--json")["active_window_id"]

    def received(self, block):
        path = self._tmp / f"{self._names[block]}.bytes"
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline and not path.read_bytes():
            time.sleep(0.05)
        return path.read_bytes().decode()

    def write_to_terminal(self, data):
        """The writer block's process writes the bytes to its own terminal."""
        with open(self._pipe, "wb") as pipe:
            pipe.write(data.encode())
        time.sleep(0.5)

    def program_status(self):
        """`rex block call program_status` of the writer block, or None.

        The answer is {"records": [...]}; a record has state, kind, app, id and msg.
        """
        answer = self._json(
            "block", "call", "-s", self.session, "-b", self.writer, "program_status"
        )
        records = answer["records"]
        if not records:
            return None
        record = records[0]
        return {k: record[k] for k in ("state", "kind", "app", "id", "msg")}

    def tab_order(self):
        """The labels of `rex window ls --json` in tab order, without the writer's tab."""
        listed = self._json("window", "ls", "-s", self.session, "--json")
        labels = [w["label"] for w in listed["windows"]]
        return [label for label in labels if label != WRITER_TAB]

    def open_review_tab_whose_command_exits(self, label):
        """Opens a review tab running `true`, and waits for Rex to close it.

        Ran at 374218b with find_review_tab asking by session, and in the run
        after ruling wf-cj8y with the project lookup it uses now.
        """
        self.terminal.open_review_tab(self.session, label, EXITING_ARGV)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if self.terminal.find_review_tab(PROJECT) is None:
                return
            time.sleep(0.1)

    def close_block(self, block):
        """Closes the block."""
        subprocess.run(["rex", "block", "close", "-s", self.session, block], check=True)

    def turn_remote_control_off(self):
        if remote_control_is_off():
            return
        pytest.skip(
            f"Remote Control is on: turn Remote Control off by hand in Rex "
            f"Settings, under Rex Server, and run with {REMOTE_CONTROL_OFF_VAR}=1"
        )

    def require_remote_control_on(self):
        if remote_control_is_off():
            pytest.skip("Remote Control is off for this run")

    def terminal_in_the_asker_pane(self):
        """RexTerminal whose child processes have only REX_BLOCK, the asker's."""
        return load_helper().RexTerminal(
            run=self._run_in_env({"REX_BLOCK": self.asker})
        )

    def terminal_outside_any_pane(self):
        """RexTerminal whose child processes have neither REX_BLOCK nor REX_SESSION."""
        return load_helper().RexTerminal(run=self._run_in_env({}))

    def _run_in_env(self, pane_variables):
        env = {
            k: v for k, v in os.environ.items() if k not in ("REX_BLOCK", "REX_SESSION")
        }
        env.update(pane_variables)
        helper = load_helper()

        def run(argv, stdin=None):
            done = subprocess.run(
                argv, input=stdin, capture_output=True, text=True, check=False, env=env
            )
            return helper.RunResult(done.returncode, done.stdout, done.stderr)

        return run

    def close(self):
        subprocess.run(["rex", "kill", self.session, self.other_session], check=False)

    def _record(self, name):
        return [sys.executable, str(self._recorder), str(self._tmp / f"{name}.bytes")]

    def _wait_for_recorders(self):
        deadline = time.monotonic() + 10
        paths = [self._tmp / f"{name}.bytes" for name in (ASKER, OTHER_BLOCK)]
        while time.monotonic() < deadline and not all(p.exists() for p in paths):
            time.sleep(0.05)

    def _json(self, *args):
        done = subprocess.run(
            ["rex", *args], check=True, capture_output=True, text=True
        )
        return json.loads(done.stdout)
