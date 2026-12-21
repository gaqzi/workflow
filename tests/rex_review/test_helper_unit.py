"""Solitary units: the pure functions of the rex-review helper.

Names the helper must export (the design these tests pin):
  thread_is_valid(thread) -> bool
  file_path_is_valid(path) -> bool                no code point below 0x20 and no 0x7f
  environment_refusal(env) -> Refusal | None      Refusal has .message and .code
  file_refusal(path_as_given, problem) -> Refusal  problem is "missing" or "unreadable"
  usage_refusal() -> Refusal
  open_header(thread) -> str
  notes_message(notes_text, thread) -> str
  abort_message(thread) -> str
  paste_payload(message) -> str
  queue_key(path) -> str                          the main checkout's path made safe for a directory name, then "-" and the first 8 hex of the sha1 of the path
  state_root(home) -> pathlib.Path                home/.local/state/rex-review; the environment is not read
  item_path_is_valid(resolved, resolved_root) -> bool   an item directory directly inside a queue directory directly inside the root; "unsent" is no queue
  queue_path_is_valid(resolved, resolved_root) -> bool  a directory directly inside the root; "unsent" is no queue
  is_review_label(label, project) -> bool         the label starts with "review: <project> ("
  needs_settling(item, tab_found) -> bool         the item is aborted and unsent, or open with no review tab
  parse_window_list(stdout) -> list[Tab]          Tab has .id and .label
  parse_new_window(stdout) -> str                 the new tab's id
  parse_active_window(stdout) -> str              the session's active tab id (key active_window_id)
  parse_focused_block(stdout) -> str              a tab's focused pane id (key focused_block_id)
  unsent_slug(thread) -> str                      the file-name part of a thread
  unsent_file_name(stamp, slug, attempt) -> str   attempt 1 has no suffix
  utc_stamp(moment) -> str                        YYYYmmddTHHMMSSZ of an aware UTC datetime
  could_not_send_saved(block, path) -> str
  could_not_send_aborted(block) -> str
  could_not_send_notice(block) -> str
  pane_gone_message(block) -> str
  remote_control_off_message(block) -> str
  waiting(items) -> list[dict]                    "queued" items, sorted by seq
  queue_count(items) -> int                       items "open" plus items "queued"
  next_seq(items) -> int                          1 for none, else the highest seq + 1
  queued_message(thread, count) -> str
  no_such_file_message() -> str
  queue_unreadable_refusal(queue_path) -> Refusal
  vim_environment(item, directory, helper_command, token, seed_lines) -> dict   the eight REVIEW_* variables; REVIEW_SEED is the seed lines joined by spaces
  seed_reply_lines(text) -> list[str]             the reply lines to seed the notes with: bare lowercase "t<n>:", once each, in file order
  read_seed_lines(path) -> list[str]              seed_reply_lines of the utf-8 file, [] when it cannot be read or decoded
  token_hash(token) -> str                        the sha256 hex of the token
  token_matches(token, stored_hash) -> bool       False for None or an empty token; else the hash of the token equals stored_hash
  vim_argv(item, vim_script, editor="vim") -> list
  item_is_valid(item) -> bool                     needs str "project" and "session_name" among the str keys
  main_checkout(common_dir, cwd) -> str           the main checkout's path: the parent of git's common dir, resolved against cwd
  tab_label(project, count, from_session=None) -> str   "review: <project> (<count>)", plus " from <from_session>" when given
  open_session_name(items) -> str | None          the session_name of the "open" item, else None
  not_in_git_refusal() -> Refusal
  items_noun(count) -> str                        "1 item", else "<n> items"
  held_line(count) -> str                         "review: held <n item(s)> for recheck; run review held"
  with_held_line(message, count) -> str           the message alone for 0, else it and a newline and the held line
  waiting_screen_text(thread, count) -> str       "waiting: <thread> rechecking <n item(s)> (r releases all)"
  items_to_hold(items, session, block) -> list    the "queued" and still "held" items of that pane, by seq
  held_items(items) -> list                       the "held" items, by seq
  held_listing_line(item) -> str                  "<seq>\t<thread>\t<file>"
  parse_release_args(args) -> int | None          the one all-digit argument as an int, else None
  parse_replace_args(args) -> (int, str) | None   an all-digit id and a file, nothing else, else None
  waiting_marker_bytes(thread) -> str            the OSC 7501 blocked/question record for the review tab, msg = base64 of the UTF-8 thread
  clear_marker_bytes() -> str                     the OSC 7501 clear record of id review
  held_item_refusal(items, session, block, seq) -> Refusal | None
      no "held" item with that seq: "review: no held item <seq>", 2; held but not
      queued by the pane (session, block): "review: item <seq> was queued by another pane", 2
Both parsers raise TerminalError on anything that is not the shape they know.

The refusal texts are literals from the brief's table. Each row is one case.
"""

import time
from datetime import UTC, datetime, timedelta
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
        pytest.param("abcXYZ019", id="letters_and_digits_are_valid"),
        pytest.param("a b", id="a_space_is_valid"),
        pytest.param("a.b", id="a_full_stop_is_valid"),
        pytest.param("a,b", id="a_comma_is_valid"),
        pytest.param("a:b", id="a_colon_is_valid"),
        pytest.param("a-b", id="a_hyphen_is_valid"),
        pytest.param("a_b", id="an_underscore_is_valid"),
        pytest.param("a/b", id="a_slash_is_valid"),
        pytest.param("a#1", id="a_hash_is_valid"),
        pytest.param("it's", id="a_single_quote_is_valid"),
        pytest.param('say "hi"', id="a_double_quote_is_valid"),
        pytest.param("caf\u00e9", id="a_non_ascii_letter_is_valid"),
    ],
)
def test_a_thread_of_allowed_characters_is_valid(helper, thread):
    assert helper.thread_is_valid(thread) is True


@pytest.mark.parametrize(
    "thread",
    [
        pytest.param(None, id="a_missing_thread_is_invalid"),
        pytest.param("", id="an_empty_thread_is_invalid"),
        pytest.param("a\nb", id="a_thread_with_a_newline_is_invalid"),
        pytest.param("a\rb", id="a_thread_with_a_carriage_return_is_invalid"),
        pytest.param("a\x1bb", id="a_thread_with_escape_is_invalid"),
        pytest.param("a\x1b[201~b", id="a_thread_that_closes_the_paste_is_invalid"),
        pytest.param("a; cmd", id="a_thread_with_a_semicolon_is_invalid"),
        pytest.param("a | b", id="a_thread_with_a_pipe_is_invalid"),
        pytest.param("a & b", id="a_thread_with_an_ampersand_is_invalid"),
        pytest.param("a$b", id="a_thread_with_a_dollar_is_invalid"),
        pytest.param("a`b", id="a_thread_with_a_backtick_is_invalid"),
        pytest.param("a<b", id="a_thread_with_a_less_than_is_invalid"),
        pytest.param("a>b", id="a_thread_with_a_greater_than_is_invalid"),
        pytest.param("a*b", id="a_thread_with_an_asterisk_is_invalid"),
        pytest.param("a?b", id="a_thread_with_a_question_mark_is_invalid"),
        pytest.param("a!b", id="a_thread_with_an_exclamation_mark_is_invalid"),
        pytest.param("a\\b", id="a_thread_with_a_backslash_is_invalid"),
        pytest.param("a{b}", id="a_thread_with_braces_is_invalid"),
        pytest.param("a[b]", id="a_thread_with_brackets_is_invalid"),
        pytest.param("a~b", id="a_thread_with_a_tilde_is_invalid"),
        pytest.param("a%b", id="a_thread_with_a_percent_is_invalid"),
        pytest.param("a@b", id="a_thread_with_an_at_sign_is_invalid"),
        pytest.param("a^b", id="a_thread_with_a_caret_is_invalid"),
        pytest.param("a=b", id="a_thread_with_an_equals_sign_is_invalid"),
        pytest.param("a+b", id="a_thread_with_a_plus_is_invalid"),
        pytest.param("a\tb", id="a_thread_with_a_tab_is_invalid"),
        pytest.param("a\u2713b", id="a_thread_with_a_non_letter_symbol_is_invalid"),
        pytest.param("(", id="a_thread_of_an_opening_parenthesis_is_invalid"),
        pytest.param(")", id="a_thread_of_a_closing_parenthesis_is_invalid"),
        pytest.param("/(e:'cmd':)", id="a_thread_with_a_glob_qualifier_is_invalid"),
    ],
)
def test_a_bad_thread_is_invalid(helper, thread):
    assert helper.thread_is_valid(thread) is False


def test_a_plain_file_path_is_valid(helper):
    assert helper.file_path_is_valid("/work/plans/plan.md") is True


def test_a_file_path_with_a_non_ascii_letter_is_valid(helper):
    assert helper.file_path_is_valid("/work/plans/caf\u00e9.md") is True


@pytest.mark.parametrize(
    "path",
    [
        pytest.param("/work/a\nb.md", id="a_path_with_a_newline_is_invalid"),
        pytest.param("/work/a\rb.md", id="a_path_with_a_carriage_return_is_invalid"),
        pytest.param("/work/a\tb.md", id="a_path_with_a_tab_is_invalid"),
        pytest.param("/work/a\x1bb.md", id="a_path_with_escape_is_invalid"),
        pytest.param("/work/a\x7fb.md", id="a_path_with_delete_is_invalid"),
        pytest.param("/work/a\x01b.md", id="a_path_with_a_low_control_is_invalid"),
        pytest.param(
            "/work/a\x1b[201~\nrm -rf ~\n.md",
            id="a_path_that_closes_the_paste_is_invalid",
        ),
    ],
)
def test_a_file_path_with_a_control_character_is_invalid(helper, path):
    assert helper.file_path_is_valid(path) is False


def test_state_root_is_under_the_home_it_is_given(helper):
    assert helper.state_root("/h") == Path("/h/.local/state/rex-review")


ROOT = Path("/s/rex-review")


@pytest.mark.parametrize(
    "resolved, want",
    [
        pytest.param(
            "/s/rex-review/q/i1", True, id="an_item_inside_a_queue_inside_the_root"
        ),
        pytest.param("/s/rex-review", False, id="the_root_itself"),
        pytest.param("/s/rex-review/q", False, id="a_queue_is_not_an_item"),
        pytest.param("/s/rex-review/q/i1/deeper", False, id="too_deep"),
        pytest.param("/s/other/q/i1", False, id="outside_the_root"),
        pytest.param(
            "/s/rex-review-evil/q/i1",
            False,
            id="a_sibling_whose_name_starts_with_the_root_name",
        ),
        pytest.param("/s/rex-review/unsent/i1", False, id="under_unsent"),
    ],
)
def test_item_path_is_valid_only_for_an_item_directly_in_a_queue_in_the_root(
    helper, resolved, want
):
    assert helper.item_path_is_valid(Path(resolved), ROOT) is want


@pytest.mark.parametrize(
    "resolved, want",
    [
        pytest.param(
            "/s/rex-review/q", True, id="a_directory_directly_inside_the_root"
        ),
        pytest.param("/s/rex-review", False, id="the_root_itself"),
        pytest.param("/s/rex-review/q/i1", False, id="too_deep"),
        pytest.param("/s/other/q", False, id="outside_the_root"),
        pytest.param(
            "/s/rex-review-evil/q",
            False,
            id="a_sibling_whose_name_starts_with_the_root_name",
        ),
        pytest.param("/s/rex-review/unsent", False, id="unsent_is_not_a_queue"),
    ],
)
def test_queue_path_is_valid_only_for_a_directory_directly_in_the_root(
    helper, resolved, want
):
    assert helper.queue_path_is_valid(Path(resolved), ROOT) is want


@pytest.mark.parametrize(
    "label, project, want",
    [
        pytest.param(
            "review: proj (1)", "proj", True, id="the_prefix_with_the_project"
        ),
        pytest.param(
            "review: proj (12) from build",
            "proj",
            True,
            id="text_after_the_count_still_matches",
        ),
        pytest.param(
            "review: foo-bar (1)",
            "foo",
            False,
            id="a_project_that_only_starts_with_the_name_does_not_match",
        ),
        pytest.param(
            "review: foo (1)",
            "foo-bar",
            False,
            id="a_project_whose_name_is_longer_does_not_match",
        ),
        pytest.param("review: other (1)", "proj", False, id="another_project"),
        pytest.param("review: proj", "proj", False, id="no_count_does_not_match"),
        pytest.param("review", "proj", False, id="a_bare_review_does_not_match"),
        pytest.param(
            "review:proj (1)", "proj", False, id="a_missing_space_does_not_match"
        ),
        pytest.param(
            "my review: proj (1)", "proj", False, id="the_prefix_must_start_the_label"
        ),
        pytest.param(
            "Review: proj (1)", "proj", False, id="the_prefix_is_case_sensitive"
        ),
    ],
)
def test_review_label_is_the_prefix_for_the_project(helper, label, project, want):
    assert helper.is_review_label(label, project) is want


@pytest.mark.parametrize(
    "overrides, tab_found, want",
    [
        pytest.param(
            {"state": "aborted"},
            False,
            True,
            id="an_aborted_review_not_yet_told_is_settled",
        ),
        pytest.param(
            {"state": "aborted"},
            True,
            True,
            id="an_aborted_review_not_yet_told_is_settled_with_a_tab",
        ),
        pytest.param(
            {"state": "aborted", "abort_sent": True},
            False,
            False,
            id="an_aborted_review_already_told_is_not_settled",
        ),
        pytest.param(
            {"state": "open"}, False, True, id="an_open_review_without_a_tab_is_settled"
        ),
        pytest.param(
            {"state": "open"},
            True,
            False,
            id="an_open_review_with_a_tab_is_not_settled",
        ),
        pytest.param(
            {"state": "open", "abort_sent": True},
            False,
            True,
            id="an_open_review_without_a_tab_is_settled_even_if_told",
        ),
        pytest.param(
            {"state": "queued"}, False, False, id="a_queued_item_is_not_settled"
        ),
        pytest.param({"state": "held"}, False, False, id="a_held_item_is_not_settled"),
        pytest.param(
            {"state": "submitted"}, False, False, id="a_submitted_item_is_not_settled"
        ),
    ],
)
def test_needs_settling_for_an_unsent_abort_or_an_open_review_without_a_tab(
    helper, overrides, tab_found, want
):
    assert helper.needs_settling(project_item(**overrides), tab_found) is want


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


def test_parse_active_window_reads_the_active_window_id(helper):
    assert helper.parse_active_window('{"active_window_id": "w2"}') == "w2"


@pytest.mark.parametrize(
    "stdout",
    [
        pytest.param("", id="empty_output"),
        pytest.param("w2", id="output_that_is_not_json"),
        pytest.param("[]", id="a_json_list"),
        pytest.param("{}", id="an_object_without_an_active_window_id"),
        pytest.param(
            '{"active_window_id": 2}', id="an_active_window_id_that_is_a_number"
        ),
    ],
)
def test_parse_active_window_refuses_anything_else(helper, stdout):
    with pytest.raises(helper.TerminalError):
        helper.parse_active_window(stdout)


def test_parse_focused_block_reads_the_focused_block_id(helper):
    assert helper.parse_focused_block('{"focused_block_id": "b7"}') == "b7"


@pytest.mark.parametrize(
    "stdout",
    [
        pytest.param("", id="empty_output"),
        pytest.param("b7", id="output_that_is_not_json"),
        pytest.param("[]", id="a_json_list"),
        pytest.param("{}", id="an_object_without_a_focused_block_id"),
        pytest.param(
            '{"focused_block_id": 7}', id="a_focused_block_id_that_is_a_number"
        ),
    ],
)
def test_parse_focused_block_refuses_anything_else(helper, stdout):
    with pytest.raises(helper.TerminalError):
        helper.parse_focused_block(stdout)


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
    moment = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)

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


def test_pane_gone_message_names_the_pane_and_says_nothing_else(helper):
    assert helper.pane_gone_message("P") == "review: pane P is gone"


def test_remote_control_off_message_names_the_pane_and_where_to_turn_it_on(helper):
    assert helper.remote_control_off_message("P") == (
        "review: cannot show pane P; "
        "turn on Remote Control in Rex Settings, under Rex Server"
    )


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


def entry(state, seq, id="i"):
    return {"id": id, "state": state, "seq": seq}


@pytest.mark.parametrize(
    "items, want",
    [
        pytest.param([], [], id="no_items_wait_for_nothing"),
        pytest.param(
            [entry("open", 1), entry("submitted", 2), entry("aborted", 3)],
            [],
            id="items_that_are_not_queued_do_not_wait",
        ),
        pytest.param(
            [entry("skipped", 1), entry("unsent", 2), entry("queued", 3)],
            [entry("queued", 3)],
            id="a_skipped_or_unsent_item_does_not_wait",
        ),
        pytest.param(
            [entry("queued", 3, id="a"), entry("queued", 2, id="z")],
            [entry("queued", 2, id="z"), entry("queued", 3, id="a")],
            id="waiting_items_come_in_seq_order_not_id_order",
        ),
    ],
)
def test_waiting_is_the_queued_items_in_arrival_order(helper, items, want):
    assert helper.waiting(items) == want


@pytest.mark.parametrize(
    "items, want",
    [
        pytest.param([], 0, id="an_empty_queue_counts_zero"),
        pytest.param([entry("open", 1)], 1, id="the_open_review_counts"),
        pytest.param([entry("queued", 1)], 1, id="a_waiting_review_counts"),
        pytest.param(
            [entry("open", 1), entry("queued", 2), entry("queued", 3)],
            3,
            id="the_open_review_and_those_waiting_count",
        ),
        pytest.param(
            [
                entry("open", 4),
                entry("submitted", 1),
                entry("aborted", 2),
                entry("unsent", 3),
                entry("skipped", 5),
            ],
            1,
            id="finished_items_do_not_count",
        ),
    ],
)
def test_queue_count_is_the_open_review_plus_those_waiting(helper, items, want):
    assert helper.queue_count(items) == want


@pytest.mark.parametrize(
    "items, want",
    [
        pytest.param([], 1, id="the_first_item_is_1"),
        pytest.param([entry("open", 1)], 2, id="one_item_makes_the_next_2"),
        pytest.param(
            [entry("submitted", 1), entry("queued", 5), entry("aborted", 3)],
            6,
            id="the_highest_seq_wins_whatever_the_order",
        ),
        pytest.param(
            [entry("submitted", 1), entry("skipped", 4)],
            5,
            id="finished_items_still_count_for_the_seq",
        ),
    ],
)
def test_next_seq_is_one_after_the_highest_seq(helper, items, want):
    assert helper.next_seq(items) == want


def test_notes_message_drops_only_trailing_blank_lines_keeping_unanswered_replies(
    helper,
):
    got = helper.notes_message("# T\n\nt16: yes\n\nt11:\n\n", "T")

    assert got == "# T\n\nt16: yes\n\nt11:"


def test_queued_message_names_the_thread_and_the_count(helper):
    got = helper.queued_message("wf-B: second", 3)

    assert got == "review: queued wf-B: second (3 in queue)"


def test_no_such_file_message_says_skipped(helper):
    got = helper.no_such_file_message()

    assert got == "review: no such file, skipped"


def test_queue_unreadable_refusal_names_the_queue_with_exit_two(helper):
    got = helper.queue_unreadable_refusal(Path("/s/rex-review/S1"))

    assert shape(got) == ("review: cannot read queue /s/rex-review/S1", 2)


def test_vim_environment_is_the_seven_review_variables(helper):
    item = {"file": "/work/plan.md", "thread": THREAD}

    got = helper.vim_environment(
        item,
        Path("/s/rex-review/S1/i1"),
        ["/interpreters/python3", "/plugins/rex-review/scripts/review"],
        "0123456789abcdef0123456789abcdef",
        ["t16:", "t11:"],
    )

    assert got == {
        "REVIEW_PYTHON": "/interpreters/python3",
        "REVIEW_HELPER": "/plugins/rex-review/scripts/review",
        "REVIEW_ITEM": "/s/rex-review/S1/i1",
        "REVIEW_FILE": "/work/plan.md",
        "REVIEW_NOTES": "/s/rex-review/S1/i1/notes.md",
        "REVIEW_THREAD": THREAD,
        "REVIEW_TOKEN": "0123456789abcdef0123456789abcdef",
        "REVIEW_SEED": "t16: t11:",
    }


def test_vim_environment_seed_is_empty_for_no_seed_lines(helper):
    item = {"file": "/work/plan.md", "thread": THREAD}

    got = helper.vim_environment(
        item, Path("/s/i1"), ["/p/python3", "/h/review"], "tok", []
    )

    assert got["REVIEW_SEED"] == ""


SEED_CASES = [
    pytest.param(
        "## T16: Keep gherkin?\n## T11: a\n## T12: b\n## T13: c\n",
        ["t16:", "t11:", "t12:", "t13:"],
        id="ask headings seed one line each in file order",
    ),
    pytest.param("T3:\nt4:  \nT3:\n", ["t3:", "t4:"], id="bare lines seed once each"),
    pytest.param(
        "### Details\n- T2 wf-x (Swap the parser): ...\nT5 (call): ...\n",
        [],
        id="lines that are not asks seed nothing",
    ),
    pytest.param(
        "#t7: x\n# t8:\n", ["t7:", "t8:"], id="heading marks of any depth and spacing"
    ),
    pytest.param(
        "## T9: x\nT9:\n", ["t9:"], id="a heading and a bare line of one ask seed once"
    ),
    pytest.param(
        "t16: yes\nT5: call\n",
        [],
        id="answers and prose lines that only start with t<n>: seed nothing",
    ),
]


@pytest.mark.parametrize("text, want", SEED_CASES)
def test_seed_reply_lines_are_the_asks_of_the_text(helper, text, want):
    assert helper.seed_reply_lines(text) == want


def test_read_seed_lines_reads_the_file_as_utf8(helper, tmp_path):
    path = tmp_path / "asks.md"
    path.write_text("## T1: caf\u00e9?\n", encoding="utf-8")

    assert helper.read_seed_lines(path) == ["t1:"]


def test_read_seed_lines_is_empty_for_a_missing_file(helper, tmp_path):
    assert helper.read_seed_lines(tmp_path / "gone.md") == []


def test_read_seed_lines_is_empty_for_a_file_that_is_not_utf8(helper, tmp_path):
    path = tmp_path / "asks.md"
    path.write_bytes(b"## T1: \xff\xfe\n")

    assert helper.read_seed_lines(path) == []


def test_token_hash_is_the_sha256_hex_of_the_token(helper):
    got = helper.token_hash("0123456789abcdef0123456789abcdef")

    assert got == "3eb1bd439947eb762998e566ccc2e099c791118b2f40579cc4f7da2b5061b7f9"


@pytest.mark.parametrize(
    "token, stored, expected",
    [
        pytest.param(
            "0123456789abcdef0123456789abcdef",
            "3eb1bd439947eb762998e566ccc2e099c791118b2f40579cc4f7da2b5061b7f9",
            True,
            id="the_token_of_the_stored_hash",
        ),
        pytest.param(
            "fedcba9876543210fedcba9876543210",
            "3eb1bd439947eb762998e566ccc2e099c791118b2f40579cc4f7da2b5061b7f9",
            False,
            id="another_token",
        ),
        pytest.param(
            "",
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            False,
            id="an_empty_token_even_against_the_hash_of_nothing",
        ),
        pytest.param(
            None,
            "3eb1bd439947eb762998e566ccc2e099c791118b2f40579cc4f7da2b5061b7f9",
            False,
            id="no_token",
        ),
    ],
)
def test_token_matches_only_the_token_that_hashes_to_the_stored_value(
    helper, token, stored, expected
):
    assert helper.token_matches(token, stored) is expected


def test_vim_argv_loads_the_review_script_and_opens_the_items_file(helper):
    item = {"file": "/work/plan.md", "thread": THREAD}

    assert helper.vim_argv(item, "/p/review.vim") == [
        "vim",
        "-S",
        "/p/review.vim",
        "--",
        "/work/plan.md",
    ]


def test_vim_argv_starts_the_editor_it_is_given(helper):
    item = {"file": "/work/plan.md", "thread": THREAD}

    assert helper.vim_argv(item, "/p/review.vim", "nvim") == [
        "nvim",
        "-S",
        "/p/review.vim",
        "--",
        "/work/plan.md",
    ]


def project_item(**overrides):
    return {
        "file": "/work/plan.md",
        "thread": THREAD,
        "session": "S1",
        "block": "B1",
        "project": "skills--private",
        "session_name": "planning",
        "state": "open",
        "abort_sent": False,
        "seq": 1,
        **overrides,
    }


def test_an_item_with_every_field_is_valid(helper):
    assert helper.item_is_valid(project_item()) is True


@pytest.mark.parametrize(
    "item",
    [
        pytest.param(
            {k: v for k, v in project_item().items() if k != "project"},
            id="an_item_without_a_project_is_invalid",
        ),
        pytest.param(
            project_item(project=7), id="a_project_that_is_not_text_is_invalid"
        ),
    ],
)
def test_an_item_with_a_bad_project_is_invalid(helper, item):
    assert helper.item_is_valid(item) is False


@pytest.mark.parametrize(
    "item",
    [
        pytest.param(
            {k: v for k, v in project_item().items() if k != "session_name"},
            id="an_item_without_a_session_name_is_invalid",
        ),
        pytest.param(
            project_item(session_name=7),
            id="a_session_name_that_is_not_text_is_invalid",
        ),
    ],
)
def test_an_item_with_a_bad_session_name_is_invalid(helper, item):
    assert helper.item_is_valid(item) is False


@pytest.mark.parametrize(
    "common_dir, cwd, want",
    [
        pytest.param(
            ".git",
            "/w/skills--private",
            "/w/skills--private",
            id="a_relative_git_dir_is_resolved_against_the_cwd",
        ),
        pytest.param(
            "/w/skills--private/.git",
            "/elsewhere",
            "/w/skills--private",
            id="an_absolute_git_dir_ignores_the_cwd",
        ),
        pytest.param(
            "/w/skills--private/.git",
            "/w/skills--private/.claude/worktrees/x",
            "/w/skills--private",
            id="a_worktree_is_the_main_checkout",
        ),
        pytest.param(
            "../.git",
            "/w/skills--private/sub",
            "/w/skills--private",
            id="a_git_dir_up_the_tree_is_normalised",
        ),
    ],
)
def test_main_checkout_is_the_parent_of_the_git_common_dir(
    helper, common_dir, cwd, want
):
    assert helper.main_checkout(common_dir, cwd) == want


@pytest.mark.parametrize(
    "project, count, from_session, want",
    [
        pytest.param(
            "skills--private",
            1,
            None,
            "review: skills--private (1)",
            id="without_a_session_the_label_names_the_project_and_the_count",
        ),
        pytest.param(
            "proj",
            12,
            None,
            "review: proj (12)",
            id="a_count_of_two_digits_is_written_whole",
        ),
        pytest.param(
            "skills--private",
            1,
            "build",
            "review: skills--private (1) from build",
            id="a_session_is_named_after_from",
        ),
        pytest.param(
            "proj",
            2,
            "my plan",
            "review: proj (2) from my plan",
            id="a_session_name_with_a_space_is_written_whole",
        ),
    ],
)
def test_tab_label_is_review_project_count_and_the_session_it_came_from(
    helper, project, count, from_session, want
):
    assert helper.tab_label(project, count, from_session) == want


def test_tab_label_takes_no_session_by_default(helper):
    assert helper.tab_label("proj", 3) == "review: proj (3)"


@pytest.mark.parametrize("from_session", [None, "build"])
def test_a_tab_label_is_a_review_label_for_its_project(helper, from_session):
    label = helper.tab_label("skills--private", 1, from_session)

    assert helper.is_review_label(label, "skills--private") is True


@pytest.mark.parametrize(
    "items, want",
    [
        pytest.param(
            [project_item(session_name="build", state="open")],
            "build",
            id="the_open_items_session_names_the_label",
        ),
        pytest.param(
            [
                project_item(session_name="build", state="queued", seq=2),
                project_item(session_name="planning", state="open", seq=1),
            ],
            "planning",
            id="a_waiting_item_does_not_name_the_label",
        ),
        pytest.param(
            [project_item(session_name="build", state="queued", seq=2)],
            None,
            id="without_an_open_item_there_is_no_name",
        ),
        pytest.param(
            [project_item(session_name="build", state="submitted")],
            None,
            id="a_finished_item_does_not_name_the_label",
        ),
        pytest.param([], None, id="without_items_there_is_no_name"),
    ],
)
def test_open_session_name_is_the_open_items_session_name_else_none(
    helper, items, want
):
    assert helper.open_session_name(items) == want


def test_not_in_git_refusal_names_git_with_exit_two(helper):
    assert shape(helper.not_in_git_refusal()) == (
        "review: not in a git repository",
        2,
    )


@pytest.mark.parametrize(
    "count, want",
    [
        pytest.param(0, "0 items", id="none"),
        pytest.param(1, "1 item", id="one"),
        pytest.param(2, "2 items", id="two"),
        pytest.param(12, "12 items", id="many"),
    ],
)
def test_items_noun_is_singular_only_for_one(helper, count, want):
    assert helper.items_noun(count) == want


@pytest.mark.parametrize(
    "count, want",
    [
        pytest.param(1, "review: held 1 item for recheck; run review held", id="one"),
        pytest.param(2, "review: held 2 items for recheck; run review held", id="two"),
    ],
)
def test_held_line_counts_the_items_and_says_how_to_list_them(helper, count, want):
    assert helper.held_line(count) == want


@pytest.mark.parametrize(
    "count, want",
    [
        pytest.param(0, "# wf-A: first\nT1", id="nothing_held_adds_no_line"),
        pytest.param(
            2,
            "# wf-A: first\nT1\nreview: held 2 items for recheck; run review held",
            id="held_adds_the_line_on_its_own_row",
        ),
    ],
)
def test_with_held_line_adds_the_line_only_when_something_is_held(helper, count, want):
    assert helper.with_held_line("# wf-A: first\nT1", count) == want


@pytest.mark.parametrize(
    "count, want",
    [
        pytest.param(
            1, "waiting: wf-A: first rechecking 1 item (r releases all)", id="one"
        ),
        pytest.param(
            3, "waiting: wf-A: first rechecking 3 items (r releases all)", id="three"
        ),
    ],
)
def test_waiting_screen_text_names_the_thread_and_the_held_count(helper, count, want):
    assert helper.waiting_screen_text("wf-A: first", count) == want


def pane_entry(state, seq, session="S1", block="B1", id="i"):
    return {"id": id, "state": state, "seq": seq, "session": session, "block": block}


@pytest.mark.parametrize(
    "items, want",
    [
        pytest.param([], [], id="no_items"),
        pytest.param(
            [pane_entry("queued", 3, id="c"), pane_entry("queued", 2, id="b")],
            ["b", "c"],
            id="the_pane_queued_items_in_seq_order",
        ),
        pytest.param(
            [pane_entry("queued", 2, block="B2", id="b")], [], id="another_block"
        ),
        pytest.param(
            [pane_entry("queued", 2, session="S2", id="b")], [], id="another_session"
        ),
        pytest.param(
            [
                pane_entry("open", 1, id="a"),
                pane_entry("held", 2, id="b"),
                pane_entry("submitted", 3, id="c"),
                pane_entry("queued", 4, id="d"),
            ],
            ["b", "d"],
            id="queued_and_still_held_items_only",
        ),
        pytest.param(
            [pane_entry("held", 2, id="b"), pane_entry("held", 3, block="B2", id="c")],
            ["b"],
            id="a_held_item_of_another_pane_is_left_alone",
        ),
        pytest.param(
            [pane_entry("queued", 4, id="d"), pane_entry("held", 2, id="b")],
            ["b", "d"],
            id="held_and_queued_items_mixed_in_seq_order",
        ),
    ],
)
def test_items_to_hold_is_the_pane_queued_and_held_items_in_arrival_order(
    helper, items, want
):
    got = [i["id"] for i in helper.items_to_hold(items, "S1", "B1")]

    assert got == want


@pytest.mark.parametrize(
    "items, want",
    [
        pytest.param([], [], id="no_items"),
        pytest.param(
            [
                entry("held", 3, id="c"),
                entry("queued", 2, id="b"),
                entry("held", 1, id="a"),
            ],
            ["a", "c"],
            id="the_held_items_in_seq_order",
        ),
    ],
)
def test_held_items_are_the_held_ones_in_arrival_order(helper, items, want):
    assert [i["id"] for i in helper.held_items(items)] == want


def test_held_listing_line_is_seq_thread_and_file_separated_by_tabs(helper):
    line = helper.held_listing_line(
        {"seq": 2, "thread": "wf-B: second", "file": "/work/b.md"}
    )

    assert line == "2\twf-B: second\t/work/b.md"


def test_queue_count_counts_held_items_with_the_open_and_waiting_ones(helper):
    items = [entry("open", 1), entry("queued", 2), entry("held", 3), entry("held", 4)]

    assert helper.queue_count(items) == 4


def test_waiting_leaves_out_held_items(helper):
    items = [entry("held", 1, id="a"), entry("queued", 2, id="b")]

    assert [i["id"] for i in helper.waiting(items)] == ["b"]


@pytest.mark.parametrize(
    "args, want",
    [
        pytest.param(["2"], 2, id="an_id"),
        pytest.param(["12"], 12, id="two_digits"),
        pytest.param([], None, id="no_id"),
        pytest.param([""], None, id="empty"),
        pytest.param(["x"], None, id="not_a_number"),
        pytest.param(["2x"], None, id="digits_then_text"),
        pytest.param(["-2"], None, id="negative"),
        pytest.param(["1.5"], None, id="decimal"),
        pytest.param(["2", "3"], None, id="two_ids"),
    ],
)
def test_parse_release_args_takes_exactly_one_numeric_id(helper, args, want):
    assert helper.parse_release_args(args) == want


@pytest.mark.parametrize(
    "args, want",
    [
        pytest.param(["2", "b2.md"], (2, "b2.md"), id="an_id_and_a_file"),
        pytest.param([], None, id="nothing"),
        pytest.param(["2"], None, id="no_file"),
        pytest.param(["b2.md"], None, id="no_id"),
        pytest.param(["x", "b2.md"], None, id="id_not_a_number"),
        pytest.param(["-2", "b2.md"], None, id="negative_id"),
        pytest.param(["2", "b2.md", "c.md"], None, id="two_files"),
    ],
)
def test_parse_replace_args_takes_a_numeric_id_and_a_file_and_nothing_else(
    helper, args, want
):
    assert helper.parse_replace_args(args) == want


def held_entry(seq, state="held", session="S1", block="B1"):
    return {
        "id": f"i{seq}",
        "state": state,
        "seq": seq,
        "session": session,
        "block": block,
    }


@pytest.mark.parametrize(
    "items, seq, want",
    [
        pytest.param([held_entry(2)], 2, None, id="a_held_item_of_the_calling_pane"),
        pytest.param(
            [held_entry(2)],
            9,
            ("review: no held item 9", 2),
            id="an_id_not_in_the_queue",
        ),
        pytest.param(
            [held_entry(2, state="queued")],
            2,
            ("review: no held item 2", 2),
            id="an_item_that_is_queued_not_held",
        ),
        pytest.param(
            [held_entry(2, state="open")],
            2,
            ("review: no held item 2", 2),
            id="an_item_that_is_open",
        ),
        pytest.param(
            [held_entry(2, block="B2")],
            2,
            ("review: item 2 was queued by another pane", 2),
            id="held_by_another_block",
        ),
        pytest.param(
            [held_entry(2, session="S2")],
            2,
            ("review: item 2 was queued by another pane", 2),
            id="held_by_another_session",
        ),
        pytest.param(
            [held_entry(2, state="queued", block="B2")],
            2,
            ("review: no held item 2", 2),
            id="not_held_wins_over_another_pane",
        ),
    ],
)
def test_held_item_refusal_names_the_missing_or_foreign_item(helper, items, seq, want):
    assert shape(helper.held_item_refusal(items, "S1", "B1", seq)) == want


@pytest.mark.parametrize(
    "thread, want",
    [
        pytest.param(
            THREAD,
            "\x1b]7501;state=blocked:kind=question:app=rex-review:id=review:"
            "msg=d2YtWDogUmV4IHJldmlldw==\x1b\\",
            id="an_ascii_thread",
        ),
        pytest.param(
            "wf-Ö: café ✓",
            "\x1b]7501;state=blocked:kind=question:app=rex-review:id=review:"
            "msg=d2Ytw5Y6IGNhZsOpIOKckw==\x1b\\",
            id="a_non_ascii_thread_is_encoded_as_utf8",
        ),
    ],
)
def test_the_waiting_marker_carries_the_base64_of_the_thread(helper, thread, want):
    assert helper.waiting_marker_bytes(thread) == want


def test_the_clear_marker_clears_the_review_record(helper):
    assert helper.clear_marker_bytes() == "\x1b]7501;state=clear:id=review\x1b\\"
