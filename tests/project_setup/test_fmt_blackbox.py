"""script/fmt.d/python, black-box: the real formatter, real ruff, a stubbed uv.

The rules live in ruff and its [tool.ruff] table in pyproject.toml, so every
case here drives the real wiring: the formatter is called with `fmt` or
`fmt --check`, as script/fmt calls it. The file is small because there is no
lower layer: the formatter is a /bin/sh coordinator. Every fmt case is one
run compared as one Outcome.
"""

import os
import re
import subprocess
from dataclasses import dataclass, replace

import pytest

from project_setup import a
from project_setup.a.fmt_repo import (
    CLEAN,
    CONTEXT,
    DECISIONS,
    EXAMPLE,
    IGNORED,
    MARKDOWN,
    MARKDOWN_TEXT,
)

pytestmark = pytest.mark.slow

FMT = ("fmt",)
CHECK = ("fmt", "--check")


@dataclass(frozen=True)
class Outcome:
    exit_code: int
    files: dict
    mentions_example: bool
    codes: tuple


def outcome(**overrides):
    clean = Outcome(
        exit_code=0,
        files=dict(CLEAN),
        mentions_example=False,
        codes=(),
    )
    return replace(clean, **overrides)


def tree(**changed):
    """The clean tree with some paths changed: example, decisions, context."""
    paths = {"example": EXAMPLE, "decisions": DECISIONS, "context": CONTEXT}
    return {**CLEAN, **{paths[name]: text for name, text in changed.items()}}


def python_formatter(root, fake_bin, *args):
    env = {k: v for k, v in os.environ.items() if k != "CI"}
    env["PATH"] = f"{fake_bin}{os.pathsep}{env['PATH']}"
    return subprocess.run(
        [root / "script/fmt.d/python", *args],
        cwd=root,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )


def observe(builder, root, done):
    about_example = [
        line for line in (done.stdout + done.stderr).splitlines() if EXAMPLE in line
    ]
    return Outcome(
        exit_code=done.returncode,
        files={path: (root / path).read_text() for path in builder.files()},
        mentions_example=bool(about_example),
        codes=tuple(
            sorted(
                set(re.findall(r"\b(F\d+|invalid-syntax)\b", "\n".join(about_example)))
            )
        ),
    )


def result(builder, tmp_path, mode=FMT):
    root = tmp_path / "repo"
    fake_bin = builder.build(root)
    return observe(builder, root, python_formatter(root, fake_bin, *mode))


def test_fmt_on_a_clean_tree_exits_0_and_changes_nothing(tmp_path):
    got = result(a.fmt_repo(), tmp_path)

    assert got == outcome()


def test_fmt_formats_a_file(tmp_path):
    got = result(a.fmt_repo().with_example("x=1\n"), tmp_path)

    assert got == outcome()


def test_fmt_sorts_imports(tmp_path):
    unsorted = "#!/usr/bin/env python3\nimport sys\nimport os\n\nprint(os, sys)\n"

    got = result(a.fmt_repo().with_file(DECISIONS, unsorted), tmp_path)

    assert got == outcome()


@pytest.mark.parametrize(
    ("code", "report"),
    [
        pytest.param(
            "print(missing_name)\n", "F821", id="an undefined name is reported as F821"
        ),
        # the 2026-11-02 ruling: the row expects "invalid-syntax", because ruff reports that and never SyntaxError
        pytest.param(
            "def broken(:\n",
            "invalid-syntax",
            id="a syntax error is reported as invalid-syntax",
        ),
    ],
)
def test_fmt_fails_on_a_problem_ruff_cannot_fix(tmp_path, code, report):
    got = result(a.fmt_repo().with_example(code), tmp_path)

    assert got == outcome(
        exit_code=1,
        files=tree(example=code),
        mentions_example=True,
        codes=(report,),
    )


def test_check_fails_on_an_unformatted_file_without_changing_it(tmp_path):
    got = result(a.fmt_repo().with_example("x=1\n"), tmp_path, CHECK)

    assert got == outcome(
        exit_code=1,
        files=tree(example="x=1\n"),
        mentions_example=True,
    )


def test_check_fails_on_a_fixable_lint_error_without_fixing_it(tmp_path):
    got = result(a.fmt_repo().with_example("import os\n"), tmp_path, CHECK)

    assert got == outcome(
        exit_code=1,
        files=tree(example="import os\n"),
        mentions_example=True,
        codes=("F401",),
    )


def test_check_passes_on_clean_code(tmp_path):
    got = result(a.fmt_repo(), tmp_path, CHECK)

    assert got == outcome()


def test_fmt_leaves_claude_venv_and_eval_fixture_files_untouched(tmp_path):
    got = result(a.fmt_repo().with_ignored_files(), tmp_path)

    assert got == outcome(files={**CLEAN, **IGNORED})


def test_fmt_leaves_python_code_blocks_in_markdown_untouched(tmp_path):
    got = result(a.fmt_repo().with_file(MARKDOWN, MARKDOWN_TEXT), tmp_path)

    assert got == outcome(files={**CLEAN, MARKDOWN: MARKDOWN_TEXT})


def test_fmt_formats_the_extensionless_python_scripts(tmp_path):
    builder = (
        a.fmt_repo()
        .with_file(CONTEXT, "#!/usr/bin/env python3\nimport json\nprint(json)\nx=1\n")
        .with_file(
            DECISIONS, "#!/usr/bin/env python3\nimport sys\nimport os\nprint(os,sys)\n"
        )
    )

    got = result(builder, tmp_path)

    assert got == outcome(
        files=tree(
            context="#!/usr/bin/env python3\nimport json\n\nprint(json)\nx = 1\n",
            decisions="#!/usr/bin/env python3\nimport os\nimport sys\n\nprint(os, sys)\n",
        )
    )


def test_a_second_fmt_run_changes_no_file(tmp_path):
    builder = (
        a.fmt_repo()
        .with_example("import sys\nimport os\nx=1\nprint(os,sys)\n")
        .with_file(CONTEXT, "#!/usr/bin/env python3\nimport json\nprint(json)\nx=1\n")
    )
    root = tmp_path / "repo"
    fake_bin = builder.build(root)
    first = python_formatter(root, fake_bin, *FMT)
    after_first = observe(builder, root, first).files

    second = python_formatter(root, fake_bin, *FMT)

    # the formatted text is written out, so a formatter that never ran cannot pass
    assert after_first == tree(
        example="import os\nimport sys\n\nx = 1\nprint(os, sys)\n",
        context="#!/usr/bin/env python3\nimport json\n\nprint(json)\nx = 1\n",
    )
    assert observe(builder, root, second).files == after_first


def test_the_python_formatter_answers_every_file_type(tmp_path):
    root = tmp_path / "repo"
    fake_bin = a.fmt_repo().build(root)

    done = python_formatter(root, fake_bin, "file-types")

    assert (done.returncode, done.stdout) == (0, "*\n")
