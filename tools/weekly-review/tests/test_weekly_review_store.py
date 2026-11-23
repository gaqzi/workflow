"""Units against a real temp directory: store.PageStore.

The store is the one place that touches the disk, so these use a real
directory and no mocks. The page is written to a temp file inside the
directory and renamed over its name.
"""

import pytest
from weekly_review.store import PageStore


def directory_of(path):
    """Every entry of the directory: a file's text, or None for a sub-directory."""
    return {p.name: (p.read_text() if p.is_file() else None) for p in path.iterdir()}


def test_a_written_page_is_the_only_file_in_the_directory(tmp_path):
    store = PageStore(tmp_path)

    store.write_page("2026-11-09T0000Z_2026-11-16T0000Z.md", "text\n")

    assert directory_of(tmp_path) == {"2026-11-09T0000Z_2026-11-16T0000Z.md": "text\n"}


def test_the_directory_is_created_when_it_is_missing(tmp_path):
    store = PageStore(tmp_path / "tmp" / "weekly-review")

    store.write_page("page.md", "text\n")

    assert directory_of(tmp_path / "tmp" / "weekly-review") == {"page.md": "text\n"}


def test_a_page_with_the_same_name_is_replaced(tmp_path):
    (tmp_path / "page.md").write_text("old")
    (tmp_path / "other.md").write_text("kept")
    store = PageStore(tmp_path)

    store.write_page("page.md", "new\n")

    assert directory_of(tmp_path) == {"page.md": "new\n", "other.md": "kept"}


def test_a_write_that_fails_leaves_the_earlier_files_and_no_temp_file(tmp_path):
    (tmp_path / "other.md").write_text("kept")
    (tmp_path / "page.md").mkdir()
    store = PageStore(tmp_path)

    with pytest.raises(OSError):
        store.write_page("page.md", "new\n")

    assert directory_of(tmp_path) == {"other.md": "kept", "page.md": None}


def test_the_page_names_are_the_files_in_the_directory(tmp_path):
    (tmp_path / "a.md").write_text("")
    (tmp_path / "a.labels.jsonl").write_text("")

    assert sorted(PageStore(tmp_path).page_names()) == ["a.labels.jsonl", "a.md"]


def test_a_missing_directory_holds_no_page_names(tmp_path):
    assert PageStore(tmp_path / "missing").page_names() == []
