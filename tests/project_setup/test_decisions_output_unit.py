"""Unit tests of output_refusal, the check that script/decisions will not write through a link.

The rule is about the filesystem, so each case builds the shape under a
tmp_path (the current directory for the test) and passes the output path as
an argument: the same path a configurable output will pass later.
"""
import os

import pytest

from project_setup.scripts import load_script

decisions = load_script("decisions")

OUT = os.path.join("docs", "decisions.md")


def refusal_for(layout, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    layout(tmp_path)
    return decisions.output_refusal(OUT)


def nothing_yet(root):
    pass


def real_docs_without_index(root):
    (root / "docs").mkdir()


def regular_index(root):
    real_docs_without_index(root)
    (root / "docs" / "decisions.md").write_text("# Decisions\n")


def docs_linked_to_a_directory(root):
    (root / "outside").mkdir()
    (root / "docs").symlink_to(root / "outside")


def index_linked_to_a_file(root):
    real_docs_without_index(root)
    (root / "outside").write_text("OUTSIDE")
    (root / "docs" / "decisions.md").symlink_to(root / "outside")


def index_that_is_a_directory(root):
    real_docs_without_index(root)
    (root / "docs" / "decisions.md").mkdir()


def test_an_output_with_no_docs_directory_yet_is_not_refused(monkeypatch, tmp_path):
    assert refusal_for(nothing_yet, monkeypatch, tmp_path) is None


@pytest.mark.parametrize(
    "layout",
    [
        pytest.param(real_docs_without_index, id="a real docs directory with no index"),
        pytest.param(regular_index, id="a regular file as the index"),
    ],
)
def test_an_output_that_is_absent_or_a_regular_file_under_a_real_directory_is_not_refused(
    layout, monkeypatch, tmp_path
):
    assert refusal_for(layout, monkeypatch, tmp_path) is None


@pytest.mark.parametrize(
    "layout, want",
    [
        pytest.param(
            docs_linked_to_a_directory,
            "script/decisions: docs or docs/decisions.md is a symlink; refusing to write through it",
            id="docs is a link to a directory",
        ),
        pytest.param(
            index_linked_to_a_file,
            "script/decisions: docs or docs/decisions.md is a symlink; refusing to write through it",
            id="the index is a link to a file",
        ),
        pytest.param(
            index_that_is_a_directory,
            "script/decisions: docs/decisions.md exists and is not a regular file; refusing to replace it",
            id="the index is a directory",
        ),
    ],
)
def test_an_output_that_is_a_link_or_not_a_regular_file_is_refused_with_the_reason(
    layout, want, monkeypatch, tmp_path
):
    assert refusal_for(layout, monkeypatch, tmp_path) == want
