"""Resources only: hand-written collaborators for cli.main, and a temp repo to run the script in.

Fakes carry no default answers: each is built with the answer the test wants
(`answering`, `failing`, `refusing`, `unreachable`). Project is the black-box harness:
a temp git repo, a temp HOME, and the fake bd from tests/project_setup on PATH.
"""

import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "script" / "weekly-review"
FAKE_BD = REPO_ROOT / "tests" / "project_setup" / "fake_bd.py"
FAKE_CLAUDE = Path(__file__).resolve().parent / "fake_claude.py"
W46_LABELS = Path(__file__).resolve().parent / "fixtures" / "w46-labels.jsonl"
# the project directory the W46 fixture's rows of this repo carry
FIXTURE_OWN_PROJECT = "-Users-ba-workspace-skills--private"


def w46_rows():
    """The 124 week-46 label rows, as the stub claude answers them (fixture ids)."""
    return [json.loads(line) for line in W46_LABELS.read_text().splitlines()]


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

    def write_files(self, files):
        self._reach()
        self.files.update(files)

    def read_text(self, name):
        """A str file reads as is; a bytes file decodes (so it may not be UTF-8)."""
        self._reach()
        if name not in self.files:
            raise FileNotFoundError(name)
        content = self.files[name]
        return content if isinstance(content, str) else content.decode("utf-8")


class FakeTranscripts:
    """The extracted decision points and, per transcript path, its skill-load lines.

    `loads` maps a path to the answer `skill_loads(path)` gives (a list of line
    numbers, or None for an unreadable transcript); a path it does not hold fails.
    """

    def __init__(self, outcome, loads):
        self._outcome = outcome
        self._loads = loads

    @classmethod
    def answering(cls, points, loads=None):
        return cls(lambda: points, dict(loads or {}))

    @classmethod
    def unreachable(cls):
        def fail():
            raise AssertionError(
                "transcripts were read, but this case never reaches it"
            )

        return cls(fail, {})

    def read(self, start, end, own_project):
        return self._outcome()

    def skill_loads(self, path):
        assert path in self._loads, f"skill_loads({path!r}) has no answer in this test"
        return self._loads[path]


class FakeTexts:
    """The loaded texts and the period's changes; built with the answers the test wants.

    `answering(texts, changes)`: `texts()` gives {path: text}, `changes(start, end)`
    gives a weekly_review.repo.Changes. `refusing(refused)`: `changes` raises the
    Refusal and `texts` is never reached. `unreachable()`: any use fails.
    """

    def __init__(self, texts_outcome, changes_outcome):
        self._texts = texts_outcome
        self._changes = changes_outcome

    @classmethod
    def answering(cls, texts, changes):
        return cls(lambda: texts, lambda: changes)

    @classmethod
    def refusing(cls, refused):
        def refuse():
            raise refused

        def fail():
            raise AssertionError("texts was read, but this case never reaches it")

        return cls(fail, refuse)

    @classmethod
    def unreachable(cls):
        def fail():
            raise AssertionError("the repo was read, but this case never reaches it")

        return cls(fail, fail)

    def texts(self):
        return self._texts()

    def changes(self, start, end):
        return self._changes()


class PromptModel:
    """A model that answers by the exact prompt it is given; any other prompt fails."""

    def __init__(self, answers):
        self._answers = dict(answers)

    @classmethod
    def answering(cls, answers):
        return cls(answers)

    def answer(self, prompt):
        assert prompt in self._answers, (
            f"the model got a prompt the test did not stub: {prompt!r}"
        )
        return self._answers[prompt]


class FakeModel:
    """The model: answers the texts the test gives, one per call, in order."""

    def __init__(self, outcome):
        self._outcome = outcome

    @classmethod
    def answering(cls, *texts):
        pending = list(texts)

        def answer():
            assert pending, "the model was called more often than the test answers"
            return pending.pop(0)

        return cls(answer)

    @classmethod
    def failing_first(cls, message, *texts):
        """The first call fails with `message`; the calls after it answer `texts` in order."""
        from weekly_review.model import ModelFailed

        pending = list(texts)
        calls = []

        def answer():
            calls.append(1)
            if len(calls) == 1:
                raise ModelFailed(message)
            assert pending, "the model was called more often than the test answers"
            return pending.pop(0)

        return cls(answer)

    @classmethod
    def failing(cls, message):
        def fail():
            from weekly_review.model import ModelFailed

            raise ModelFailed(message)

        return cls(fail)

    @classmethod
    def unreachable(cls):
        def fail():
            raise AssertionError("the model was called, but this case never calls it")

        return cls(fail)

    def answer(self, prompt):
        return self._outcome()


def _entry(kind, ts, content, **fields):
    return {"type": kind, "timestamp": ts, "message": {"content": content}, **fields}


class Project:
    """A temp git repo with files committed, a temp HOME, fake bd and python3 on PATH."""

    def __init__(self, root):
        self.root = root / "repo"
        self.home = root / "home"
        self.bin = root / "bin"
        self.records = root / "records.jsonl"
        self.answers = root / "claude-answers.jsonl"
        self.sayback = None
        self.pages_dir = self.root / "tmp" / "weekly-review"
        for directory in (self.root, self.home, self.bin):
            directory.mkdir(parents=True)
        for name, source in (("bd", FAKE_BD), ("claude", FAKE_CLAUDE)):
            stub = self.bin / name
            stub.write_text(f"#!{sys.executable}\n" + source.read_text())
            stub.chmod(0o755)
        # pins the script's `#!/usr/bin/env python3` to the session's interpreter
        (self.bin / "python3").symlink_to(sys.executable)
        self.records.write_text("")
        (self.root / "README.md").write_text("a repo\n")
        for command in (
            ["git", "init", "-q", "-b", "main"],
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
            "CLAUDE_STUB_ANSWERS": str(self.answers),
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        }
        env.pop("BD_FAKE_FAIL", None)
        if self.sayback is not None:
            env["CLAUDE_STUB_SAYBACK"] = self.sayback
        return env

    def say_back_answers(self, text):
        """The stub claude answers a say-back prompt (one that holds no batch ids) with `text`."""
        self.sayback = text

    def commit(self, files, date, message="change", remove=()):
        """Write `files` ({path: text}), delete `remove` (paths) and commit them on the current branch at `date` (YYYY-MM-DD, noon UTC)."""
        for name, text in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        env = {
            **self._env(),
            "GIT_AUTHOR_DATE": f"{date}T12:00:00+00:00",
            "GIT_COMMITTER_DATE": f"{date}T12:00:00+00:00",
        }
        commands = [["git", "add", "--", *files]] if files else []
        if remove:
            commands.append(["git", "rm", "-q", "--", *remove])
        commands.append(["git", "commit", "-q", "-m", message])
        for command in commands:
            subprocess.run(
                command, cwd=self.root, env=env, check=True, capture_output=True
            )

    def commit_on_branch(self, branch, files, date, message="change"):
        """Create `branch` from the current commit, check it out and commit `files` there; main does not get the commit."""
        subprocess.run(
            ["git", "checkout", "-q", "-b", branch],
            cwd=self.root,
            env=self._env(),
            check=True,
            capture_output=True,
        )
        self.commit(files, date, message)

    def export(self, *records):
        self.records.write_text("".join(json.dumps(r) + "\n" for r in records))

    def hold_page(self, name, text):
        self.pages_dir.mkdir(parents=True, exist_ok=True)
        (self.pages_dir / name).write_text(text)

    def own_project(self):
        """The project directory name Claude Code gives this repo's root."""
        return re.sub(r"[^A-Za-z0-9]", "-", str(self.root.resolve()))

    def hold_transcripts(self, rows):
        """Write one human turn per distinct id of `rows` under HOME/.claude/projects.

        Each turn has one assistant text before it and the timestamp of the id's
        first row. The fixture's own-project rows go to this repo's project
        directory, other projects keep their names. Returns {fixture id: the id
        the extract gives the turn}: H0001, H0002, ... over the files in sorted
        path order and the turns of a file in line order.
        """
        turns = {}
        for row in rows:
            project = (
                self.own_project()
                if row["project"] == FIXTURE_OWN_PROJECT
                else row["project"]
            )
            turns.setdefault(project, {}).setdefault(row["id"], row["ts"])
        files = {
            self.home / ".claude" / "projects" / project / "session.jsonl": by_id
            for project, by_id in turns.items()
        }
        extract_ids = {}
        for path in sorted(files):
            path.parent.mkdir(parents=True)
            lines = []
            for fixture_id, ts in files[path].items():
                extract_ids[fixture_id] = f"H{len(extract_ids) + 1:04d}"
                lines.append(
                    _entry(
                        "assistant",
                        ts,
                        [
                            {
                                "type": "text",
                                "text": f"Which of the two for {fixture_id}?",
                            }
                        ],
                    )
                )
                lines.append(_entry("user", ts, "the second", origin={"kind": "human"}))
            path.write_text("".join(json.dumps(line) + "\n" for line in lines))
            last = datetime.fromisoformat(
                max(files[path].values()).replace("Z", "+00:00")
            )
            os.utime(path, (last.timestamp(), last.timestamp()))
        return extract_ids

    def model_answers(self, rows, extract_ids, unanswered=()):
        """The stub claude's answer file: `rows` under the extract's ids, minus `unanswered` ids."""
        answers = [
            {**row, "id": extract_ids[row["id"]]}
            for row in rows
            if extract_ids[row["id"]] not in unanswered
        ]
        self.answers.write_text("".join(json.dumps(row) + "\n" for row in answers))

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
