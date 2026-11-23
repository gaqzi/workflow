"""The two worlds the Terminal contract suite runs in.

A world is a terminal under test plus the observers the contract needs and
cannot get from the port: the session's active tab and what a block received.

FakeWorld is checked on every run. RexWorld builds a real Rex session and
real blocks through the rex CLI. It has NEVER been run: it is written from
`rex skill show` and `rex <cmd> -h`, and the JSON keys it reads are guesses
the real-rex run (wf-61gh, wf-cj8y) must confirm. It only runs under
under the needs_rex marker: tests/rex_review/conftest.py skips those cases
unless REX_REVIEW_REAL_REX=1.
"""

import json
import subprocess
import sys
import time
import uuid

from rex_review.fake_terminal import FakeTerminal
from rex_review.scripts import load_helper

ASKER = "P"
OTHER_BLOCK = "Q"
OTHER_SESSION = "T"
SESSION = "S"
REVIEW_ARGV = ["sleep", "300"]
EXITING_ARGV = ["true"]


class FakeWorld:
    session = SESSION
    other_session = OTHER_SESSION
    asker = ASKER
    other_block = OTHER_BLOCK

    def __init__(self, tmp_path):
        self.fake = FakeTerminal(tmp_path / "fake.json")
        self.fake.add_session(SESSION)
        self.fake.add_session(OTHER_SESSION)
        self.terminal = self.fake

    def active_tab(self, session):
        return self.fake.active_tab(session)

    def received(self, block):
        return self.fake.received(SESSION, block)

    def close_block(self, block):
        self.fake.close_block(SESSION, block)

    def open_review_tab_whose_command_exits(self, label):
        """The fake closes the tab at once, as Rex does when the command exits."""
        tab_id = self.fake.open_review_tab(SESSION, label, REVIEW_ARGV)
        self.fake.close_tab(SESSION, tab_id)

    def close(self):
        pass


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
    """UNRUN. A real Rex session whose blocks record the bytes they receive."""

    other_session = None

    def __init__(self, tmp_path):
        self._tmp = tmp_path
        recorder = tmp_path / "recorder.py"
        recorder.write_text(RECORDER)
        self._recorder = recorder
        self.terminal = load_helper().RexTerminal()
        created = self._json(
            "new",
            f"contract-{uuid.uuid4().hex[:8]}",
            "--window",
            "Terminal",
            "--shell=none",
            "--json",
            "--",
            *self._record(ASKER),
        )
        self.session = created["session_id"]
        self._blocks = {ASKER: created["initial_windows"][0]["block_ids"][0]}
        other_block = self._json(
            "split",
            "-s",
            self.session,
            "-b",
            self._blocks[ASKER],
            "--split=below",
            "--focus=false",
            "--shell=none",
            "--json",
            "--",
            *self._record(OTHER_BLOCK),
        )
        self._blocks[OTHER_BLOCK] = other_block["block_ids"][0]
        other = self._json(
            "new",
            f"contract-{uuid.uuid4().hex[:8]}",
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

    def open_review_tab_whose_command_exits(self, label):
        """UNRUN. Opens a review tab running `true`, and waits for Rex to close it."""
        self.terminal.open_review_tab(self.session, label, EXITING_ARGV)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if self.terminal.find_review_tab(self.session) is None:
                return
            time.sleep(0.1)

    def close_block(self, block):
        """Closes the block."""
        subprocess.run(["rex", "block", "close", "-s", self.session, block], check=True)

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
