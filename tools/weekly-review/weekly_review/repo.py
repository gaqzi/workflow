"""The git repository: the loaded texts now and the period's changes."""

import subprocess
from pathlib import Path
from typing import NamedTuple

from .gitlog import end_commit, parse_blame, parse_log, period_commits
from .loaded import RELEASES, is_loaded, release_id
from .shape import Refusal

REF = "main"
CURRENT = f"{RELEASES}/current"
LOG_FORMAT = "--format=%x01%H%x09%ct"


class Changes(NamedTuple):
    touched: list
    files: dict


class Repo:
    def __init__(self, root, run=subprocess.run):
        self._root = Path(root)
        self._run = run

    def _git(self, *args):
        command = ["git", "-C", str(self._root), "-c", "core.quotepath=off", *args]
        try:
            done = self._run(
                command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
        except OSError as err:
            raise Refusal(f"cannot run git {args[0]}: {err}", 1) from err
        if done.returncode != 0:
            raise Refusal(f"git {args[0]} failed with exit code {done.returncode}", 1)
        return done.stdout

    def texts(self):
        try:
            release = release_id((self._root / CURRENT).read_text(encoding="utf-8"))
        except OSError:
            release = None
        texts = {}
        for path in self._git("ls-files", "-z").split("\0"):
            if not path or not is_loaded(path, release):
                continue
            try:
                texts[path] = (self._root / path).read_text(
                    encoding="utf-8", errors="replace"
                )
            except OSError:
                continue
        return texts

    def changes(self, start, end):
        log = self._git("log", REF, "--name-only", "--no-renames", LOG_FORMAT)
        commits = parse_log(log)
        last = end_commit(commits, end)
        if last is None:
            return Changes([], {})
        tree = self._git("ls-tree", "-r", "--name-only", "-z", last.sha)
        present = set(tree.split("\0"))
        release = None
        if CURRENT in present:
            release = release_id(self._git("show", f"{last.sha}:{CURRENT}"))
        touched = sorted(
            {
                path
                for commit in period_commits(commits, start, end)
                for path in commit.files
                if is_loaded(path, release)
            }
        )
        files = {
            path: {
                "text": self._git("show", f"{last.sha}:{path}"),
                "times": parse_blame(
                    self._git(
                        "blame", "-M", "-C", "--line-porcelain", last.sha, "--", path
                    )
                ),
            }
            for path in touched
            if path in present
        }
        return Changes(touched, files)
