"""Unit tests of how script/context prints the rules files of an area.

rules_body and render_rules are pure: file text in, section text out.
read_rules_file and render_rules_sections touch the filesystem, so each case
builds the shape under a tmp_path (the current directory for the test), as
test_decisions_output_unit.py does for output_refusal. A skipped file is None
and prints nothing, which is how it stays silent. The real entry point is
proved in test_context_blackbox.py.
"""

import os
import signal

import pytest

from project_setup.scripts import load_script

context = load_script("context")

TESTING = "---\npaths: src/api/**\n---\nTests drive the public entry point.\n---\nKeep fixtures small."
STYLE = "Name handlers after the verb.\n"


@pytest.mark.parametrize(
    "text, want",
    [
        pytest.param(
            "Name handlers after the verb.\n",
            "  Name handlers after the verb.\n",
            id="a_file_without_frontmatter_prints_whole_indented",
        ),
        pytest.param(
            "First.\nSecond.",
            "  First.\n  Second.\n",
            id="a_last_line_without_a_newline_still_ends_in_one",
        ),
        pytest.param(
            TESTING,
            "  Tests drive the public entry point.\n  ---\n  Keep fixtures small.\n",
            id="a_leading_frontmatter_block_is_stripped_and_later_dashes_print",
        ),
        pytest.param(
            "---\nTitle.\n",
            "  ---\n  Title.\n",
            id="an_opening_line_with_no_closing_line_is_not_frontmatter",
        ),
        pytest.param(
            "Intro.\n---\npaths: x\n---\nBody.\n",
            "  Intro.\n  ---\n  paths: x\n  ---\n  Body.\n",
            id="dashes_after_the_first_line_do_not_open_frontmatter",
        ),
        pytest.param(
            "--- \nkept: yes\n---\nBody.\n",
            "  --- \n  kept: yes\n  ---\n  Body.\n",
            id="an_opening_line_that_is_not_exactly_three_dashes_is_not_frontmatter",
        ),
        pytest.param(
            "---\npaths: x\n--- \nstill: front\n---\nBody.\n",
            "  Body.\n",
            id="a_closing_line_must_be_exactly_three_dashes",
        ),
        pytest.param(
            "One.\n\nTwo.\n",
            "  One.\n  \n  Two.\n",
            id="a_blank_line_is_indented_like_any_other",
        ),
        pytest.param(
            "---\npaths: x\n---\n",
            "",
            id="a_file_that_is_only_frontmatter_prints_no_lines",
        ),
    ],
)
def test_the_body_of_a_rules_file_loses_a_leading_frontmatter_block_and_indents_each_line(
    text, want
):
    assert context.rules_body(text) == want


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(TESTING, id="lf"),
        pytest.param(TESTING.replace("\n", "\r\n"), id="crlf"),
        pytest.param("\ufeff" + TESTING, id="bom_lf"),
        pytest.param("\ufeff" + TESTING.replace("\n", "\r\n"), id="bom_crlf"),
    ],
)
def test_a_rules_file_reads_the_same_with_crlf_line_endings_or_a_leading_bom(text):
    assert context.rules_body(text) == (
        "  Tests drive the public entry point.\n  ---\n  Keep fixtures small.\n"
    )


@pytest.mark.parametrize(
    "text, want",
    [
        pytest.param(
            "One\rTwo\nThree\n",
            "  One Two\n  Three\n",
            id="a_lone_carriage_return_is_not_a_line_ending",
        ),
        pytest.param(
            "One\ufeffTwo\n",
            "  One\ufeffTwo\n",
            id="a_bom_that_is_not_at_the_start_is_left_alone",
        ),
        pytest.param(
            "\ufeffOne\n\ufeffTwo\n",
            "  One\n  \ufeffTwo\n",
            id="only_the_bom_at_the_very_start_is_removed",
        ),
    ],
)
def test_only_a_crlf_ending_and_a_leading_bom_are_recognised(text, want):
    assert context.rules_body(text) == want


def test_a_rules_section_is_the_heading_with_the_name_then_the_indented_body():
    assert context.render_rules("testing", TESTING) == (
        "\n"
        "━━ Rules: testing\n"
        "\n"
        "  Tests drive the public entry point.\n"
        "  ---\n"
        "  Keep fixtures small.\n"
    )


def write(root, path, text):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)


def regular_rules(root):
    write(root, ".claude/rules/testing.md", TESTING)


def file_that_is_not_utf8(root):
    (root / ".claude" / "rules").mkdir(parents=True)
    (root / ".claude" / "rules" / "testing.md").write_bytes(
        b"Keep\xff fixtures small.\n"
    )


def nothing_yet(root):
    pass


def file_linked_outside(root):
    write(root, "outside/file.md", "Outside text.")
    (root / ".claude" / "rules").mkdir(parents=True)
    (root / ".claude" / "rules" / "testing.md").symlink_to(root / "outside" / "file.md")


def file_linked_to_a_root_file(root):
    write(root, "README.md", "Root text.")
    (root / ".claude" / "rules").mkdir(parents=True)
    (root / ".claude" / "rules" / "testing.md").symlink_to(root / "README.md")


def rules_directory_linked_outside(root):
    write(root, "outside/testing.md", "Outside text.")
    (root / ".claude").mkdir()
    (root / ".claude" / "rules").symlink_to(root / "outside")


def claude_directory_linked_outside(root):
    write(root, "outside/rules/testing.md", "Outside text.")
    (root / ".claude").symlink_to(root / "outside")


def file_that_is_a_fifo(root):
    (root / ".claude" / "rules").mkdir(parents=True)
    os.mkfifo(root / ".claude" / "rules" / "testing.md")


class OpenBlocked(Exception):
    """Not an OSError, so the code under test cannot swallow it as an unreadable file."""


@pytest.fixture
def open_that_blocks_fails_fast():
    # open() on a fifo with no writer waits forever; without this the test would hang instead of failing
    def fail(signum, frame):
        raise OpenBlocked("open() blocked on a rules file that is not a regular file")

    previous = signal.signal(signal.SIGALRM, fail)
    signal.alarm(2)
    yield
    signal.alarm(0)
    signal.signal(signal.SIGALRM, previous)


def read_after(layout, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    layout(tmp_path)
    return context.read_rules_file("testing")


def test_a_regular_rules_file_under_real_directories_is_read_as_written(
    monkeypatch, tmp_path
):
    assert read_after(regular_rules, monkeypatch, tmp_path) == TESTING


def test_a_rules_file_that_is_not_utf8_is_read_with_each_invalid_byte_replaced(
    monkeypatch, tmp_path
):
    assert (
        read_after(file_that_is_not_utf8, monkeypatch, tmp_path)
        == "Keep\ufffd fixtures small.\n"
    )


@pytest.mark.parametrize(
    "layout",
    [
        pytest.param(nothing_yet, id="the_file_is_missing"),
        pytest.param(
            file_linked_outside, id="the_file_is_a_link_to_a_file_outside_the_repo"
        ),
        pytest.param(
            file_linked_to_a_root_file,
            id="the_file_is_a_link_to_a_file_in_the_repo_root",
        ),
        pytest.param(
            rules_directory_linked_outside, id="the_rules_directory_is_a_link"
        ),
        pytest.param(
            claude_directory_linked_outside, id="the_claude_directory_is_a_link"
        ),
        pytest.param(file_that_is_a_fifo, id="the_file_is_a_fifo"),
    ],
)
@pytest.mark.usefixtures("open_that_blocks_fails_fast")
def test_a_rules_file_that_is_missing_behind_a_link_or_not_regular_is_not_read_and_says_nothing(
    layout, monkeypatch, tmp_path, capsys
):
    skipped = read_after(layout, monkeypatch, tmp_path)

    assert (skipped, capsys.readouterr().err) == (None, "")


def both_rules(root):
    regular_rules(root)
    write(root, ".claude/rules/style.md", STYLE)


def both_rules_with_testing_linked(root):
    file_linked_outside(root)
    write(root, ".claude/rules/style.md", STYLE)


def sections_after(layout, names, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    layout(tmp_path)
    return context.render_rules_sections(names)


def test_rules_files_print_as_sections_in_the_order_given(monkeypatch, tmp_path):
    assert sections_after(both_rules, ["style", "testing"], monkeypatch, tmp_path) == (
        "\n━━ Rules: style\n\n  Name handlers after the verb.\n"
        "\n━━ Rules: testing\n\n"
        "  Tests drive the public entry point.\n  ---\n  Keep fixtures small.\n"
    )


@pytest.mark.parametrize(
    "names",
    [
        pytest.param(
            ["style", "testing"], id="the_skipped_file_comes_after_the_readable_one"
        ),
        pytest.param(
            ["testing", "style"], id="the_skipped_file_comes_before_the_readable_one"
        ),
    ],
)
def test_a_skipped_rules_file_does_not_stop_its_sibling_and_says_nothing(
    names, monkeypatch, tmp_path, capsys
):
    sections = sections_after(
        both_rules_with_testing_linked, names, monkeypatch, tmp_path
    )

    assert (sections, capsys.readouterr().err) == (
        "\n━━ Rules: style\n\n  Name handlers after the verb.\n",
        "",
    )


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(TESTING, id="lf"),
        pytest.param(TESTING.replace("\n", "\r\n"), id="crlf"),
        pytest.param("﻿" + TESTING, id="bom_lf"),
        pytest.param("﻿" + TESTING.replace("\n", "\r\n"), id="bom_crlf"),
    ],
)
def test_a_rules_file_written_as_bytes_prints_the_same_section_with_crlf_or_a_bom(
    text, monkeypatch, tmp_path
):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "rules").mkdir()
    (tmp_path / "rules" / "r.md").write_bytes(text.encode("utf-8"))

    assert context.render_rules_sections(["r"], rules_dir="rules") == (
        "\n━━ Rules: r\n\n  Tests drive the public entry point.\n  ---\n  Keep fixtures small.\n"
    )
