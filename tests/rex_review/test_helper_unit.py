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
  queue_key(path) -> str                          the main checkout's path made safe for a directory name, then "-" and the first 8 hex of the sha1 of the path
  state_root(env) -> pathlib.Path
  is_review_label(label, project) -> bool         the label starts with "review: <project> ("
  needs_abort_notice(state=, abort_sent=, tab_found=) -> bool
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
  no_such_file_message(path) -> str
  queue_unreadable_refusal(queue_path) -> Refusal
  vim_environment(item, directory, helper_path) -> dict   the five REVIEW_* variables
  vim_argv(item, vim_script) -> list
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
    "path, want",
    [
        pytest.param(
            "/w/proj-x",
            "_w_proj-x-9e8d898c",
            id="slashes_become_underscores_and_the_hash_of_the_path_follows",
        ),
        pytest.param(
            "/home/u/work/my.repo",
            "_home_u_work_my.repo-8e319668",
            id="dots_dashes_and_underscores_are_kept",
        ),
        pytest.param(
            "/w/a b",
            "_w_a_b-a3ff7b74",
            id="other_characters_become_underscores",
        ),
        pytest.param(
            "/w/a_b",
            "_w_a_b-6f4555d2",
            id="paths_that_sanitize_alike_get_different_keys",
        ),
    ],
)
def test_queue_key_is_the_safe_path_then_the_hash_of_the_path(helper, path, want):
    assert helper.queue_key(path) == want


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


def test_queued_message_names_the_thread_and_the_count(helper):
    got = helper.queued_message("wf-B: second", 3)

    assert got == "review: queued wf-B: second (3 in queue)"


def test_no_such_file_message_names_the_path(helper):
    assert (
        helper.no_such_file_message("/work/gone.md")
        == "review: no such file: /work/gone.md"
    )


def test_queue_unreadable_refusal_names_the_queue_with_exit_two(helper):
    got = helper.queue_unreadable_refusal(Path("/s/rex-review/S1"))

    assert shape(got) == ("review: cannot read queue /s/rex-review/S1", 2)


def test_vim_environment_is_the_five_review_variables(helper):
    item = {"file": "/work/plan.md", "thread": THREAD}

    got = helper.vim_environment(
        item, Path("/s/rex-review/S1/i1"), "/plugins/rex-review/scripts/review"
    )

    assert got == {
        "REVIEW_HELPER": "/plugins/rex-review/scripts/review",
        "REVIEW_ITEM": "/s/rex-review/S1/i1",
        "REVIEW_FILE": "/work/plan.md",
        "REVIEW_NOTES": "/s/rex-review/S1/i1/notes.md",
        "REVIEW_THREAD": THREAD,
    }


def test_vim_argv_loads_the_review_script_and_opens_the_items_file(helper):
    item = {"file": "/work/plan.md", "thread": THREAD}

    assert helper.vim_argv(item, "/p/review.vim") == [
        "vim",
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
