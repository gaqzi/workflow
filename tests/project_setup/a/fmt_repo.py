"""A repo as script/test and script/fmt see it: the real scripts and pyproject.toml plus the files under test.

The only stub is a `uv` first on PATH, the third-party boundary: `uv run
--frozen ruff ...` execs the session's real ruff, and `uv run --frozen
pytest ...` records the content of tests/project_setup/test_example.py as the
suite would find it, then succeeds. `with_recorded_pytest` swaps in a pytest
arm that records its args and exits 1 or 0 on the slow run instead, and
answers `pytest --markers` with the markers it is given.
"""

import stat
import sys
from pathlib import Path

from project_setup.scripts import REPO_ROOT

EXAMPLE = "tests/project_setup/test_example.py"
DECISIONS = "script/decisions"
CONTEXT = "script/context"
SUITE_SAW = ".suite-saw"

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
SUITE_PYTEST = f"pytest) cat {EXAMPLE} > {SUITE_SAW}; exit 0 ;;"
# Records every pytest invocation's args, one line each; exits `slow_exit` on
# the slow run; prints one `@pytest.mark.<name>:` line per marker for --markers.
PYTEST_CALLS = ".pytest-calls"


def recording_pytest(slow_exit, markers):
    listing = "".join(f"@pytest.mark.{name}: registered\\n" for name in markers)
    return (
        f'pytest) echo "$*" >> {PYTEST_CALLS}; '
        f'case " $* " in *" --markers "*) printf "{listing}"; exit 0 ;; esac; '
        f'case " $* " in *" -m slow "*) exit {slow_exit} ;; esac; exit 0 ;;'
    )


def fake_uv(pytest_arm=SUITE_PYTEST):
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


# The scripts are copied when they exist, so a missing script/fmt shows up as
# missing behaviour (script/test never calls it) and not as a harness error.
SCRIPTS = ("test", "fmt")
FMT_D = "script/fmt.d"


class FmtRepoBuilder:
    def __init__(self):
        self._files = dict(CLEAN)
        self._fake_uv = fake_uv()

    def with_file(self, path, text):
        self._files[path] = text
        return self

    def with_example(self, text):
        return self.with_file(EXAMPLE, text)

    def with_recorded_pytest(self, *, slow_fails, markers):
        self._fake_uv = fake_uv(recording_pytest(1 if slow_fails else 0, markers))
        return self

    def with_ignored_files(self):
        self._files.update(IGNORED)
        return self

    def build(self, root):
        """Writes the repo and the fake uv; returns the PATH directory that holds the fake."""
        (root / "script").mkdir(parents=True)
        for name in SCRIPTS:
            source = REPO_ROOT / "script" / name
            if source.exists():
                (root / "script" / name).write_bytes(source.read_bytes())
        if (REPO_ROOT / FMT_D).is_dir():
            (root / FMT_D).mkdir(parents=True)
            for source in sorted((REPO_ROOT / FMT_D).iterdir()):
                (root / FMT_D / source.name).write_bytes(source.read_bytes())
                (root / FMT_D / source.name).chmod(source.stat().st_mode)
        (root / "pyproject.toml").write_bytes(
            (REPO_ROOT / "pyproject.toml").read_bytes()
        )
        for path, text in self._files.items():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(text)
            if path in (CONTEXT, DECISIONS):
                (root / path).chmod(0o755)
        fake_bin = root.parent / "fake-bin"
        fake_bin.mkdir()
        (fake_bin / "uv").write_text(self._fake_uv)
        (fake_bin / "uv").chmod(stat.S_IRWXU)
        return fake_bin

    def files(self):
        return dict(self._files)


def fmt_repo():
    return FmtRepoBuilder()
