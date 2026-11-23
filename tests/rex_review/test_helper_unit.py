"""Solitary units: the pure functions of the rex-review helper.

Names the helper must export (the design these tests pin):
  thread_is_valid(thread) -> bool
  environment_refusal(env) -> Refusal | None      Refusal has .message and .code
  file_refusal(path_as_given, problem) -> Refusal  problem is "missing" or "unreadable"
  usage_refusal() -> Refusal
  open_header(thread) -> str
  notes_message(notes_text, thread) -> str
  abort_message(thread) -> str
  paste_payload(message) -> str
  session_key(session) -> str
  state_root(env) -> pathlib.Path
  is_review_label(label) -> bool
  needs_abort_notice(state=, abort_sent=, tab_found=) -> bool
  parse_window_list(stdout) -> list[Tab]          Tab has .id and .label
  parse_new_window(stdout) -> str                 the new tab's id
  unsent_slug(thread) -> str                      the file-name part of a thread
  unsent_file_name(stamp, slug, attempt) -> str   attempt 1 has no suffix
  utc_stamp(moment) -> str                        YYYYmmddTHHMMSSZ of an aware UTC datetime
  could_not_send_saved(block, path) -> str
  could_not_send_aborted(block) -> str
  could_not_send_notice(block) -> str
Both parsers raise TerminalError on anything that is not the shape they know.

The refusal texts are literals from the brief's table. Each row is one case.
"""

import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

THREAD = "wf-X: Rex review"
USAGE = "usage: review open <file> --thread <text>"


def shape(refusal):
    return None if refusal is None else (refusal.message, refusal.code)


def test_a_plain_thread_is_valid(helper):
    assert helper.thread_is_valid(THREAD) is True


@pytest.mark.parametrize(
    "thread",
    [
        pytest.param(None, id="a_missing_thread_is_invalid"),
        pytest.param("", id="an_empty_thread_is_invalid"),
        pytest.param("a\nb", id="a_thread_with_a_newline_is_invalid"),
        pytest.param("a\rb", id="a_thread_with_a_carriage_return_is_invalid"),
        pytest.param("a\x1bb", id="a_thread_with_escape_is_invalid"),
        pytest.param("a\x1b[201~b", id="a_thread_that_closes_the_paste_is_invalid"),
    ],
)
def test_a_bad_thread_is_invalid(helper, thread):
    assert helper.thread_is_valid(thread) is False


@pytest.mark.parametrize(
    "env, want",
    [
        pytest.param(
            {"REX_SESSION": "S1", "REX_BLOCK": "B1"},
            None,
            id="inside_rex_is_not_refused",
        ),
        pytest.param(
            {"REX_BLOCK": "B1"},
            ("review: not inside Rex (REX_SESSION is unset)", 1),
            id="without_a_session_the_session_is_named",
        ),
        pytest.param(
            {"REX_SESSION": "S1"},
            ("review: not inside Rex (REX_BLOCK is unset)", 1),
            id="without_a_block_the_block_is_named",
        ),
        pytest.param(
            {},
            ("review: not inside Rex (REX_SESSION is unset)", 1),
            id="without_either_the_session_comes_first",
        ),
    ],
)
def test_environment_refusal_names_what_is_missing(helper, env, want):
    assert shape(helper.environment_refusal(env)) == want


@pytest.mark.parametrize(
    "path, problem, want",
    [
        pytest.param(
            "nope.md",
            "missing",
            ("review: no such file: nope.md", 2),
            id="a_missing_file_is_named_as_given",
        ),
        pytest.param(
            "docs/dir",
            "unreadable",
            ("review: cannot read docs/dir", 2),
            id="an_unreadable_path_is_named_as_given",
        ),
    ],
)
def test_file_refusal_names_the_path_as_given(helper, path, problem, want):
    assert shape(helper.file_refusal(path, problem)) == want


def test_usage_refusal_is_the_usage_line_with_exit_two(helper):
    assert shape(helper.usage_refusal()) == (USAGE, 2)


def test_the_header_is_the_thread_after_a_hash_and_a_space(helper):
    assert helper.open_header(THREAD) == "# wf-X: Rex review"


@pytest.mark.parametrize(
    "notes, want",
    [
        pytest.param(
            "# wf-X: Rex review\nT1: cut step 3\n",
            "# wf-X: Rex review\nT1: cut step 3",
            id="one_trailing_newline_is_dropped",
        ),
        pytest.param(
            "# wf-X: Rex review\nT1: cut step 3",
            "# wf-X: Rex review\nT1: cut step 3",
            id="notes_without_a_trailing_newline_are_kept_as_they_are",
        ),
        pytest.param(
            "# wf-X: Rex review\nT1: cut\n\n\n",
            "# wf-X: Rex review\nT1: cut",
            id="trailing_empty_lines_are_dropped",
        ),
        pytest.param(
            "# wf-X: Rex review\nT1: cut\n  \n\t\n",
            "# wf-X: Rex review\nT1: cut",
            id="trailing_whitespace_only_lines_are_dropped",
        ),
        pytest.param(
            "# wf-X: Rex review\n\nT1\n\nT2\n",
            "# wf-X: Rex review\n\nT1\n\nT2",
            id="blank_lines_between_notes_are_kept",
        ),
        pytest.param(
            "# wf-X: Rex review\n  indented  \n",
            "# wf-X: Rex review\n  indented  ",
            id="spaces_on_the_last_written_line_are_kept",
        ),
        pytest.param(
            "# wf-X: Rex review\n\n",
            "# wf-X: Rex review",
            id="a_header_with_only_blank_lines_sends_the_header",
        ),
        pytest.param(
            "",
            "# wf-X: Rex review",
            id="an_empty_file_falls_back_to_the_header",
        ),
        pytest.param(
            "\n  \n",
            "# wf-X: Rex review",
            id="a_file_of_blank_lines_falls_back_to_the_header",
        ),
        pytest.param(
            "# edited header\nT1\n",
            "# edited header\nT1",
            id="the_files_own_first_line_is_sent_as_written",
        ),
        pytest.param(
            "# wf-X: Rex review\nbad\x1b[201~x\n",
            "# wf-X: Rex review\nbad\x1b[201~x",
            id="escape_characters_are_kept",
        ),
    ],
)
def test_notes_message_trims_trailing_blanks_and_keeps_other_lines_as_written(
    helper, notes, want
):
    assert helper.notes_message(notes, THREAD) == want


def test_abort_message_is_the_header_and_the_abort_line(helper):
    assert (
        helper.abort_message(THREAD) == "# wf-X: Rex review\nreview: aborted, no notes"
    )


def test_paste_payload_wraps_the_message_in_bracketed_paste_markers(helper):
    assert helper.paste_payload("# T\nA") == "\x1b[200~# T\nA\x1b[201~"


@pytest.mark.parametrize(
    "session, want",
    [
        pytest.param("S1", "S1", id="a_plain_session_id_is_kept"),
        pytest.param("sess-1.2_x", "sess-1.2_x", id="dash_dot_and_underscore_are_kept"),
        pytest.param("a/b:c d", "a_b_c_d", id="other_characters_become_underscores"),
    ],
)
def test_session_key_replaces_characters_outside_the_safe_set(helper, session, want):
    assert helper.session_key(session) == want


@pytest.mark.parametrize(
    "env, want",
    [
        pytest.param(
            {"XDG_STATE_HOME": "/x", "HOME": "/h"},
            "/x/rex-review",
            id="the_xdg_state_home_wins",
        ),
        pytest.param(
            {"HOME": "/h"},
            "/h/.local/state/rex-review",
            id="without_xdg_it_is_under_home",
        ),
        pytest.param(
            {"XDG_STATE_HOME": "", "HOME": "/h"},
            "/h/.local/state/rex-review",
            id="an_empty_xdg_state_home_counts_as_unset",
        ),
    ],
)
def test_state_root_follows_xdg_state_home(helper, env, want):
    assert helper.state_root(env) == Path(want)


@pytest.mark.parametrize(
    "label, want",
    [
        pytest.param("review: open", True, id="review_colon_space_matches"),
        pytest.param("review: proj (2)", True, id="any_text_after_the_prefix_matches"),
        pytest.param("review", False, id="a_bare_review_does_not_match"),
        pytest.param("review:open", False, id="a_missing_space_does_not_match"),
        pytest.param("my review: open", False, id="the_prefix_must_start_the_label"),
        pytest.param("Review: open", False, id="the_prefix_is_case_sensitive"),
    ],
)
def test_review_label_is_a_prefix_match(helper, label, want):
    assert helper.is_review_label(label) is want


@pytest.mark.parametrize(
    "state, abort_sent, tab_found, want",
    [
        pytest.param(
            "open",
            False,
            False,
            True,
            id="an_open_review_without_a_tab_needs_the_notice",
        ),
        pytest.param(
            "open", True, False, False, id="an_already_sent_notice_is_not_sent_again"
        ),
        pytest.param(
            "open", False, True, False, id="a_review_with_a_tab_needs_no_notice"
        ),
        pytest.param(
            "submitted", False, False, False, id="a_submitted_review_needs_no_notice"
        ),
        pytest.param(
            "aborted", False, False, False, id="an_aborted_review_needs_no_notice"
        ),
    ],
)
def test_needs_abort_notice_only_for_an_open_unnoticed_review_without_a_tab(
    helper, state, abort_sent, tab_found, want
):
    assert (
        helper.needs_abort_notice(
            state=state, abort_sent=abort_sent, tab_found=tab_found
        )
        is want
    )


def test_parse_window_list_reads_a_json_list_of_windows(helper):
    stdout = (
        '[{"window_id": "w1", "label": "shell"},'
        ' {"window_id": "w2", "label": "review: open"}]'
    )

    tabs = helper.parse_window_list(stdout)

    assert [(t.id, t.label) for t in tabs] == [("w1", "shell"), ("w2", "review: open")]


def test_parse_window_list_reads_windows_under_a_windows_key(helper):
    stdout = '{"windows": [{"window_id": "w7", "label": "review: open"}]}'

    tabs = helper.parse_window_list(stdout)

    assert [(t.id, t.label) for t in tabs] == [("w7", "review: open")]


def test_parse_window_list_reads_an_empty_list_as_no_tabs(helper):
    assert helper.parse_window_list("[]") == []


@pytest.mark.parametrize(
    "stdout",
    [
        pytest.param("", id="empty_output"),
        pytest.param("not json", id="output_that_is_not_json"),
        pytest.param('{"x": 1}', id="an_object_without_a_windows_key"),
        pytest.param('"w1"', id="a_json_string"),
        pytest.param("[1]", id="a_window_that_is_not_an_object"),
        pytest.param('[{"label": "a"}]', id="a_window_without_an_id"),
        pytest.param('[{"window_id": "w1"}]', id="a_window_without_a_label"),
    ],
)
def test_parse_window_list_refuses_anything_else(helper, stdout):
    with pytest.raises(helper.TerminalError):
        helper.parse_window_list(stdout)


def test_parse_new_window_reads_the_window_id(helper):
    assert helper.parse_new_window('{"window_id": "w5"}') == "w5"


@pytest.mark.parametrize(
    "stdout",
    [
        pytest.param("", id="empty_output"),
        pytest.param("w5", id="output_that_is_not_json"),
        pytest.param("[]", id="a_json_list"),
        pytest.param("{}", id="an_object_without_a_window_id"),
    ],
)
def test_parse_new_window_refuses_anything_else(helper, stdout):
    with pytest.raises(helper.TerminalError):
        helper.parse_new_window(stdout)


@pytest.mark.parametrize(
    "thread, want",
    [
        pytest.param("wf-X: Rex review", "wf-X", id="the_text_before_the_first_colon"),
        pytest.param("a:b:c", "a", id="only_the_first_colon_counts"),
        pytest.param(
            "no colon here", "nocolonhere", id="no_colon_keeps_the_whole_text"
        ),
        pytest.param(
            "v1.2_final-draft",
            "v1.2_final-draft",
            id="dots_underscores_and_dashes_stay",
        ),
        pytest.param("../../etc: x", "....etc", id="slashes_of_a_path_are_dropped"),
        pytest.param("..", "..", id="two_dots_stay_as_text"),
        pytest.param("a/b:c", "ab", id="a_slash_before_the_colon_is_dropped"),
        pytest.param("///", "thread", id="nothing_left_becomes_thread"),
        pytest.param(
            ": only", "thread", id="an_empty_text_before_the_colon_becomes_thread"
        ),
        pytest.param("", "thread", id="an_empty_thread_becomes_thread"),
        pytest.param(
            "wf X/\u00e9\\ \t: z",
            "wfX",
            id="spaces_non_ascii_and_backslashes_are_dropped",
        ),
        pytest.param("a" * 300, "a" * 100, id="a_long_text_is_capped_at_a_hundred"),
        pytest.param(
            "a" * 300 + ": x", "a" * 100, id="a_long_text_before_a_colon_is_capped"
        ),
    ],
)
def test_unsent_slug_keeps_only_safe_characters_of_the_text_before_the_colon(
    helper, thread, want
):
    assert helper.unsent_slug(thread) == want


@pytest.mark.parametrize(
    "attempt, want",
    [
        pytest.param(
            1, "20261123T090507Z-wf-X.md", id="the_first_attempt_has_no_suffix"
        ),
        pytest.param(
            2, "20261123T090507Z-wf-X-2.md", id="the_second_attempt_ends_in_2"
        ),
        pytest.param(3, "20261123T090507Z-wf-X-3.md", id="the_third_attempt_ends_in_3"),
        pytest.param(
            12, "20261123T090507Z-wf-X-12.md", id="the_twelfth_attempt_ends_in_12"
        ),
    ],
)
def test_unsent_file_name_is_the_stamp_the_slug_and_the_attempt(helper, attempt, want):
    assert helper.unsent_file_name("20261123T090507Z", "wf-X", attempt) == want


def test_utc_stamp_is_the_date_a_T_the_time_and_a_Z(helper):
    moment = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)

    assert helper.utc_stamp(moment) == "20260102T030405Z"


def test_could_not_send_saved_names_the_pane_and_the_file(helper):
    got = helper.could_not_send_saved("P", "/s/rex-review/unsent/a.md")

    assert got == (
        "review: could not send to pane P; notes saved to "
        "/s/rex-review/unsent/a.md. Enter to close."
    )


def test_could_not_send_aborted_names_the_pane(helper):
    got = helper.could_not_send_aborted("P")

    assert got == "review: could not send to pane P. Enter to close."


def test_could_not_send_notice_names_the_pane_and_says_nothing_else(helper):
    assert helper.could_not_send_notice("P") == "review: could not send to pane P"


def test_real_now_is_utc_whatever_the_process_timezone(helper, monkeypatch):
    monkeypatch.setenv("TZ", "Asia/Tokyo")
    time.tzset()
    try:
        before = time.time()
        moment = helper.real_now()
        after = time.time()
    finally:
        monkeypatch.undo()
        time.tzset()

    assert (moment.utcoffset(), before - 5 <= moment.timestamp() <= after + 5) == (
        timedelta(0),
        True,
    )
