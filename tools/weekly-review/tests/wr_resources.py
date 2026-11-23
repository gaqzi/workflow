"""Resources only: hand-written collaborators for cli.main, and a temp repo to run the script in.

Fakes carry no default answers: each is built with the answer the test wants
(`answering`, `refusing`, `unreachable`). Project is the black-box harness:
a temp git repo, a temp HOME, and the fake bd from tests/project_setup on PATH.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "script" / "weekly-review"
FAKE_BD = REPO_ROOT / "tests" / "project_setup" / "fake_bd.py"


def refusal(message, code):
    """The one place that builds a Refusal: Refusal(message, code)."""
    from weekly_review.shape import Refusal

    return Refusal(message, code)


class FakeBd:
    def __init__(self, outcome):
        self._outcome = outcome

    @classmethod
    def answering(cls, records):
        return cls(lambda: records)

    @classmethod
    def refusing(cls, refused):
        def refuse():
            raise refused

        return cls(refuse)

    @classmethod
    def unreachable(cls):
        def fail():
            raise AssertionError("bd was read, but this case never reaches it")

        return cls(fail)

    def read_records(self):
        return self._outcome()


class FakeStore:
    """A directory of pages held in a dict; `files` is what is on disk now."""

    def __init__(self, files, reachable):
        self.files = dict(files)
        self._reachable = reachable

    @classmethod
    def holding(cls, files):
        return cls(files, True)

    @classmethod
    def unreachable(cls):
        return cls({}, False)

    def _reach(self):
        assert self._reachable, "the store was used, but this case never reaches it"

    def page_names(self):
        self._reach()
        return list(self.files)

    def write_page(self, name, text):
        self._reach()
        self.files[name] = text


class Project:
    """A temp git repo with files committed, a temp HOME, fake bd and python3 on PATH."""

    def __init__(self, root):
        self.root = root / "repo"
        self.home = root / "home"
        self.bin = root / "bin"
        self.records = root / "records.jsonl"
        self.pages_dir = self.root / "tmp" / "weekly-review"
        for directory in (self.root, self.home, self.bin):
            directory.mkdir(parents=True)
        bd = self.bin / "bd"
        bd.write_text(f"#!{sys.executable}\n" + FAKE_BD.read_text())
        bd.chmod(0o755)
        # pins the script's `#!/usr/bin/env python3` to the session's interpreter
        (self.bin / "python3").symlink_to(sys.executable)
        self.records.write_text("")
        (self.root / "README.md").write_text("a repo\n")
        for command in (
            ["git", "init", "-q"],
            ["git", "add", "README.md"],
            ["git", "commit", "-q", "-m", "init"],
        ):
            subprocess.run(
                command,
                cwd=self.root,
                env=self._env(),
                check=True,
                capture_output=True,
            )

    def _env(self):
        env = {
            **os.environ,
            "HOME": str(self.home),
            "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}",
            "BD_FAKE_RECORDS": str(self.records),
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        }
        env.pop("BD_FAKE_FAIL", None)
        return env

    def export(self, *records):
        self.records.write_text("".join(json.dumps(r) + "\n" for r in records))

    def hold_page(self, name, text):
        self.pages_dir.mkdir(parents=True, exist_ok=True)
        (self.pages_dir / name).write_text(text)

    def pages(self):
        if not self.pages_dir.is_dir():
            return {}
        return {p.name: p.read_text() for p in self.pages_dir.iterdir()}

    def run(self, *args, bd_fails=False):
        env = self._env()
        if bd_fails:
            # set but empty: bd export exits 1 with only a newline on stderr
            env["BD_FAKE_FAIL"] = ""
        return subprocess.run(
            [str(SCRIPT), *args],
            cwd=self.root,
            env=env,
            check=False,
            capture_output=True,
            text=True,
        )
