"""Resources only: the fake ccli on PATH, the script runner, real ccli for the contract run.

Requesting real_ccli is the only way into the real-ccli run: the case is
marked `slow` automatically, never by hand.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import ccli_recorded
import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "script" / "session-cost"
MODEL = "claude-opus-5-5"
SANDBOX_DB_ERROR = "unable to open database file (14)"


class FakeCcli:
    """The fake on PATH plus the transcript it points at; `serve` swaps what it answers."""

    def __init__(self, root):
        self.root = root
        self.bin = root / "bin"
        self.data = root / "data"
        self.transcript = root / "main.jsonl"
        self.bin.mkdir(parents=True)
        self.data.mkdir()
        ccli = self.bin / "ccli"
        ccli.write_text(
            f"#!{sys.executable}\n"
            + (Path(__file__).parent / "fake_ccli.py").read_text()
        )
        ccli.chmod(0o755)
        # pins the script's `#!/usr/bin/env python3` to the session's interpreter
        (self.bin / "python3").symlink_to(sys.executable)
        unknown_err, unknown_exit = ccli_recorded.recorded_unknown()
        (self.data / "unknown.err").write_text(unknown_err)
        (self.data / "unknown.exit").write_text(str(unknown_exit))
        self.serve()

    def serve(self, show=None, log=None, transcript_model=MODEL, agent_models=None):
        """Answer with the given JSON (default: the recorded session), transcripts rewritten into tmp.

        The main entry reads main.jsonl on `transcript_model`; each subagent
        entry gets its own file on `agent_models[agent_id]`, else the main model.
        """
        agent_models = agent_models or {}
        show = ccli_recorded.recorded_show() if show is None else show
        log = ccli_recorded.recorded_log() if log is None else log
        self.transcript.write_text(self._line(transcript_model))
        for entry in show["files"]:
            entry["path"] = str(self.transcript)
            if entry["kind"] == "subagent":
                path = self.root / f"agent-{entry['agent_id']}.jsonl"
                path.write_text(
                    self._line(agent_models.get(entry["agent_id"], transcript_model))
                )
                entry["path"] = str(path)
        log["path"] = str(self.transcript)
        (self.data / "show.json").write_text(json.dumps(show))
        (self.data / "log.json").write_text(json.dumps(log))

    @staticmethod
    def _line(model):
        return json.dumps({"type": "assistant", "message": {"model": model}}) + "\n"

    def run(self, *args):
        env = {
            **os.environ,
            "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}",
            "FAKE_CCLI_DIR": str(self.data),
            "FLAKE_DEV_SHELL": "skills-private",
        }
        return subprocess.run(
            [str(SCRIPT), *args], env=env, check=False, capture_output=True, text=True
        )


@pytest.fixture
def fake_ccli_on_path(tmp_path):
    return FakeCcli(tmp_path / "fake-ccli")


@pytest.fixture(scope="session")
def real_ccli():
    """Real ccli, or a skip when it is absent or cannot open its database.

    Returns a session id from the real database. Requesting this fixture is
    the only way into the real-ccli run: it marks the case `slow` automatically.
    """
    if shutil.which("ccli") is None:
        pytest.skip("ccli is not on PATH")
    done = subprocess.run(
        ["ccli", "sessions", "-n", "1", "--json"],
        check=False,
        capture_output=True,
        text=True,
    )
    if SANDBOX_DB_ERROR in done.stderr:
        pytest.skip(f"real ccli cannot run here: {SANDBOX_DB_ERROR}")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)["sessions"][0]["id"]


def pytest_collection_modifyitems(items):
    for item in items:
        if "real_ccli" in item.fixturenames:
            item.add_marker(pytest.mark.slow)
