"""A repo as script/test and a formatter see it: real scripts and pyproject.toml plus the files under test.

By default it holds this repo's script/test and script/fmt.d/python.
`with_release_fmt` puts the formatter release's script/fmt in place of this
repo's formatters, and `with_release_markdown` adds the release's
script/fmt.d/markdown to it. `with_stand_in_fmt` puts in a script/fmt that
only records its call, arguments and CI, and exits as told.

The stub is a `uv` first on PATH, the third-party boundary: `uv run
--frozen ruff ...` execs the session's real ruff, and `uv run --frozen
pytest ...` succeeds. `with_recorded_pytest` swaps in a pytest arm that
records its args in the stand-in's log and exits 1 or 0 on the slow run
instead, and answers `pytest --markers` with the markers it is given.
"""

import os
import stat
import subprocess
import sys
from pathlib import Path

from project_setup.scripts import REPO_ROOT, formatter_release_dir

EXAMPLE = "tests/project_setup/test_example.py"
DECISIONS = "script/decisions"
CONTEXT = "script/context"

# the files ruff must leave alone, each one unformatted and lint-dirty
IGNORED = {
    ".claude/hooks/hook.py": "import os\nx=1\n",
    ".venv/lib/module.py": "import os\nx=1\n",
    "workflow/skills/demo/evals/files/fixture.py": "import os\nx=1\n",
}

# ruff's default include also covers Markdown, where it would rewrite code blocks
MARKDOWN = "workflow/skills/demo/SKILL.md"
MARKDOWN_TEXT = "# Demo\n\n```python\nx=1\n```\n"

CLEAN = {
    EXAMPLE: "x = 1\n",
    DECISIONS: "#!/usr/bin/env python3\nimport os\nimport sys\n\nprint(os, sys)\n",
    CONTEXT: "#!/usr/bin/env python3\nimport json\n\nprint(json)\n",
}

RUFF = Path(sys.executable).parent / "ruff"
# every fake formatter appends `<name> <args>` here, next to the repo, not in it
FMT_CALLS = "fmt-calls"
# What script/test ran, one line each, in order: the stand-in script/fmt and
# every pytest invocation's args. The recording pytest exits `slow_exit` on
# the slow run; prints one `@pytest.mark.<name>:` line per marker for --markers.
SCRIPT_TEST_RUNS = ".script-test-runs"


def recording_pytest(slow_exit, markers):
    listing = "".join(f"@pytest.mark.{name}: registered\\n" for name in markers)
    return (
        f'pytest) echo "$*" >> {SCRIPT_TEST_RUNS}; '
        f'case " $* " in *" --markers "*) printf "{listing}"; exit 0 ;; esac; '
        f'case " $* " in *" -m slow "*) exit {slow_exit} ;; esac; exit 0 ;;'
    )


def fake_uv(pytest_arm="pytest) exit 0 ;;"):
    return f"""#!/bin/sh
[ "$1" = run ] && shift
[ "$1" = --frozen ] && shift
tool=$1
shift
case "$tool" in
ruff) exec "{RUFF}" "$@" ;;
{pytest_arm}
esac
exit 99
"""


FMT_D = "script/fmt.d"
# the text a file held at the commit before an unstaged change
BEFORE = "old\n"


def fake_formatter(name, types, exit_code, calls):
    return f"""#!/bin/sh
[ "$1" = file-types ] && {{ echo "{types}"; exit 0; }}
echo "{name} $*" >> "{calls}"
exit {exit_code}
"""


def stand_in_fmt(exit_code):
    """Records `script/fmt CI=<value>`, with `<unset>` when CI is not set.

    Any arguments are recorded before `CI=`, as `script/fmt --all CI=<value>`.
    """
    return f"""#!/bin/sh
echo "script/fmt${{*:+ $*}} CI=${{CI-<unset>}}" >> {SCRIPT_TEST_RUNS}
exit {exit_code}
"""


class FmtRepoBuilder:
    def __init__(self):
        self._files = dict(CLEAN)
        self._fake_uv = fake_uv()
        self._state = {path: "untracked" for path in CLEAN}
        self._deleted = {}
        self._release_fmt = False
        self._release_markdown = False
        self._fakes = {}
        self._links = {}
        self._stand_in_fmt_exit = None

    def bare(self):
        """Drops the default python files, so only the files a test names exist."""
        self._files = {}
        self._state = {}
        return self

    def _put(self, path, text, state):
        self._files[path] = text
        self._state[path] = state
        return self

    def with_tracked(self, path, text):
        """Committed and unchanged."""
        return self._put(path, text, "tracked")

    def with_staged(self, path, text):
        return self._put(path, text, "staged")

    def with_unstaged(self, path, text):
        """Committed with other text, then changed on disk and not staged."""
        return self._put(path, text, "unstaged")

    def with_tracked_symlink(self, path, target):
        """Committed as a symbolic link to `target`, which is not part of the repo."""
        self._links[path] = target
        return self

    def with_ignored(self, path, text):
        return self._put(path, text, "ignored")

    def with_deleted(self, path):
        """Committed, then removed from disk."""
        self._deleted[path] = BEFORE
        return self

    def with_release_fmt(self):
        """The formatter release's script/fmt, with no formatter of this repo."""
        self._release_fmt = True
        return self

    def with_release_markdown(self):
        """The release's script/fmt and its script/fmt.d/markdown."""
        self._release_markdown = True
        return self.with_release_fmt()

    def with_fake_formatter(self, name, types, *, exits=0):
        self._fakes[name] = (types, exits)
        return self

    def with_file(self, path, text):
        """Untracked, so a change as far as git is concerned."""
        return self._put(path, text, "untracked")

    def with_example(self, text):
        return self.with_file(EXAMPLE, text)

    def with_recorded_pytest(self, *, slow_fails, markers):
        self._fake_uv = fake_uv(recording_pytest(1 if slow_fails else 0, markers))
        return self

    def with_stand_in_fmt(self, *, exits=0):
        self._stand_in_fmt_exit = exits
        return self

    def with_ignored_files(self):
        for path, text in IGNORED.items():
            self.with_file(path, text)
        return self

    def build(self, root):
        """Writes the repo and the fake uv; returns the PATH directory that holds the fake."""
        (root / "script").mkdir(parents=True)
        self._copy(REPO_ROOT / "script" / "test", root / "script" / "test")
        (root / "pyproject.toml").write_bytes(
            (REPO_ROOT / "pyproject.toml").read_bytes()
        )
        if self._stand_in_fmt_exit is not None:
            (root / "script" / "fmt").write_text(stand_in_fmt(self._stand_in_fmt_exit))
        elif self._release_fmt:
            release = formatter_release_dir() / "files" / "script"
            self._copy(release / "fmt", root / "script" / "fmt")
            if self._release_markdown:
                self._copy(release / "fmt.d" / "markdown", root / FMT_D / "markdown")
        else:
            self._copy(REPO_ROOT / FMT_D / "python", root / FMT_D / "python")
        calls = root.parent / FMT_CALLS
        for name, (types, exits) in self._fakes.items():
            (root / FMT_D).mkdir(parents=True, exist_ok=True)
            (root / FMT_D / name).write_text(fake_formatter(name, types, exits, calls))
            (root / FMT_D / name).chmod(0o755)
        self._init_git(root)
        fake_bin = root.parent / "fake-bin"
        fake_bin.mkdir()
        (fake_bin / "uv").write_text(self._fake_uv)
        (fake_bin / "uv").chmod(stat.S_IRWXU)
        return fake_bin

    def _copy(self, source, target):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
        target.chmod(source.stat().st_mode | stat.S_IXUSR)

    def _write(self, root, path, text):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text)
        if path in (CONTEXT, DECISIONS):
            (root / path).chmod(0o755)

    def _init_git(self, root):
        """A real repo whose HEAD holds the tracked, unstaged and deleted files."""

        def git(*args):
            env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null"}
            env["GIT_CONFIG_SYSTEM"] = "/dev/null"
            subprocess.run(
                ["git", *args], cwd=root, env=env, check=True, capture_output=True
            )

        git("init", "--quiet")
        git("config", "user.name", "Test")
        git("config", "user.email", "test@example.com")
        git("config", "commit.gpgsign", "false")
        ignored = [p for p, state in self._state.items() if state == "ignored"]
        (root / ".gitignore").write_text("".join(f"{p}\n" for p in ignored))
        committed = {".gitignore": None}
        for path, state in self._state.items():
            if state in ("tracked", "unstaged"):
                committed[path] = self._files[path] if state == "tracked" else BEFORE
        committed.update({path: text for path, text in self._deleted.items()})
        for path, text in committed.items():
            if text is not None:
                self._write(root, path, text)
            git("add", path)
        for path, target in self._links.items():
            (root / path).symlink_to(target)
            git("add", path)
        git("commit", "--quiet", "--allow-empty", "-m", "base")
        for path in self._deleted:
            (root / path).unlink()
        for path, text in self._files.items():
            self._write(root, path, text)
            if self._state[path] == "staged":
                git("add", path)

    def files(self):
        return dict(self._files)


def fmt_repo():
    return FmtRepoBuilder()
