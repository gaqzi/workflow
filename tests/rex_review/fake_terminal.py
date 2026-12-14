"""A fake of the Terminal port, shared by separate processes through one JSON file.

Per decision wf-hvf the fake models only what tests/rex_review/contract
checks against real Rex: tabs that carry a label and the argv they run,
an active tab that opening does not change, a list of a session's tabs,
the bytes a block receives (paste markers, text, then CR), and one failure:
sending to a closed block raises the helper's TerminalError and records
nothing. A tab can be relabeled by id; relabeling a tab that does not exist
raises the same error and changes nothing. Tabs have an order and a pane (block) can be put in a tab, so a tab
can be placed right after the tab that holds a block; placing after a block
that is in no tab, or is closed, raises the same error and changes nothing.
Showing a pane makes the tab that holds the block the session's active
tab. A block that is closed or in no tab raises PaneGone and changes nothing;
that check comes first. Then, when Remote Control has been turned off, it
raises RemoteControlOff and changes nothing. Both are subclasses of the
helper's TerminalError.
Asking whether a pane exists is True when the block is in a tab of the
session and not closed, and False otherwise, an unknown session included.
Every session has a name, the one `rex ls` shows, and it can be asked for by
session id; an unknown session id raises the same error. Finding a review
tab looks through the tabs of every session, in the order the sessions were
first created, and returns the first tab whose label starts with
"review: <project> (", with the session it is in.
Each tab has a focused pane. Opening a review tab creates a pane in it, which
is its focused pane; putting a block in a tab and showing a pane make that block
the tab's focused pane. The active pane is the focused pane of the active tab;
the pane of a tab is the focused pane of that tab. An unknown session or tab
raises the helper's TerminalError. Closed blocks are not modelled for these.
Bytes a process writes to its own terminal are recorded per block, and the
block's program status record is parsed from them: the last OSC 7501 record
wins, a clear record removes it, and the record holds
state, kind, app, id and msg (the base64 decoded as UTF-8). The port's
waiting_marker(thread) and clear_marker() are the helper's bytes.
whoami() answers what the process would learn from `rex whoami --json`:
{"session_id": ..., "block_id": ...}. Until a test calls set_whoami it
answers as a process outside any pane, which rex still answers: both ids are
None (checked by the contract suite). A failing rex whoami is not modelled;
ScriptedTerminal feeds a TerminalError for it.
Nothing else is modelled: no layout inside a tab, no focus changes beyond these.

The state lives in a file because the helper and the vim it starts are
separate processes. The file is created by the first change, never by
reading, so a test can show that a refused command left the state alone.

Observers (tabs, active_tab, received, snapshot) and close_tab,
close_block and turn_remote_control_off are for tests: real Rex closes a tab when its command exits.
"""

import base64
import fcntl
import json
import re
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
    session: str


def _empty_state():
    return {"next_id": 1, "sessions": {}}


class FakeTerminal:
    def __init__(self, state_path):
        self._path = Path(state_path)

    def set_whoami(self, session, block):
        """Test setup: whoami answers the session id and block id, either None."""
        with self._changing() as state:
            state["whoami"] = {"session_id": session, "block_id": block}

    def whoami(self):
        answer = self._read().get("whoami")
        if answer is None:
            return {"session_id": None, "block_id": None}
        return dict(answer)

    def add_session(self, session, name=None):
        """Test setup: a session that already has its first tab, which is active.

        Its name is the one given, else the session id.
        """
        with self._changing() as state:
            known = self._session(state, session)
            if name is not None:
                known["name"] = name
            return known["active"]

    def add_tab(self, session, label):
        """Test setup: a plain tab at the end of the session's tabs."""
        with self._changing() as state:
            tab_id = self._new_id(state)
            known = self._session(state, session)
            known["tabs"].append({"id": tab_id, "label": label, "argv": []})
            return tab_id

    def put_block_in_tab(self, session, block, tab_id):
        """Test setup: the block is a pane of the tab."""
        with self._changing() as state:
            known = self._session(state, session)
            known["panes"][block] = tab_id
            known["focus"][tab_id] = block

    def open_review_tab(self, session, label, argv):
        with self._changing() as state:
            tab_id = self._new_id(state)
            known = self._session(state, session)
            known["tabs"].append({"id": tab_id, "label": label, "argv": list(argv)})
            block = f"pane-{tab_id}"
            known["panes"][block] = tab_id
            known["focus"][tab_id] = block
            return tab_id

    def find_review_tab(self, project):
        prefix = f"{REVIEW_PREFIX}{project} ("
        for session, known in self._read()["sessions"].items():
            for tab in known["tabs"]:
                if tab["label"].startswith(prefix):
                    return Tab(tab["id"], tab["label"], session)
        return None

    def waiting_marker(self, thread):
        # imported late, as in send_notes_to_asker
        from rex_review.scripts import load_helper

        return load_helper().waiting_marker_bytes(thread)

    def clear_marker(self):
        # imported late, as in send_notes_to_asker
        from rex_review.scripts import load_helper

        return load_helper().clear_marker_bytes()

    def write_to_terminal(self, session, block, data):
        """Test setup: a process in the block writes the bytes to its own terminal."""
        with self._changing() as state:
            blocks = self._session(state, session)["written"]
            blocks[block] = blocks.get(block, "") + data

    def program_status(self, session, block):
        """The block's program status record, or None when it has none."""
        known = self._read()["sessions"].get(session)
        written = known["written"].get(block, "") if known else ""
        record = None
        for body in re.findall(r"\x1b\]7501;(.*?)\x1b\\", written):
            fields = dict(part.split("=", 1) for part in body.split(":"))
            if fields["state"] == "clear":
                record = None
            else:
                msg = base64.b64decode(fields["msg"]).decode("utf-8")
                record = {**fields, "msg": msg}
        return record

    def session_name(self, session):
        known = self._read()["sessions"].get(session)
        if known is None:
            # imported late, as in send_notes_to_asker
            from rex_review.scripts import load_helper

            raise load_helper().TerminalError(
                f"rex ls failed: session {session!r} not found"
            )
        return known["name"]

    def label_tab(self, session, tab_id, label):
        with self._changing() as state:
            known = self._session(state, session)
            tab = next((t for t in known["tabs"] if t["id"] == tab_id), None)
            if tab is None:
                # imported late, as in send_notes_to_asker
                from rex_review.scripts import load_helper

                raise load_helper().TerminalError(
                    f"rex window rename failed: window target {tab_id!r} not found"
                )
            tab["label"] = label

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

    def place_tab_after_asker(self, session, block, tab_id):
        with self._changing() as state:
            known = self._session(state, session)
            asker_tab = known["panes"].get(block)
            if block in known["closed"] or asker_tab is None:
                # imported late, as in send_notes_to_asker
                from rex_review.scripts import load_helper

                raise load_helper().TerminalError(
                    f"rex block inspect failed: block target {block!r} not found"
                )
            moving = next(t for t in known["tabs"] if t["id"] == tab_id)
            others = [t for t in known["tabs"] if t["id"] != tab_id]
            at = next(i for i, t in enumerate(others) if t["id"] == asker_tab)
            known["tabs"] = others[: at + 1] + [moving] + others[at + 1 :]

    def show_pane(self, session, block):
        with self._changing() as state:
            known = self._session(state, session)
            tab_id = known["panes"].get(block)
            if block in known["closed"] or tab_id is None:
                # imported late, as in send_notes_to_asker
                from rex_review.scripts import load_helper

                raise load_helper().PaneGone(
                    f"rex block inspect failed: block target {block!r} not found"
                )
            if state.get("remote_control_off"):
                from rex_review.scripts import load_helper

                raise load_helper().RemoteControlOff(
                    "rex do failed: Rex.app is not accepting actions"
                )
            known["active"] = tab_id
            known["focus"][tab_id] = block

    def active_pane(self, session):
        known = self._known(session, "rex session inspect")
        return self._focused(known, known["active"])

    def tab_pane(self, session, tab_id):
        known = self._known(session, "rex window inspect")
        return self._focused(known, tab_id)

    def pane_exists(self, session, block):
        known = self._read()["sessions"].get(session)
        return (
            known is not None
            and block in known["panes"]
            and block not in known["closed"]
        )

    def turn_remote_control_off(self):
        """Test setup: showing a pane fails (after the pane check) and changes nothing."""
        with self._changing() as state:
            state["remote_control_off"] = True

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
                "name": session,
                "active": first,
                "tabs": [{"id": first, "label": INITIAL_LABEL, "argv": []}],
                "received": {},
                "written": {},
                "closed": [],
                "panes": {},
                "focus": {},
            }
        return state["sessions"][session]

    def _known(self, session, command):
        known = self._read()["sessions"].get(session)
        if known is None:
            # imported late, as in send_notes_to_asker
            from rex_review.scripts import load_helper

            raise load_helper().TerminalError(
                f"{command} failed: session {session!r} not found"
            )
        return known

    def _focused(self, known, tab_id):
        block = known["focus"].get(tab_id)
        if block is None:
            # imported late, as in send_notes_to_asker
            from rex_review.scripts import load_helper

            raise load_helper().TerminalError(
                f"rex window inspect failed: window target {tab_id!r} not found"
            )
        return block
