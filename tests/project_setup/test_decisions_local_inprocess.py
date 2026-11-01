"""Sociable tests of script/decisions with a repo's script/local/decisions.py, run in-process.

decisions.main runs in this process against the fake bd, so the wiring of
the local module (loaded first, the hook called last, nothing run on a
refusal) is covered without growing the black-box budget, which is one
scenario (test_decisions_local_blackbox.py). The pure rules beneath it
(the DECISIONS_OUT knob, the exit code from the hook's return, links above
the path) are pinned in test_decisions_local_unit.py.
"""
import os
from dataclasses import dataclass, replace

import pytest

from project_setup import a
from project_setup.scripts import env_with_first_on_path, load_script

decisions = load_script("decisions")


@dataclass(frozen=True)
class Ran:
    """What main did: its exit code and output, the index where it is written, and the outside directory."""

    exit_code: int
    stdout: str
    index: object  # text of the file at the output path (links followed), None when there is none
    outside: tuple  # (name, text) pairs held by the outside directory


def ran(overrides=None):
    default = Ran(exit_code=0, stdout="wrote docs/decisions.md\n", index=a.empty_index(), outside=())
    return replace(default, **(overrides or {}))


def exit_code_of_main():
    try:
        returned = decisions.main()
    except SystemExit as stopped:
        return stopped.code if isinstance(stopped.code, int) else 1
    return 0 if returned is None else returned


def main_run_in(repo, monkeypatch, capsys, fake_bin, tmp_path, out="docs/decisions.md", fail=None):
    extra = {} if fail is None else {"BD_FAKE_FAIL": fail}
    for name, value in env_with_first_on_path(fake_bin, **extra).items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(decisions, "__file__", str(repo / "script" / "decisions"))
    monkeypatch.chdir(tmp_path)

    exit_code = exit_code_of_main()

    return Ran(
        exit_code=exit_code,
        stdout=capsys.readouterr().out,
        index=(repo / out).read_text() if (repo / out).exists() else None,
        outside=tuple(sorted(
            (p.name, p.read_text()) for p in (tmp_path / "outside").iterdir()
        )) if (tmp_path / "outside").exists() else (),
    )


def test_a_repo_with_no_local_module_gets_the_empty_index(
    repo, monkeypatch, fake_bin, tmp_path, capsys
):
    got = main_run_in(repo, monkeypatch, capsys, fake_bin, tmp_path)

    assert got == ran()


def test_a_local_module_of_only_comments_changes_nothing(
    repo, monkeypatch, fake_bin, tmp_path, capsys
):
    a.local_decisions().write(repo)

    got = main_run_in(repo, monkeypatch, capsys, fake_bin, tmp_path)

    assert got == ran()


@pytest.mark.parametrize(
    "local, want",
    [
        pytest.param(
            a.local_decisions().with_hook_printing("'hook done'").with_hook_returning(4),
            ran({"exit_code": 4, "stdout": "wrote docs/decisions.md\nhook done\n"}),
            id="a hook that returns 4 sets the exit code",
        ),
        pytest.param(
            a.local_decisions().with_hook_printing("'hook done'"),
            ran({"stdout": "wrote docs/decisions.md\nhook done\n"}),
            id="a hook that returns nothing exits 0",
        ),
        pytest.param(
            a.local_decisions().with_hook_printing("os.path.isfile(path)"),
            ran({"stdout": "wrote docs/decisions.md\nTrue\n"}),
            id="the index is in place before the hook runs",
        ),
    ],
)
def test_decisions_after_runs_last_and_its_return_is_the_exit_code(
    local, want, repo, monkeypatch, fake_bin, tmp_path, capsys
):
    local.write(repo)

    got = main_run_in(repo, monkeypatch, capsys, fake_bin, tmp_path)

    assert got == want


def stale_index_and_a_failing_bd(repo, tmp_path):
    (repo / "docs" / "adr").mkdir(parents=True)
    (repo / "docs" / "adr" / "decisions.md").write_text("Stale content")


def adr_linked_to_an_outside_directory(repo, tmp_path):
    (tmp_path / "outside").mkdir()
    (repo / "docs").mkdir()
    (repo / "docs" / "adr").symlink_to(tmp_path / "outside")


def index_linked_to_an_outside_file(repo, tmp_path):
    (tmp_path / "outside").mkdir()
    (tmp_path / "outside" / "file").write_text("OUTSIDE")
    (repo / "docs" / "adr").mkdir(parents=True)
    (repo / "docs" / "adr" / "decisions.md").symlink_to(tmp_path / "outside" / "file")


def refused(overrides):
    return ran({"exit_code": 1, "stdout": "", **overrides})


@pytest.mark.parametrize(
    "layout, fail, want",
    [
        pytest.param(
            stale_index_and_a_failing_bd, "bd: database is locked",
            refused({"index": "Stale content"}),
            id="bd fails and the index stays as it was",
        ),
        pytest.param(
            adr_linked_to_an_outside_directory, None,
            refused({"index": None, "outside": ()}),
            id="the output directory is a link and the directory outside stays empty",
        ),
        pytest.param(
            index_linked_to_an_outside_file, None,
            refused({"index": "OUTSIDE", "outside": (("file", "OUTSIDE"),)}),
            id="the index is a link and the file outside stays as it was",
        ),
    ],
)
def test_a_refused_render_does_not_run_the_hook(
    layout, fail, want, repo, monkeypatch, fake_bin, tmp_path, capsys
):
    a.local_decisions().with_out("docs/adr/decisions.md").with_hook_printing("'hook ran'").write(repo)
    layout(repo, tmp_path)

    got = main_run_in(repo, monkeypatch, capsys, fake_bin, tmp_path, out="docs/adr/decisions.md", fail=fail)

    assert got == want
