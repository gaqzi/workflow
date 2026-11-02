"""A repo as script/test and script/fmt see it: the real scripts and pyproject.toml plus the files under test.

The only stub is a `uv` first on PATH, the third-party boundary: `uv run
--frozen ruff ...` execs the session's real ruff, and `uv run --frozen
pytest ...` records the content of tests/project_setup/test_example.py as the
suite would find it, then succeeds.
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
FAKE_UV = f"""#!/bin/sh
[ "$1" = run ] && shift
[ "$1" = --frozen ] && shift
tool=$1
shift
case "$tool" in
ruff) exec "{RUFF}" "$@" ;;
pytest) cat {EXAMPLE} > {SUITE_SAW}; exit 0 ;;
esac
exit 99
"""

# The scripts are copied when they exist, so a missing script/fmt shows up as
# missing behaviour (script/test never calls it) and not as a harness error.
SCRIPTS = ("test", "fmt")


class FmtRepoBuilder:
    def __init__(self):
        self._files = dict(CLEAN)

    def with_file(self, path, text):
        self._files[path] = text
        return self

    def with_example(self, text):
        return self.with_file(EXAMPLE, text)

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
        (fake_bin / "uv").write_text(FAKE_UV)
        (fake_bin / "uv").chmod(stat.S_IRWXU)
        return fake_bin

    def files(self):
        return dict(self._files)


def fmt_repo():
    return FmtRepoBuilder()
