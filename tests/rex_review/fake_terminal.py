"""A fake of the Terminal port, shared by separate processes through one JSON file.

Per decision wf-hvf the fake models only what tests/rex_review/contract
checks against real Rex: tabs that carry a label and the argv they run,
an active tab that opening does not change, a list of a session's tabs,
the bytes a block receives (paste markers, text, then CR), and one failure:
sending to a closed block raises the helper's TerminalError and records
nothing. Nothing else is modelled: no panes, no focus changes.

The state lives in a file because the helper and the vim it starts are
separate processes. The file is created by the first change, never by
reading, so a test can show that a refused command left the state alone.

Observers (tabs, active_tab, received, snapshot) and close_tab and
close_block are for tests: real Rex closes a tab when its command exits.
"""

import fcntl
import json
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

PASTE_START = "\x1b[200~"
PASTE_END = "\x1b[201~"
REVIEW_PREFIX = "review: "
INITIAL_LABEL = "Terminal"


@dataclass(frozen=True)
class Tab:
    id: str
    label: str


def _empty_state():
    return {"next_id": 1, "sessions": {}}


class FakeTerminal:
    def __init__(self, state_path):
        self._path = Path(state_path)

    def add_session(self, session):
        """Test setup: a session that already has its first tab, which is active."""
        with self._changing() as state:
            return self._session(state, session)["active"]

    def open_review_tab(self, session, label, argv):
        with self._changing() as state:
            tab_id = self._new_id(state)
            known = self._session(state, session)
            known["tabs"].append({"id": tab_id, "label": label, "argv": list(argv)})
            return tab_id

    def find_review_tab(self, session):
        known = self._read()["sessions"].get(session)
        for tab in known["tabs"] if known else []:
            if tab["label"].startswith(REVIEW_PREFIX):
                return Tab(tab["id"], tab["label"])
        return None

    def send_notes_to_asker(self, session, block, text):
        with self._changing() as state:
            known = self._session(state, session)
            if block in known["closed"]:
                # imported late: the helper is loaded once per process, so
                # this is the class the helper catches
                from rex_review.scripts import load_helper

                raise load_helper().TerminalError(
                    f"rex send failed: block target {block!r} not found"
                )
            blocks = known["received"]
            blocks[block] = (
                blocks.get(block, "") + PASTE_START + text + PASTE_END + "\r"
            )

    def tabs(self, session):
        known = self._read()["sessions"].get(session)
        return known["tabs"] if known else []

    def active_tab(self, session):
        known = self._read()["sessions"].get(session)
        return known["active"] if known else None

    def received(self, session, block):
        known = self._read()["sessions"].get(session)
        return known["received"].get(block, "") if known else ""

    def close_tab(self, session, tab_id):
        with self._changing() as state:
            known = self._session(state, session)
            known["tabs"] = [t for t in known["tabs"] if t["id"] != tab_id]
            if known["active"] == tab_id:
                known["active"] = known["tabs"][0]["id"] if known["tabs"] else None

    def close_block(self, session, block):
        """Test setup: the block is gone; sending to it fails and records nothing."""
        with self._changing() as state:
            self._session(state, session)["closed"].append(block)

    def snapshot(self):
        """The whole state, or None when nothing ever changed it."""
        return json.loads(self._path.read_text()) if self._path.exists() else None

    def _read(self):
        return self.snapshot() or _empty_state()

    @contextmanager
    def _changing(self):
        with open(str(self._path) + ".lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            state = self._read()
            yield state
            self._path.write_text(json.dumps(state))

    def _new_id(self, state):
        tab_id = f"w{state['next_id']}"
        state["next_id"] += 1
        return tab_id

    def _session(self, state, session):
        if session not in state["sessions"]:
            first = self._new_id(state)
            state["sessions"][session] = {
                "active": first,
                "tabs": [{"id": first, "label": INITIAL_LABEL, "argv": []}],
                "received": {},
                "closed": [],
            }
        return state["sessions"][session]
