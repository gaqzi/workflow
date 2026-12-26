"""The pure functions of majordomo's dispatch-status script.

Solitary unit layer: data in, data out, no subprocess. `git worktree list` and
the discovery the list, `show` and `questions` do are covered by the black-box
test. `checkout_of` and `main(["waiting"])` run here with the script's `run`
replaced, over real folders and records under tmp_path, so no real tool runs.
The exception is the contract of `git rev-parse --git-common-dir`: its
`checkout_of` tests run against the fake and, marked slow, against real git.

State nouns:
- dispatch: one discovered dispatch, a dict with
    dir        ledger directory name ("A-alpha")
    status     parsed status dict, or None when there is no status file
    questions  text of questions.md, or None when absent
    ledger     path of the ledger directory
    worktree   path of the worktree holding the ledger, or None at the root
- agent_entry: one item of the parsed `claude agents --json --all` list.
- transcript paths: POSIX strings relative to the projects directory, the
  input of `session_transcripts` ("-slug/<uuid>.jsonl",
  "-slug/<uuid>/subagents/agent-1.jsonl").
- activity: `activity_line`'s arguments, the parsed status, the newest
  transcript write time and the clock. The default is a running dispatcher
  that wrote at 16:41 when it is 16:50, which is moving.
- run: a (project, dispatch) pair, the project being its main checkout's Path.
  A waiting dispatch is one whose feature record waits on work; the default is
  wf-x of the acceptance background.
- the collaborators of `read_projects`, doubled in memory: `checkout_of(folder)`
  gives the folder's main checkout, or None for a folder that is gone or in no
  git repository; `find_ledgers(project)` gives the (ledger dir, worktree)
  pairs of a project; `read_ledger(ledger_dir, worktree)` gives the dispatch
  there or raises.
- tools: the double of the script's `run`, answering `claude agents` with a
  listing and `git rev-parse --git-common-dir` by folder; a folder it has no
  answer for is in no git repository, and one that may not be entered raises
  PermissionError, as subprocess does.
The default dispatch is epic A of the acceptance background.
"""

import importlib.machinery
import importlib.util
import json
import os
import subprocess
from datetime import datetime
from pathlib import Path

import pytest
from dispatch_status_harness import git, record_file, write_ledger

SCRIPT = (
    Path(__file__).resolve().parent.parent
    / "workflow/skills/majordomo/script/dispatch-status"
)


def load_script():
    loader = importlib.machinery.SourceFileLoader("dispatch_status_script", str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


ds = load_script()

ROOT = "/repo"
B_ENTRY = "## B.1: Which date format?\nISO or local?\n"
A_ENTRY = "## A.2: Keep the old flag?\nIt is used by two callers.\n"


def status(**overrides):
    return {
        "epic": "A",
        "session": "aaaa0001",
        "state": "running",
        "story": "A.2",
        "questions": "0",
        "written": "2026-11-20T10:00",
        **overrides,
    }


def dispatch(**overrides):
    return {
        "dir": "A-alpha",
        "status": status(),
        "record": None,
        "questions": None,
        "long_commands": None,
        "ledger": f"{ROOT}/.dispatch/A-alpha",
        "worktree": None,
        **overrides,
    }


def dispatch_b(**overrides):
    return dispatch(
        **{
            "dir": "B-beta",
            "status": status(
                epic="B", session="bbbb0002", state="waiting on the human", story="B.1"
            ),
            "questions": B_ENTRY,
            "ledger": f"{ROOT}/.claude/worktrees/B-beta/.dispatch/B-beta",
            "worktree": f"{ROOT}/.claude/worktrees/B-beta",
            **overrides,
        }
    )


def no_status(**overrides):
    return dispatch(
        **{
            "dir": "C-gamma",
            "status": None,
            "ledger": f"{ROOT}/.dispatch/C-gamma",
            **overrides,
        }
    )


def agent_entry(**overrides):
    return {
        "id": "s1abcdef",
        "sessionId": "aaaa0001",
        "state": "running",
        "pid": 4242,
        **overrides,
    }


def listing(*entries):
    return list(entries)


SOCKETS = {"4242.sock"}
ACTIVITY = "activity: 16:41 moving"


STATUS_TEXT = (
    "epic: A\nsession: aaaa0001\nstate: running\nstory: A.2\nquestions: 0\n"
    "written: 2026-11-20T10:00\n"
)


def at(clock, second=0):
    hour, minute = clock.split(":")
    return datetime(2026, 12, 1, int(hour), int(minute), second)


def activity(**overrides):
    return {
        "status": status(),
        "newest": at("16:41"),
        "now": at("16:50"),
        **overrides,
    }


# invariant


def test_the_default_dispatch_is_listed_as_the_running_alive_epic_a():
    assert (
        ds.list_line(dispatch(), listing(agent_entry()), SOCKETS)
        == "A running A.2 questions:0 dispatcher:alive"
    )


# parse_status


def test_parse_status_reads_every_line_of_the_status_file():
    assert ds.parse_status(STATUS_TEXT) == status()


def test_parse_status_leaves_out_a_missing_line():
    text = "epic: A\nstate: running\nquestions: 0\nwritten: 2026-11-20T10:00\n"

    assert ds.parse_status(text) == {
        "epic": "A",
        "state": "running",
        "questions": "0",
        "written": "2026-11-20T10:00",
    }


def test_parse_status_keeps_a_value_that_holds_a_colon():
    assert (
        ds.parse_status("state: paused until 14:30\n")["state"] == "paused until 14:30"
    )


# state_word


@pytest.mark.parametrize(
    "state, want",
    [
        pytest.param("running", "running", id="a one word state is unchanged"),
        pytest.param(
            "paused until 14:30", "paused-until-14:30", id="a paused state gets hyphens"
        ),
        pytest.param(
            "waiting on the human",
            "waiting-on-the-human",
            id="a waiting state gets hyphens",
        ),
    ],
)
def test_state_word_hyphenates_spaces(state, want):
    assert ds.state_word(state) == want


# is_alive


@pytest.mark.parametrize(
    "session, entries, sockets, want",
    [
        pytest.param(
            "aaaa0001",
            [agent_entry(state="failed", pid=4242)],
            SOCKETS,
            True,
            id="failed with a pid is alive",
        ),
        pytest.param(
            "aaaa0001",
            [agent_entry(state="stopped", pid=None)],
            SOCKETS,
            False,
            id="stopped with no pid is stopped",
        ),
        pytest.param(
            "aaaa0001",
            [agent_entry(state="done", pid=4242)],
            SOCKETS,
            True,
            id="done with a pid is alive",
        ),
        pytest.param(
            "aaaa0001",
            [agent_entry(state="running", pid=None)],
            SOCKETS,
            False,
            id="running with no pid is stopped",
        ),
        pytest.param(
            "aaaa0001", [], SOCKETS, False, id="no entry for the session is stopped"
        ),
        pytest.param(
            "aaaa0001",
            [agent_entry(id="other", sessionId="S9")],
            SOCKETS,
            False,
            id="an entry for another session does not vouch",
        ),
        pytest.param(
            None,
            [agent_entry()],
            SOCKETS,
            False,
            id="a status with no session is stopped",
        ),
        pytest.param(
            "74cf4c52",
            [
                agent_entry(
                    id="74cf4c52", sessionId="74cf4c52-8492-44d0-9c80-ff9de4ed69c5"
                )
            ],
            SOCKETS,
            True,
            id="the short id matches the id field",
        ),
        pytest.param(
            "74cf4c52-8492-44d0-9c80-ff9de4ed69c5",
            [
                agent_entry(
                    id="74cf4c52", sessionId="74cf4c52-8492-44d0-9c80-ff9de4ed69c5"
                )
            ],
            SOCKETS,
            True,
            id="the full id matches the sessionId field",
        ),
        pytest.param(
            "aaaa0001",
            [agent_entry(pid=4242)],
            set(),
            False,
            id="a listed pid whose socket file is gone is stopped",
        ),
        pytest.param(
            "aaaa0001",
            [agent_entry(pid=4242)],
            {"9999.sock"},
            False,
            id="another pid's socket file does not vouch",
        ),
        pytest.param(
            "aaaa0001",
            [agent_entry(pid=None)],
            SOCKETS,
            False,
            id="a socket file with no listed pid is stopped",
        ),
    ],
)
def test_is_alive_needs_a_listed_pid_and_its_socket_file(
    session, entries, sockets, want
):
    assert ds.is_alive(session, entries, sockets) is want


# listing_is_blind


@pytest.mark.parametrize(
    "entries, want",
    [
        pytest.param(
            [agent_entry(pid=None), agent_entry(id="s2", pid=None)],
            True,
            id="no entry has a pid",
        ),
        pytest.param([], True, id="an empty listing"),
        pytest.param(
            [agent_entry(pid=None), agent_entry(id="s2", pid=4242)],
            False,
            id="one entry with a pid among others without",
        ),
    ],
)
def test_a_listing_is_blind_when_no_entry_has_a_pid(entries, want):
    assert ds.listing_is_blind(entries) is want


# count_questions, split_questions


def test_count_questions_counts_the_level_two_headings():
    text = "## A.1: First?\nbody\n\n### not an entry\n## A.2: Second?\nbody\n"

    assert ds.count_questions(text) == 2


def test_count_questions_of_a_text_with_no_entries_is_zero():
    assert ds.count_questions("# Questions\n") == 0


def test_split_questions_gives_each_entry_in_full_without_trailing_blank_lines():
    text = "## A.1: First?\nbody one\n\n\n## A.2: Second?\nbody two\n### detail\n\n"

    assert ds.split_questions(text) == [
        "## A.1: First?\nbody one",
        "## A.2: Second?\nbody two\n### detail",
    ]


# list_line


@pytest.mark.parametrize(
    "entry, agents, sockets, want",
    [
        pytest.param(
            dispatch_b(),
            listing(agent_entry(id="s2", sessionId="bbbb0002", pid=None)),
            SOCKETS,
            "B waiting-on-the-human B.1 questions:1 dispatcher:stopped",
            id="a waiting dispatch with one question and no pid",
        ),
        pytest.param(
            dispatch(status=status(state="paused until 14:30")),
            listing(agent_entry()),
            SOCKETS,
            "A paused-until-14:30 A.2 questions:0 dispatcher:alive",
            id="a paused state is written with hyphens",
        ),
        pytest.param(
            dispatch(status={k: v for k, v in status().items() if k != "story"}),
            listing(agent_entry()),
            SOCKETS,
            "A running questions:0 dispatcher:alive",
            id="a status with no story line gives no story",
        ),
        pytest.param(
            dispatch(status={k: v for k, v in status().items() if k != "session"}),
            listing(agent_entry()),
            SOCKETS,
            "A running A.2 questions:0 dispatcher:stopped",
            id="a status with no session line is stopped",
        ),
        pytest.param(
            no_status(),
            listing(agent_entry()),
            SOCKETS,
            "C-gamma no-status",
            id="a dispatch with no status file is named by its ledger directory",
        ),
        pytest.param(
            dispatch(),
            listing(agent_entry(pid=4242)),
            set(),
            "A running A.2 questions:0 dispatcher:stopped",
            id="a listed pid whose socket file is gone is stopped",
        ),
    ],
)
def test_list_line(entry, agents, sockets, want):
    assert ds.list_line(entry, agents, sockets) == want


# sort_dispatches


def test_sort_dispatches_orders_by_the_first_token_of_the_line():
    entries = [no_status(), dispatch_b(), dispatch()]

    assert [e["dir"] for e in ds.sort_dispatches(entries)] == [
        "A-alpha",
        "B-beta",
        "C-gamma",
    ]


def test_sort_dispatches_sorts_a_dispatch_with_no_status_by_its_directory_name():
    entries = [no_status(dir="B-gamma"), dispatch(), dispatch_b(dir="B-beta")]

    assert [e["dir"] for e in ds.sort_dispatches(entries)] == [
        "A-alpha",
        "B-beta",
        "B-gamma",
    ]


# find_dispatches


def test_find_dispatches_matches_the_status_epic():
    entries = [dispatch(), dispatch_b()]

    assert ds.find_dispatches("B", entries) == [dispatch_b()]


def test_find_dispatches_matches_a_no_status_directory_by_its_prefix():
    entries = [dispatch(), no_status()]

    assert ds.find_dispatches("C", entries) == [no_status()]


def test_find_dispatches_matches_nothing_for_an_unknown_epic():
    assert ds.find_dispatches("D", [dispatch(), dispatch_b(), no_status()]) == []


def test_find_dispatches_does_not_match_a_longer_epic_id_by_prefix():
    assert ds.find_dispatches("C", [no_status(dir="C2-delta")]) == []


# duplicates_for


def old_b(**overrides):
    return dispatch(
        **{
            "dir": "B-old",
            "status": status(epic="B", session="S9", state="landed"),
            "ledger": f"{ROOT}/.dispatch/B-old",
            **overrides,
        }
    )


def test_duplicates_for_names_both_ledger_paths_of_an_epic_with_two_ledgers():
    assert ds.duplicates_for([dispatch_b(), old_b()]) == [
        (
            "epic B has two ledgers: "
            "/repo/.claude/worktrees/B-beta/.dispatch/B-beta and /repo/.dispatch/B-old"
        )
    ]


def test_duplicates_for_counts_a_no_status_directory_for_the_epic_it_is_named_after():
    stray = no_status(dir="B-stray", ledger=f"{ROOT}/.dispatch/B-stray")

    assert ds.duplicates_for([dispatch_b(), stray]) == [
        (
            "epic B has two ledgers: "
            "/repo/.claude/worktrees/B-beta/.dispatch/B-beta and /repo/.dispatch/B-stray"
        )
    ]


def test_duplicates_for_finds_none_when_every_epic_has_one_ledger():
    assert ds.duplicates_for([dispatch(), dispatch_b(), no_status()]) == []


def wf_aaa_one(**overrides):
    return dispatch(
        **{
            "dir": "wf-aaa-one",
            "status": status(epic="wf-aaa"),
            "ledger": f"{ROOT}/.dispatch/wf-aaa-one",
            **overrides,
        }
    )


def wf_aaa_old(**overrides):
    return no_status(
        **{"dir": "wf-aaa-old", "ledger": f"{ROOT}/.dispatch/wf-aaa-old", **overrides}
    )


def wf_aaa_no_status(**overrides):
    return wf_aaa_old(
        **{"dir": "wf-aaa-one", "ledger": f"{ROOT}/.dispatch/wf-aaa-one", **overrides}
    )


def wf_bbb_two(**overrides):
    return no_status(
        **{"dir": "wf-bbb-two", "ledger": f"{ROOT}/.dispatch/wf-bbb-two", **overrides}
    )


def test_duplicates_for_files_a_no_status_directory_under_a_hyphenated_status_epic():
    assert ds.duplicates_for([wf_aaa_one(), wf_aaa_old()]) == [
        (
            "epic wf-aaa has two ledgers: "
            "/repo/.dispatch/wf-aaa-old and /repo/.dispatch/wf-aaa-one"
        )
    ]


def test_duplicates_for_keeps_unrelated_no_status_directories_as_their_own_epics():
    assert ds.duplicates_for([wf_aaa_no_status(), wf_bbb_two()]) == []


# ambiguity_message


def test_ambiguity_message_names_both_ledgers_when_an_epic_has_two_dispatches():
    assert ds.ambiguity_message("wf-aaa", [wf_aaa_one(), wf_aaa_old()]) == (
        "epic wf-aaa has two ledgers: "
        "/repo/.dispatch/wf-aaa-old and /repo/.dispatch/wf-aaa-one"
    )


@pytest.mark.parametrize(
    "found",
    [
        pytest.param([], id="no dispatch found"),
        pytest.param([wf_aaa_one()], id="one dispatch found"),
    ],
)
def test_ambiguity_message_is_none_when_at_most_one_dispatch_is_found(found):
    assert ds.ambiguity_message("wf-aaa", found) is None


def test_find_dispatches_gives_both_a_status_epic_and_its_no_status_directory():
    entries = [wf_aaa_one(), wf_aaa_old(), wf_bbb_two()]

    assert ds.find_dispatches("wf-aaa", entries) == [wf_aaa_one(), wf_aaa_old()]


# parse_worktrees


def test_parse_worktrees_maps_each_path_to_its_branch_without_the_refs_prefix():
    porcelain = (
        "worktree /repo\nHEAD 1111111\nbranch refs/heads/main\n\n"
        "worktree /repo/.claude/worktrees/B-beta\nHEAD 2222222\n"
        "branch refs/heads/worktree-B-beta\n\n"
    )

    assert ds.parse_worktrees(porcelain) == {
        "/repo": "main",
        "/repo/.claude/worktrees/B-beta": "worktree-B-beta",
    }


# show_lines, show_text


def test_show_lines_of_an_epic_in_a_worktree():
    branches = {f"{ROOT}/.claude/worktrees/B-beta": "worktree-B-beta"}

    assert ds.show_lines(dispatch_b(), branches, ACTIVITY) == [
        "state: waiting on the human",
        "session: bbbb0002",
        "mode: none",
        ACTIVITY,
        "branch: worktree-B-beta",
        "worktree: /repo/.claude/worktrees/B-beta",
        "ledger: /repo/.claude/worktrees/B-beta/.dispatch/B-beta/ledger.md",
    ]


def test_show_lines_of_a_ledger_at_the_project_root_say_unknown():
    assert ds.show_lines(dispatch(), {}, ACTIVITY) == [
        "state: running",
        "session: aaaa0001",
        "mode: none",
        ACTIVITY,
        "branch: unknown",
        "worktree: unknown",
        "ledger: /repo/.dispatch/A-alpha/ledger.md",
    ]


def test_show_lines_of_a_status_with_no_session_say_none():
    entry = dispatch(status={k: v for k, v in status().items() if k != "session"})

    assert ds.show_lines(entry, {}, ACTIVITY)[1] == "session: none"


def test_show_lines_puts_the_activity_line_right_after_the_mode_line():
    assert ds.show_lines(dispatch(), {}, "activity: unknown")[2:4] == [
        "mode: none",
        "activity: unknown",
    ]


def test_show_lines_of_a_dispatch_with_no_status_say_no_status():
    assert ds.show_lines(no_status(), {}, ACTIVITY)[0] == "state: no-status"


def test_show_text_puts_the_questions_verbatim_after_the_lines():
    branches = {f"{ROOT}/.claude/worktrees/B-beta": "worktree-B-beta"}

    assert ds.show_text(dispatch_b(), branches, ACTIVITY) == (
        "state: waiting on the human\n"
        "session: bbbb0002\n"
        "mode: none\n"
        f"{ACTIVITY}\n"
        "branch: worktree-B-beta\n"
        "worktree: /repo/.claude/worktrees/B-beta\n"
        "ledger: /repo/.claude/worktrees/B-beta/.dispatch/B-beta/ledger.md\n"
        "## B.1: Which date format?\nISO or local?\n"
    )


def test_show_text_without_a_questions_file_ends_after_the_lines():
    assert ds.show_text(dispatch(), {}, ACTIVITY) == (
        "state: running\n"
        "session: aaaa0001\n"
        "mode: none\n"
        f"{ACTIVITY}\n"
        "branch: unknown\n"
        "worktree: unknown\n"
        "ledger: /repo/.dispatch/A-alpha/ledger.md\n"
    )


# questions_text


def test_questions_text_lists_each_epics_entries_under_its_heading():
    a = dispatch(questions=A_ENTRY)

    assert ds.questions_text([a, dispatch_b()]) == (
        "# A\n"
        "## A.2: Keep the old flag?\nIt is used by two callers.\n"
        "\n"
        "# B\n"
        "## B.1: Which date format?\nISO or local?"
    )


def test_questions_text_puts_a_blank_line_between_entries_of_one_epic():
    a = dispatch(questions="## A.1: First?\nbody one\n\n## A.2: Second?\nbody two\n")

    assert ds.questions_text([a]) == (
        "# A\n## A.1: First?\nbody one\n\n## A.2: Second?\nbody two"
    )


def test_questions_text_prints_nothing_for_an_epic_with_no_questions_file():
    assert ds.questions_text([dispatch(questions=None), dispatch_b()]) == (
        "# B\n## B.1: Which date format?\nISO or local?"
    )


def test_questions_text_prints_nothing_for_an_epic_with_no_entries():
    assert ds.questions_text([dispatch(questions="# Questions\n")]) == ""


A_LEDGER = f"{ROOT}/.dispatch/A-alpha"
FULL_ID = "74cf4c52-8492-44d0-9c80-ff9de4ed69c5"


def no_session(**overrides):
    return dispatch(
        status={k: v for k, v in status().items() if k != "session"}, **overrides
    )


def test_unsafe_ids_finds_nothing_in_the_default_dispatches():
    assert ds.unsafe_ids([dispatch(), dispatch_b()]) == []


@pytest.mark.parametrize(
    "entry, want",
    [
        pytest.param(
            dispatch(status=status(session="74cf4c52")),
            [],
            id="an 8-hex short session id is safe",
        ),
        pytest.param(
            dispatch(status=status(session=FULL_ID)),
            [],
            id="a full lowercase uuid session id is safe",
        ),
        pytest.param(no_session(), [], id="a status with no session line is safe"),
        pytest.param(
            dispatch(status=status(session="x; touch /tmp/p")),
            [f"{A_LEDGER}: unsafe session 'x; touch /tmp/p'"],
            id="a session with shell text is refused",
        ),
        pytest.param(
            dispatch(status=status(session="S1")),
            [f"{A_LEDGER}: unsafe session 'S1'"],
            id="a session that is not hex is refused",
        ),
        pytest.param(
            dispatch(status=status(session="AAAA0001")),
            [f"{A_LEDGER}: unsafe session 'AAAA0001'"],
            id="an uppercase short session id is refused",
        ),
        pytest.param(
            dispatch(status=status(session="aaaa000")),
            [f"{A_LEDGER}: unsafe session 'aaaa000'"],
            id="a seven-hex session id is refused",
        ),
        pytest.param(
            dispatch(status=status(session="aaaa00011")),
            [f"{A_LEDGER}: unsafe session 'aaaa00011'"],
            id="a nine-hex session id is refused",
        ),
        pytest.param(
            dispatch(status=status(session=FULL_ID.upper())),
            [f"{A_LEDGER}: unsafe session '{FULL_ID.upper()}'"],
            id="an uppercase full session id is refused",
        ),
        pytest.param(
            dispatch(status=status(session=FULL_ID + "; id")),
            [f"{A_LEDGER}: unsafe session '{FULL_ID}; id'"],
            id="a full session id followed by shell text is refused",
        ),
    ],
)
def test_unsafe_ids_decides_by_the_shape_of_the_session(entry, want):
    assert ds.unsafe_ids([entry]) == want


@pytest.mark.parametrize(
    "entry, want",
    [
        pytest.param(
            dispatch(status=status(epic="wf-r03q.1_x")),
            [],
            id="letters digits dot dash and underscore are safe",
        ),
        pytest.param(
            dispatch(status=status(epic="A$(id)")),
            [f"{A_LEDGER}: unsafe epic 'A$(id)'"],
            id="an epic with command substitution is refused",
        ),
        pytest.param(
            dispatch(status=status(epic="A B")),
            [f"{A_LEDGER}: unsafe epic 'A B'"],
            id="an epic with a space is refused",
        ),
        pytest.param(
            dispatch(status=status(epic="A;ls")),
            [f"{A_LEDGER}: unsafe epic 'A;ls'"],
            id="an epic with a semicolon is refused",
        ),
        pytest.param(
            dispatch(status=status(epic="--help")),
            [f"{A_LEDGER}: unsafe epic '--help'"],
            id="an epic that looks like a long option is refused",
        ),
        pytest.param(
            dispatch(status=status(epic="-x")),
            [f"{A_LEDGER}: unsafe epic '-x'"],
            id="an epic that starts with a dash is refused",
        ),
        pytest.param(
            dispatch(status=status(epic=".hidden")),
            [f"{A_LEDGER}: unsafe epic '.hidden'"],
            id="an epic that starts with a dot is refused",
        ),
    ],
)
def test_unsafe_ids_decides_by_the_characters_of_the_epic(entry, want):
    assert ds.unsafe_ids([entry]) == want


@pytest.mark.parametrize(
    "entry, want",
    [
        pytest.param(
            dispatch(dir="wf-r03q.1_x"),
            [],
            id="letters digits dot dash and underscore are safe",
        ),
        pytest.param(
            dispatch(
                dir="wf-x$(id)-y", status=None, ledger=f"{ROOT}/.dispatch/wf-x$(id)-y"
            ),
            [f"{ROOT}/.dispatch/wf-x$(id)-y: unsafe directory name 'wf-x$(id)-y'"],
            id="a no-status directory with command substitution is refused",
        ),
        pytest.param(
            dispatch(dir="A alpha", ledger=f"{ROOT}/.dispatch/A alpha"),
            [f"{ROOT}/.dispatch/A alpha: unsafe directory name 'A alpha'"],
            id="a directory name with a space is refused even when the status is fine",
        ),
        pytest.param(
            dispatch(dir="--help", ledger=f"{ROOT}/.dispatch/--help"),
            [f"{ROOT}/.dispatch/--help: unsafe directory name '--help'"],
            id="a directory name that looks like a long option is refused",
        ),
        pytest.param(
            dispatch(dir="-x", ledger=f"{ROOT}/.dispatch/-x"),
            [f"{ROOT}/.dispatch/-x: unsafe directory name '-x'"],
            id="a directory name that starts with a dash is refused",
        ),
    ],
)
def test_unsafe_ids_decides_by_the_characters_of_the_directory_name(entry, want):
    assert ds.unsafe_ids([entry]) == want


def test_unsafe_ids_names_every_offending_field_of_one_dispatch_in_order():
    entry = dispatch(
        dir="A$(id)",
        status=status(epic="A$(id)", session="x"),
        ledger=f"{ROOT}/.dispatch/A$(id)",
    )

    assert ds.unsafe_ids([entry]) == [
        f"{ROOT}/.dispatch/A$(id): unsafe directory name 'A$(id)'",
        f"{ROOT}/.dispatch/A$(id): unsafe epic 'A$(id)'",
        f"{ROOT}/.dispatch/A$(id): unsafe session 'x'",
    ]


def test_unsafe_ids_reports_the_unsafe_dispatch_among_safe_ones():
    assert ds.unsafe_ids(
        [dispatch(), dispatch_b(status=status(epic="B", session="x"))]
    ) == [f"{ROOT}/.claude/worktrees/B-beta/.dispatch/B-beta: unsafe session 'x'"]


B_WORKTREE = f"{ROOT}/.claude/worktrees/B-beta"


@pytest.mark.parametrize(
    "branch",
    [
        pytest.param("worktree-B-beta", id="a worktree branch name is safe"),
        pytest.param(
            "feature/a.b_c", id="a branch with a slash dot and underscore is safe"
        ),
    ],
)
def test_unsafe_ids_finds_nothing_in_a_safe_branch(branch):
    assert ds.unsafe_ids([dispatch_b()], {B_WORKTREE: branch}) == []


@pytest.mark.parametrize(
    "branch",
    [
        pytest.param("x$(id)", id="a branch with command substitution is refused"),
        pytest.param("a b", id="a branch with a space is refused"),
        pytest.param("-x", id="a branch that starts with a dash is refused"),
        pytest.param("x;id", id="a branch with a semicolon is refused"),
        pytest.param("x`id`", id="a branch with a backtick is refused"),
        pytest.param("a|b", id="a branch with a pipe is refused"),
        pytest.param("a&b", id="a branch with an ampersand is refused"),
    ],
)
def test_unsafe_ids_refuses_an_unsafe_branch_of_the_dispatch_worktree(branch):
    assert ds.unsafe_ids([dispatch_b()], {B_WORKTREE: branch}) == [
        f"{B_WORKTREE}/.dispatch/B-beta: unsafe branch {branch!r}"
    ]


def test_unsafe_ids_skips_an_entry_with_no_worktree_even_when_a_branch_is_unsafe():
    assert ds.unsafe_ids([dispatch()], {B_WORKTREE: "x$(id)"}) == []


def test_unsafe_ids_skips_an_entry_whose_worktree_has_no_branch_entry():
    assert ds.unsafe_ids([dispatch_b()], {f"{ROOT}/other": "x$(id)"}) == []


def test_unsafe_ids_only_checks_the_branch_of_the_entrys_own_worktree():
    assert ds.unsafe_ids([dispatch(), dispatch_b()], {B_WORKTREE: "x;id"}) == [
        f"{B_WORKTREE}/.dispatch/B-beta: unsafe branch 'x;id'"
    ]


# session_pid


@pytest.mark.parametrize(
    "session, entries, want",
    [
        pytest.param(
            "9f3c6478",
            [agent_entry(id="9f3c6478", sessionId="9f3c6478", pid=83892)],
            83892,
            id="the entry whose id is the session gives its pid",
        ),
        pytest.param(
            "9f3c6478-8492-44d0-9c80-ff9de4ed69c5",
            [
                agent_entry(
                    id="9f3c6478",
                    sessionId="9f3c6478-8492-44d0-9c80-ff9de4ed69c5",
                    pid=83892,
                )
            ],
            83892,
            id="the entry whose sessionId is the session gives its pid",
        ),
        pytest.param(
            "9f3c6478",
            [agent_entry(id="9f3c6478", sessionId="9f3c6478", pid=None)],
            None,
            id="a stopped entry has no pid",
        ),
        pytest.param("9f3c6478", [], None, id="no entry for the session has no pid"),
        pytest.param(
            "9f3c6478",
            [
                agent_entry(id="aaaa0001", sessionId="aaaa0001", pid=4242),
                agent_entry(id="9f3c6478", sessionId="9f3c6478", pid=83892),
            ],
            83892,
            id="another session's pid is never taken",
        ),
    ],
)
def test_session_pid_is_the_pid_of_the_entry_matching_the_session(
    session, entries, want
):
    assert ds.session_pid(session, entries) == want


# socket_path, socket_dir, address_text


def test_socket_path_is_the_pid_under_the_socket_directory():
    assert ds.socket_path(83892, "/tmp/cc-socks") == "/tmp/cc-socks/83892.sock"


@pytest.mark.parametrize(
    "environ, want",
    [
        pytest.param(
            {
                "DISPATCH_STATUS_SOCKET_DIR": "/own/socks",
                "XDG_RUNTIME_DIR": "/run/user/1000",
            },
            "/own/socks",
            id="the override wins over the runtime dir",
        ),
        pytest.param(
            {"XDG_RUNTIME_DIR": "/run/user/1000"},
            "/run/user/1000/cc-socks",
            id="cc-socks under the runtime dir",
        ),
        pytest.param({}, "/tmp/cc-socks", id="tmp when neither is set"),
        pytest.param(
            {"DISPATCH_STATUS_SOCKET_DIR": "", "XDG_RUNTIME_DIR": ""},
            "/tmp/cc-socks",
            id="empty values count as unset",
        ),
    ],
)
def test_socket_dir_is_where_claude_code_puts_session_sockets(environ, want):
    assert ds.socket_dir(environ) == want


def test_address_text_prefixes_the_path_with_the_uds_scheme():
    assert ds.address_text("/tmp/cc-socks/83892.sock") == "uds:/tmp/cc-socks/83892.sock"


# address_error

SOCKET = "/tmp/cc-socks/83892.sock"


@pytest.mark.parametrize(
    "pid, path, exists, want",
    [
        pytest.param(83892, SOCKET, True, None, id="a pid and its socket is no error"),
        pytest.param(
            None,
            None,
            False,
            "9f3c6478 is not running",
            id="no pid says the session is not running",
        ),
        pytest.param(
            83892,
            SOCKET,
            False,
            f"9f3c6478 has no socket {SOCKET}",
            id="a pid with no socket file names the path",
        ),
    ],
)
def test_address_error(pid, path, exists, want):
    assert ds.address_error("9f3c6478", pid, path, exists) == want


# parse_address_args: argv is what follows the word `address`.


@pytest.mark.parametrize(
    "argv, want",
    [
        pytest.param(
            ["9f3c6478"], ("9f3c6478", 0), id="session alone waits for nothing"
        ),
        pytest.param(
            ["9f3c6478", "--wait", "5"], ("9f3c6478", 5), id="wait gives its seconds"
        ),
        pytest.param(
            ["9f3c6478", "--wait", "0"], ("9f3c6478", 0), id="wait of zero is no wait"
        ),
        pytest.param([], None, id="no session is invalid"),
        pytest.param(["--wait", "5"], None, id="wait without a session is invalid"),
        pytest.param(
            ["9f3c6478", "--wait"], None, id="wait without a number is invalid"
        ),
        pytest.param(
            ["9f3c6478", "--wait", "soon"], None, id="wait with a word is invalid"
        ),
        pytest.param(["9f3c6478", "--wait", "-3"], None, id="negative wait is invalid"),
        pytest.param(
            ["9f3c6478", "--wait", "1.5"], None, id="fractional wait is invalid"
        ),
        pytest.param(
            ["9f3c6478", "--wait", "5", "extra"],
            None,
            id="extra argument after wait is invalid",
        ),
        pytest.param(
            ["9f3c6478", "extra"], None, id="extra argument without wait is invalid"
        ),
    ],
)
def test_parse_address_args(argv, want):
    assert ds.parse_address_args(argv) == want


@pytest.mark.parametrize("wait, want", [(0, 1), (1, 2), (2, 3), (10, 11)])
def test_attempts_is_one_try_plus_one_per_second_waited(wait, want):
    assert ds.attempts(wait) == want


# session_transcripts

UUID = "aaaa0001-1111-2222-3333-444444444444"
OTHER = "bbbb0002-1111-2222-3333-444444444444"


@pytest.mark.parametrize(
    "paths, session, want",
    [
        pytest.param([], "aaaa0001", [], id="no paths give none"),
        pytest.param(
            [f"-slug/{UUID}.jsonl"],
            "aaaa0001",
            [f"-slug/{UUID}.jsonl"],
            id="the session's own transcript by its short id",
        ),
        pytest.param(
            [f"-slug/{UUID}.jsonl"],
            UUID,
            [f"-slug/{UUID}.jsonl"],
            id="the session's own transcript by its full uuid",
        ),
        pytest.param(
            [f"-slug/{UUID}/subagents/agent-1.jsonl"],
            "aaaa0001",
            [f"-slug/{UUID}/subagents/agent-1.jsonl"],
            id="a subagent transcript under the session directory",
        ),
        pytest.param(
            [f"-slug/{OTHER}.jsonl", f"-slug/{OTHER}/subagents/agent-1.jsonl"],
            "aaaa0001",
            [],
            id="another session's transcripts are not ours",
        ),
        pytest.param(
            [
                f"-slug/{UUID}/subagents/agent-2.jsonl",
                f"-slug/{OTHER}.jsonl",
                f"-slug/{UUID}.jsonl",
                f"-other-slug/{UUID}.jsonl",
            ],
            "aaaa0001",
            [
                f"-slug/{UUID}/subagents/agent-2.jsonl",
                f"-slug/{UUID}.jsonl",
                f"-other-slug/{UUID}.jsonl",
            ],
            id="matches keep their input order across project slugs",
        ),
        pytest.param(
            [f"-slug/{UUID}.orphaned-1700000000.jsonl"],
            "aaaa0001",
            [],
            id="an orphaned transcript is skipped",
        ),
        pytest.param(
            [f"-slug/{UUID}/subagents/agent-1.orphaned-2.jsonl"],
            "aaaa0001",
            [],
            id="an orphaned subagent transcript is skipped",
        ),
        pytest.param(
            [f"-slug/{UUID}/notes.txt", f"-slug/{UUID}.json", f"{UUID}.jsonl"],
            "aaaa0001",
            [],
            id="paths of other shapes are skipped",
        ),
    ],
)
def test_session_transcripts_keeps_the_paths_that_belong_to_the_session(
    paths, session, want
):
    assert ds.session_transcripts(paths, session) == want


# minute_of


def test_minute_of_drops_the_seconds_and_microseconds():
    assert ds.minute_of(datetime(2026, 12, 1, 16, 40, 59, 999)) == at("16:40")


# parse_clock


@pytest.mark.parametrize(
    "text, want",
    [
        pytest.param("16:40", at("16:40"), id="a clock time is on today's date"),
        pytest.param("00:00", at("00:00"), id="midnight"),
        pytest.param("23:59", at("23:59"), id="the last minute of the day"),
        pytest.param("24:00", None, id="hour 24 is not a time"),
        pytest.param("16:60", None, id="minute 60 is not a time"),
        pytest.param("16", None, id="an hour alone is not a time"),
        pytest.param("noon", None, id="a word is not a time"),
        pytest.param("", None, id="an empty text is not a time"),
    ],
)
def test_parse_clock_reads_hh_mm_on_the_given_day(text, want):
    assert ds.parse_clock(text, at("09:00")) == want


# activity_line


@pytest.mark.parametrize(
    "overrides, want",
    [
        pytest.param({}, "activity: 16:41 moving", id="a recent write is moving"),
        pytest.param(
            {"newest": at("16:31")},
            "activity: 16:31 moving",
            id="19 minutes old is still moving",
        ),
        pytest.param(
            {"newest": at("16:30")},
            "activity: 16:30 quiet",
            id="20 minutes old is quiet",
        ),
        pytest.param(
            {"newest": at("16:40", 59), "now": at("17:00")},
            "activity: 16:40 quiet",
            id="a write at 16:40:59 reads 16:40 and is quiet at 17:00",
        ),
        pytest.param(
            {"newest": at("16:41", 59), "now": at("17:00", 0)},
            "activity: 16:41 moving",
            id="a write at 16:41:59 is 19 minutes old at 17:00",
        ),
        pytest.param(
            {"status": status(state="paused until 18:00"), "newest": at("14:00")},
            "activity: 14:00 moving",
            id="a paused dispatcher is never quiet",
        ),
        pytest.param(
            {"status": status(state="waiting on the human"), "newest": at("14:00")},
            "activity: 14:00 moving",
            id="a dispatcher waiting on the human is never quiet",
        ),
        pytest.param(
            {"status": None},
            "activity: unknown",
            id="no status is unknown",
        ),
        pytest.param(
            {"status": {k: v for k, v in status().items() if k != "session"}},
            "activity: unknown",
            id="a status with no session is unknown",
        ),
        pytest.param(
            {"newest": None},
            "activity: unknown",
            id="no transcript is unknown",
        ),
    ],
)
def test_activity_line_reports_the_newest_write_as_moving_or_quiet(overrides, want):
    assert ds.activity_line(**activity(**overrides)) == want


# activity_line with a long command mark

LONG_RUN = "34 script/test --full\n"
FULL_MARK = "long command until: 17:30 script/test --full"
UNPROVEN = "activity: 16:00 quiet, unproven long command mark"
PROVEN = "activity: 16:00 long command until 17:30"


def marked(mark=FULL_MARK, **overrides):
    """A dispatcher quiet since 16:00 at 17:00 with a long command mark."""
    return activity(
        **{
            "status": {**status(), **ds.parse_status(mark + "\n")},
            "newest": at("16:00"),
            "now": at("17:00"),
            **overrides,
        }
    )


@pytest.mark.parametrize(
    "overrides, want",
    [
        pytest.param(
            {"long_commands": LONG_RUN},
            PROVEN,
            id="a recorded run of 34 minutes proves the mark",
        ),
        pytest.param(
            {"long_commands": "20 script/test --full\n"},
            PROVEN,
            id="a recorded run of exactly 20 minutes proves it",
        ),
        pytest.param(
            {"long_commands": "19 script/test --full\n"},
            UNPROVEN,
            id="a recorded run of 19 minutes does not",
        ),
        pytest.param(
            {"long_commands": None}, UNPROVEN, id="no long-commands file does not"
        ),
        pytest.param(
            {"long_commands": "about 34 script/test --full\n"},
            UNPROVEN,
            id="an unreadable line does not",
        ),
        pytest.param(
            {"long_commands": "34 script/other\n"},
            UNPROVEN,
            id="a run of another command does not",
        ),
        pytest.param(
            {"long_commands": "10 script/test --full\n" + LONG_RUN},
            PROVEN,
            id="any matching line of 20 or more proves it",
        ),
        pytest.param(
            {
                "mark": "long command until: 16:59 script/test --full",
                "long_commands": LONG_RUN,
            },
            "activity: 16:00 quiet",
            id="a mark that has passed is quiet",
        ),
        pytest.param(
            {
                "mark": "long command until: 17:00 script/test --full",
                "long_commands": LONG_RUN,
            },
            "activity: 16:00 quiet",
            id="a mark ends at its own minute",
        ),
        pytest.param(
            {
                "mark": "long command until: soon script/test --full",
                "long_commands": LONG_RUN,
            },
            UNPROVEN,
            id="a mark with a bad time is unproven",
        ),
        pytest.param(
            {"newest": at("16:55"), "long_commands": None},
            "activity: 16:55 moving",
            id="a mark on a moving dispatcher changes nothing",
        ),
        pytest.param(
            {"newest": None, "long_commands": LONG_RUN},
            "activity: unknown",
            id="an unknown activity stays unknown",
        ),
    ],
)
def test_activity_line_judges_a_long_command_mark_against_the_recorded_runs(
    overrides, want
):
    assert ds.activity_line(**marked(**overrides)) == want


@pytest.mark.parametrize(
    "long_commands, command, want",
    [
        pytest.param(LONG_RUN, "script/test --full", True, id="34 minutes"),
        pytest.param(
            "20 script/test --full\n",
            "script/test --full",
            True,
            id="exactly 20 minutes",
        ),
        pytest.param(
            "19 script/test --full\n", "script/test --full", False, id="19 minutes"
        ),
        pytest.param(
            "about 34 script/test --full\n",
            "script/test --full",
            False,
            id="an unreadable line",
        ),
        pytest.param(None, "script/test --full", False, id="no file"),
        pytest.param(
            "34 script/other\n", "script/test --full", False, id="another command"
        ),
        pytest.param(
            "34 script/test --full now\n",
            "script/test --full",
            False,
            id="a longer command is another command",
        ),
        pytest.param(
            "10 script/test --full\n34 script/test --full\n",
            "script/test --full",
            True,
            id="two lines, one long enough",
        ),
        pytest.param(
            "34 script/test --full\n10 script/test --full\n",
            "script/test --full",
            True,
            id="a later short line does not undo it",
        ),
        pytest.param(
            "10 script/test --full\n12 script/test --full\n",
            "script/test --full",
            False,
            id="two lines, neither long enough",
        ),
    ],
)
def test_run_proven_needs_a_readable_line_of_20_minutes_for_the_same_command(
    long_commands, command, want
):
    assert ds.run_proven(long_commands, command) == want


# start_mode: the flags are a job record's respawnFlags list.


@pytest.mark.parametrize(
    "flags, want",
    [
        (
            ["--permission-mode", "bypassPermissions", "-n", "dispatcher-wf-d5c"],
            "bypassPermissions",
        ),
        (
            ["-n", "dispatcher-wf-d5c", "--permission-mode", "acceptEdits"],
            "acceptEdits",
        ),
        (["--permission-mode=plan", "-n", "dispatcher-wf-d5c"], "plan"),
        (["-n", "dispatcher-wf-d5c"], "none"),
        ([], "none"),
        (None, "none"),
        (["-n", "x", "--permission-mode"], "none"),
    ],
    ids=[
        "value after the flag",
        "flag after other flags",
        "equals form",
        "flag absent",
        "empty flags",
        "no flags recorded",
        "flag with no value",
    ],
)
def test_start_mode(flags, want):
    assert ds.start_mode(flags) == want, "expected the --permission-mode value or none"


# feature record

WFX_LEDGER = f"{ROOT}/.claude/worktrees/wf-x-feed/.dispatch/wf-x-feed"
RECORD_TEXT = (
    "version: 1\nunit: wf-x\ntitle: Feature wf-x\nmode: dispatcher\n"
    "project: /project\nsession: 3f2a9c1e\nsession pid: 4242\n"
    "standing: working\nstate: running\nasked: 2026-12-19T10:00\nstep: wf-x.2\n"
)


def record(**overrides):
    return {
        "version": "1",
        "unit": "wf-x",
        "title": "Feature wf-x",
        "mode": "dispatcher",
        "project": "/project",
        "session": "3f2a9c1e",
        "session pid": "4242",
        "standing": "working",
        "state": "running",
        "asked": "2026-12-19T10:00",
        "step": "wf-x.2",
        **overrides,
    }


def blocked_record():
    return {key: value for key, value in record().items() if key != "step"} | {
        "standing": "blocked",
        "state": "waiting on the human",
        "waiting on": "human",
        "why": "1 questions",
        "answer in": "77aa88bb",
    }


def wf_x(**overrides):
    return dispatch(
        **{
            "dir": "wf-x-feed",
            "record": record(),
            "status": {
                "epic": "wf-x",
                "state": "running",
                "session": "3f2a9c1e",
                "story": "wf-x.2",
            },
            "ledger": WFX_LEDGER,
            "worktree": f"{ROOT}/.claude/worktrees/wf-x-feed",
            **overrides,
        }
    )


def test_the_default_feature_record_is_listed_as_the_running_alive_wf_x():
    assert (
        ds.list_line(wf_x(), listing(agent_entry(sessionId="3f2a9c1e")), SOCKETS)
        == "wf-x running wf-x.2 questions:0 dispatcher:alive"
    )


# record_fields


def test_record_fields_reads_every_line_of_a_version_1_record():
    assert ds.record_fields(RECORD_TEXT) == record()


def test_record_fields_keeps_a_value_that_holds_a_colon():
    text = RECORD_TEXT + "why: waits until 14:30\n"

    assert ds.record_fields(text)["why"] == "waits until 14:30"


def test_record_fields_reads_each_leftover_line_as_an_ordered_list():
    text = (
        RECORD_TEXT
        + "leftover: worktree-wf-x-feed on main\n"
        + "leftover: worktree-wf-x.3-retry not on main\n"
    )

    assert ds.record_fields(text)["leftover"] == [
        "worktree-wf-x-feed on main",
        "worktree-wf-x.3-retry not on main",
    ]


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("epic: wf-x\nstate: running\n", id="a status file"),
        pytest.param("version: 2\nunit: wf-x\n", id="another version"),
        pytest.param("unit: wf-x\nversion: 1\n", id="version not on the first line"),
        pytest.param("", id="an empty file"),
    ],
)
def test_record_fields_of_a_text_that_does_not_open_with_version_1_is_none(text):
    assert ds.record_fields(text) is None


# feature_record_name


@pytest.mark.parametrize(
    "dir_name, names, want",
    [
        pytest.param(
            "wf-x-feed", ["wf-x"], "wf-x", id="the unit the dir is named after"
        ),
        pytest.param(
            "wf-x-feed", ["wf-x.2"], None, id="a story's record is not a prefix"
        ),
        pytest.param(
            "wf-x-feed", ["wf-x.2", "wf-x"], "wf-x", id="the feature among stories"
        ),
        pytest.param("wf-x-feed", ["wf-xy"], None, id="a longer id is no prefix"),
        pytest.param("wf-x-feed", [], None, id="no records"),
        pytest.param("wf-x-feed", ["wf", "wf-x"], "wf-x", id="the longest prefix wins"),
        pytest.param("wf-x", ["wf-x"], None, id="the dir name alone has no dash after"),
    ],
)
def test_feature_record_name_picks_the_unit_the_dir_name_starts_with(
    dir_name, names, want
):
    assert ds.feature_record_name(dir_name, names) == want


# effective_status


def test_effective_status_without_a_record_is_the_status_unchanged():
    assert ds.effective_status(None, status()) == status()


def test_effective_status_without_either_is_none():
    assert ds.effective_status(None, None) is None


def test_effective_status_of_a_working_record_takes_unit_state_session_and_step():
    assert ds.effective_status(record(), status(epic="other", state="paused")) == {
        "epic": "wf-x",
        "state": "running",
        "session": "3f2a9c1e",
        "story": "wf-x.2",
    }


def test_effective_status_hyphenates_a_step_that_is_no_story():
    got = ds.effective_status(record(step="feature review round 2"), None)

    assert got["story"] == "feature-review-round-2"


def test_a_step_that_is_no_story_is_hyphenated_in_the_list_line():
    effective = ds.effective_status(record(step="feature review round 2"), None)

    assert (
        ds.list_line(
            wf_x(status=effective), listing(agent_entry(sessionId="3f2a9c1e")), SOCKETS
        )
        == "wf-x running feature-review-round-2 questions:0 dispatcher:alive"
    )


def test_effective_status_of_a_blocked_record_has_no_story():
    assert ds.effective_status(blocked_record(), status()) == {
        "epic": "wf-x",
        "state": "waiting on the human",
        "session": "3f2a9c1e",
    }


def test_effective_status_of_a_working_record_without_a_step_has_no_story():
    without_step = {k: v for k, v in record().items() if k != "step"}

    assert "story" not in ds.effective_status(without_step, None)


def test_effective_status_keeps_the_long_command_mark_of_the_status():
    mark = "17:30 make slow"

    assert ds.effective_status(record(), status(**{"long command until": mark})) == {
        "epic": "wf-x",
        "state": "running",
        "session": "3f2a9c1e",
        "story": "wf-x.2",
        "long command until": mark,
    }


def test_the_record_wins_over_a_paused_status_in_the_list_line():
    effective = ds.effective_status(
        record(), status(epic="wf-x", state="paused until 14:45")
    )

    assert (
        ds.list_line(
            wf_x(status=effective), listing(agent_entry(sessionId="3f2a9c1e")), SOCKETS
        )
        == "wf-x running wf-x.2 questions:0 dispatcher:alive"
    )


def test_a_blocked_record_lists_waiting_with_its_questions_and_no_step():
    effective = ds.effective_status(blocked_record(), None)

    assert (
        ds.list_line(
            wf_x(record=blocked_record(), status=effective, questions=B_ENTRY),
            listing(agent_entry(sessionId="3f2a9c1e")),
            SOCKETS,
        )
        == "wf-x waiting-on-the-human questions:1 dispatcher:alive"
    )


def record_held_for_work():
    return blocked_record() | {
        "state": "waiting on other work",
        "waiting on": "work",
        "work": "bs-y.2",
        "work project": "/work/q",
        "why": "the new log format reaches main first",
    }


def test_a_record_held_for_other_work_lists_that_state():
    held = record_held_for_work()

    assert (
        ds.list_line(
            wf_x(record=held, status=ds.effective_status(held, None)),
            listing(agent_entry(sessionId="3f2a9c1e")),
            SOCKETS,
        )
        == "wf-x waiting-on-other-work questions:0 dispatcher:alive"
    )


WFX_SHOW_TAIL = [
    "session: 3f2a9c1e",
    "mode: dispatcher",
    ACTIVITY,
    "branch: unknown",
    f"worktree: {ROOT}/.claude/worktrees/wf-x-feed",
    f"ledger: {WFX_LEDGER}/ledger.md",
]


@pytest.mark.parametrize(
    "held, want",
    [
        pytest.param(
            record_held_for_work(),
            [
                "state: waiting on other work",
                "waiting on: bs-y.2 in /work/q: the new log format reaches main first",
                *WFX_SHOW_TAIL,
            ],
            id="a record waiting on work says what for right after the state",
        ),
        pytest.param(
            blocked_record()
            | {
                "state": "waiting on the human",
                "waiting on": "human",
                "why": "1 questions",
                "answer in": "77aa88bb",
            },
            ["state: waiting on the human", *WFX_SHOW_TAIL],
            id="a record waiting on the human says no such thing",
        ),
        pytest.param(
            blocked_record()
            | {
                "state": "paused until 14:45",
                "waiting on": "2026-12-18T14:45:00+01:00",
                "why": "usage window",
            },
            ["state: paused until 14:45", *WFX_SHOW_TAIL],
            id="a record waiting on a time says no such thing",
        ),
    ],
)
def test_show_lines_say_waiting_on_only_for_a_record_waiting_on_work(held, want):
    entry = wf_x(record=held, status=ds.effective_status(held, None))

    assert ds.show_lines(entry, {}, ACTIVITY) == want


def test_show_lines_of_a_dispatch_with_a_record_and_no_status_take_state_and_session():
    lines = ds.show_lines(wf_x(), {}, ACTIVITY)

    assert lines[:4] == [
        "state: running",
        "session: 3f2a9c1e",
        "mode: dispatcher",
        ACTIVITY,
    ]


def test_activity_of_a_dispatch_with_a_record_and_no_status_is_moving_not_unknown():
    effective = ds.effective_status(record(), None)

    assert (
        ds.activity_line(effective, at("16:41"), at("16:50"))
        == "activity: 16:41 moving"
    )


def test_activity_of_a_record_reads_the_long_command_mark_from_the_status():
    effective = ds.effective_status(
        record(), status(**{"long command until": "17:30 make slow"})
    )

    assert (
        ds.activity_line(effective, at("16:00"), at("17:00"), "25 make slow")
        == "activity: 16:00 long command until 17:30"
    )


# unsafe_ids of a record


def test_unsafe_ids_finds_nothing_in_a_safe_feature_record():
    assert ds.unsafe_ids([wf_x()]) == []


@pytest.mark.parametrize(
    "entry, want",
    [
        pytest.param(
            wf_x(record=record(unit="wf x; id")),
            [f"{WFX_LEDGER}: unsafe unit 'wf x; id'"],
            id="a unit with shell text",
        ),
        pytest.param(
            wf_x(record=record(session="S1")),
            [f"{WFX_LEDGER}: unsafe session 'S1'"],
            id="a session that is not hex",
        ),
        pytest.param(
            wf_x(record=record(unit="-x", session="S1")),
            [f"{WFX_LEDGER}: unsafe unit '-x'", f"{WFX_LEDGER}: unsafe session 'S1'"],
            id="both, unit first",
        ),
    ],
)
def test_unsafe_ids_refuses_an_unsafe_unit_or_session_of_a_record(entry, want):
    assert ds.unsafe_ids([entry]) == want


def test_unsafe_ids_does_not_check_the_status_file_of_a_dispatch_with_a_record():
    entry = wf_x(status=status(epic="x; id", session="S1"))

    assert ds.unsafe_ids([entry]) == []


def test_unsafe_ids_refuses_an_unsafe_branch_of_the_worktree_of_a_record():
    entry = wf_x()

    assert ds.unsafe_ids([entry], {entry["worktree"]: "x$(id)"}) == [
        f"{WFX_LEDGER}: unsafe branch 'x$(id)'"
    ]


# landed and in-session records

LANDED_RECORD = {key: value for key, value in record().items() if key != "step"} | {
    "standing": "landed",
    "state": "landed",
    "main at": "4f1c0d2a9b8e7f6a5b4c3d2e1f0a9b8c7d6e5f4a",
}


def test_a_dispatch_whose_record_is_landed_is_left_out_of_the_listing():
    assert ds.listed_dispatches([wf_x(record=LANDED_RECORD), dispatch()]) == [
        dispatch()
    ]


def test_a_dispatch_whose_record_is_working_stays_in_the_listing():
    assert ds.listed_dispatches([wf_x()]) == [wf_x()]


def test_a_dispatch_with_a_record_in_session_lists_dispatcher_in_session():
    in_session = record(
        mode="in-session", session="77aa88bb", step="wf-y.1", unit="wf-y"
    )
    effective = ds.effective_status(in_session, None)

    assert (
        ds.list_line(
            wf_x(record=in_session, status=effective),
            listing(agent_entry(sessionId="77aa88bb")),
            SOCKETS,
        )
        == "wf-y running wf-y.1 questions:0 dispatcher:in-session"
    )


def test_an_in_session_dispatch_is_not_looked_up_as_alive_or_stopped():
    in_session = record(mode="in-session")

    assert (
        ds.list_line(wf_x(record=in_session), listing(), set())
        == "wf-x running wf-x.2 questions:0 dispatcher:in-session"
    )


def test_show_lines_print_the_mode_of_the_record_right_after_the_session_line():
    assert ds.show_lines(wf_x(), {}, ACTIVITY)[1:4] == [
        "session: 3f2a9c1e",
        "mode: dispatcher",
        ACTIVITY,
    ]


def test_show_lines_print_an_in_session_mode():
    assert ds.show_lines(wf_x(record=record(mode="in-session")), {}, ACTIVITY)[2] == (
        "mode: in-session"
    )


def test_show_lines_of_a_dispatch_with_no_feature_record_say_mode_none():
    assert ds.show_lines(dispatch(), {}, ACTIVITY)[1:4] == [
        "session: aaaa0001",
        "mode: none",
        ACTIVITY,
    ]


LEFTOVERS = [
    "worktree-wf-x-feed on main",
    "worktree-wf-x.3-retry not on main",
]
LEFTOVER_LINES = [
    "leftover: worktree-wf-x-feed on main",
    "leftover: worktree-wf-x.3-retry not on main",
]


def test_show_lines_of_a_landed_record_end_with_its_leftovers_after_the_ledger():
    entry = wf_x(record=LANDED_RECORD | {"leftover": LEFTOVERS})

    assert ds.show_lines(entry, {}, ACTIVITY)[-3:] == [
        f"ledger: {WFX_LEDGER}/ledger.md",
        *LEFTOVER_LINES,
    ]


def test_show_text_puts_the_leftovers_before_the_questions_text():
    entry = wf_x(record=LANDED_RECORD | {"leftover": LEFTOVERS}, questions=B_ENTRY)

    assert ds.show_text(entry, {}, ACTIVITY).endswith(
        f"ledger: {WFX_LEDGER}/ledger.md\n"
        "leftover: worktree-wf-x-feed on main\n"
        "leftover: worktree-wf-x.3-retry not on main\n"
        "## B.1: Which date format?\nISO or local?\n"
    )


def test_show_lines_of_a_landed_record_with_no_leftover_print_no_leftover_line():
    lines = ds.show_lines(wf_x(record=LANDED_RECORD), {}, ACTIVITY)

    assert [line for line in lines if line.startswith("leftover:")] == []


def test_record_fields_splits_on_newline_only_so_a_line_separator_stays_in_its_value():
    text = "version: 1\nstep: build\u2028standing: landed\n"

    fields = ds.record_fields(text)

    assert (fields["step"], "standing" in fields) == (
        "build\u2028standing: landed",
        False,
    )


# unsafe_record_field


@pytest.mark.parametrize(
    "fields, want",
    [
        pytest.param(
            {"unit": "wf-x", "step": "build"}, None, id="no control character"
        ),
        pytest.param({"unit": "wf-x", "step": "a\x1b]0;x\x07"}, "step", id="escape"),
        pytest.param({"unit": "wf-x", "step": "a\u2028b"}, "step", id="line separator"),
        pytest.param({"unit": "wf-x", "mode": "a\rb"}, "mode", id="carriage return"),
        pytest.param({"unit": "wf-x", "state": "a\x7fb"}, "state", id="delete"),
        pytest.param({"unit": "wf-x", "state": "a\x85b"}, "state", id="next line"),
        pytest.param(
            {"unit": "wf-x", "leftover": ["/tmp/ok", "/tmp/a\x1bb"]},
            "leftover",
            id="a leftover entry",
        ),
    ],
)
def test_unsafe_record_field_names_the_first_field_holding_a_control_character(
    fields, want
):
    assert ds.unsafe_record_field(fields) == want


# waiting_line, waiting_runs

P = Path("/work/p")
Q = Path("/work/q")
WHY = "the new log format reaches main first"


def waiting_record(**overrides):
    return {
        "unit": "wf-x",
        "mode": "dispatcher",
        "session": "3f2a9c1e",
        "standing": "blocked",
        "state": "waiting on other work",
        "waiting on": "work",
        "work": "wf-y.2",
        "work project": "/work/p",
        "why": WHY,
        **overrides,
    }


def waiting_dispatch(project=Q, **record_overrides):
    record = waiting_record(**record_overrides)
    unit = record["unit"]
    return dispatch(
        dir=f"{unit}-feed",
        status={
            "epic": unit,
            "session": record["session"],
            "state": record["state"],
        },
        record=record,
        ledger=f"{project}/.dispatch/{unit}-feed",
    )


def held_line(dispatcher):
    return (
        f"wf-x in /work/q {dispatcher} session:3f2a9c1e "
        f"waits for wf-y.2 in /work/p: {WHY}"
    )


@pytest.mark.parametrize(
    "mode, pid, want",
    [
        pytest.param(
            "dispatcher",
            4242,
            held_line("dispatcher:alive"),
            id="a run with a live dispatcher says alive",
        ),
        pytest.param(
            "dispatcher",
            None,
            held_line("dispatcher:stopped"),
            id="a run whose dispatcher has no pid says stopped",
        ),
        pytest.param(
            "in-session",
            4242,
            held_line("dispatcher:in-session"),
            id="a run in a user's own session says in-session",
        ),
    ],
)
def test_waiting_line(mode, pid, want):
    agents = listing(agent_entry(id="3f2a9c1e", sessionId="3f2a9c1e", pid=pid))

    assert ds.waiting_line(Q, waiting_dispatch(mode=mode), agents, SOCKETS) == want


def test_waiting_runs_keeps_only_the_runs_whose_record_waits_on_work():
    held = (Q, waiting_dispatch())
    held_for_other_work = (
        Q,
        waiting_dispatch(unit="wf-z", work="bs-9", **{"work project": "/work/r"}),
    )
    on_the_owner = (Q, waiting_dispatch(unit="wf-a", **{"waiting on": "human"}))
    on_a_time = (
        Q,
        waiting_dispatch(unit="wf-b", **{"waiting on": "2026-12-18T13:45:00Z"}),
    )
    working = (
        Q,
        dispatch(
            record={
                key: value
                for key, value in waiting_record(standing="working").items()
                if key not in ("waiting on", "work", "work project", "why")
            }
        ),
    )
    with_no_record = (Q, dispatch_b())

    assert ds.waiting_runs(
        [held, on_the_owner, on_a_time, working, with_no_record, held_for_other_work]
    ) == [held, held_for_other_work]


def test_waiting_runs_are_ordered_by_project_then_by_epic():
    p_z = (P, waiting_dispatch(P, unit="wf-z"))
    q_a = (Q, waiting_dispatch(unit="wf-a"))
    q_b = (Q, waiting_dispatch(unit="wf-b"))

    assert ds.waiting_runs([q_b, q_a, p_z]) == [p_z, q_a, q_b]


# read_projects

P_RUN = (P, waiting_dispatch(P, unit="wf-p"))
Q_RUN = (Q, waiting_dispatch(unit="wf-q"))
Q_BROKEN = Path("/work/q/.dispatch/wf-a-one")


def ledger_of(run):
    return Path(run[1]["ledger"])


def read_projects(folders, ledgers, dispatches):
    """read_projects over P and Q, with `ledgers` and `dispatches` in memory.

    A value that is an exception is raised. A folder missing from the checkouts
    is gone or in no git repository.
    """
    checkouts = {
        "/work/p": P,
        "/work/p/.claude/worktrees/wf-x-feed": P,
        "/work/q": Q,
    }

    def answer(value):
        if isinstance(value, Exception):
            raise value
        return value

    return ds.read_projects(
        folders,
        checkouts.get,
        lambda project: [(ledger, None) for ledger in answer(ledgers[project])],
        lambda ledger, worktree: answer(dispatches[ledger]),
    )


def test_read_projects_reads_each_project_once_and_passes_over_a_folder_with_none():
    folders = [
        "/work/p",
        "/work/gone",
        "/work/p/.claude/worktrees/wf-x-feed",
        "/work/q",
        "/work/p",
    ]

    assert read_projects(
        folders,
        {P: [ledger_of(P_RUN)], Q: [ledger_of(Q_RUN)]},
        {ledger_of(P_RUN): P_RUN[1], ledger_of(Q_RUN): Q_RUN[1]},
    ) == ([P_RUN, Q_RUN], [])


def assert_one_line_holding(errors, *facts):
    assert [
        ([fact for fact in facts if fact not in error], "\n" in error)
        for error in errors
    ] == [([], False)]


@pytest.mark.parametrize(
    "error",
    [
        pytest.param(
            ds.Unreadable(f"{Q_BROKEN}/work-status/wf-a: not a version 1 record"),
            id="a record that is no version 1 record",
        ),
        pytest.param(
            PermissionError(13, "Permission denied"),
            id="a file it may not open",
        ),
        pytest.param(
            UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"),
            id="a file that is not text",
        ),
    ],
)
def test_read_projects_names_a_record_it_cannot_read_and_reads_the_rest(error):
    runs, errors = read_projects(
        ["/work/q", "/work/p"],
        {Q: [Q_BROKEN, ledger_of(Q_RUN)], P: [ledger_of(P_RUN)]},
        {Q_BROKEN: error, ledger_of(Q_RUN): Q_RUN[1], ledger_of(P_RUN): P_RUN[1]},
    )

    assert runs == [Q_RUN, P_RUN]
    assert_one_line_holding(errors, str(Q_BROKEN), str(error))


def test_read_projects_leaves_out_a_project_where_an_epic_has_two_ledgers():
    one = Path("/work/q/.dispatch/wf-q-feed")
    old = Path("/work/q/.dispatch/wf-q-old")

    runs, errors = read_projects(
        ["/work/q", "/work/p"],
        {Q: [one, old], P: [ledger_of(P_RUN)]},
        {
            one: Q_RUN[1],
            old: {**Q_RUN[1], "dir": "wf-q-old", "ledger": str(old)},
            ledger_of(P_RUN): P_RUN[1],
        },
    )

    assert runs == [P_RUN]
    assert_one_line_holding(errors, f"epic wf-q has two ledgers: {one} and {old}")


def test_read_projects_leaves_out_only_the_record_with_unsafe_ids_in_one_line():
    bad = Path("/work/q/.dispatch/wf-a-one")
    record = {**Q_RUN[1]["record"], "unit": "a$(id)", "session": "x"}
    unsafe = {**Q_RUN[1], "dir": "wf-a-one", "record": record, "ledger": str(bad)}

    runs, errors = read_projects(
        ["/work/q", "/work/p"],
        {Q: [bad, ledger_of(Q_RUN)], P: [ledger_of(P_RUN)]},
        {bad: unsafe, ledger_of(Q_RUN): Q_RUN[1], ledger_of(P_RUN): P_RUN[1]},
    )

    assert runs == [Q_RUN, P_RUN]
    assert_one_line_holding(errors, str(bad), "unsafe")


# checkout_of, main waiting

HELD_SESSION = "3f2a9c1e"
NO_REPOSITORY = "fatal: not a git repository (or any of the parent directories): .git\n"


def completed(stdout="", returncode=0, stderr=""):
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


def fake_tools(monkeypatch, checkouts, claude=None):
    """Replace the script's `run`.

    `checkouts` maps a folder to what git answers there: the common dir as
    text, or a failed result. None as the folder is the current directory.
    """

    def run(command, cwd=None):
        if command == ["claude", "agents", "--json", "--all"]:
            return claude
        assert command == ["git", "rev-parse", "--git-common-dir"]
        folder = None if cwd is None else str(cwd)
        if folder is not None and not os.access(folder, os.X_OK):
            raise PermissionError(13, "Permission denied", folder)
        answer = checkouts.get(folder, completed(returncode=128, stderr=NO_REPOSITORY))
        return completed(f"{answer}\n") if isinstance(answer, str) else answer

    monkeypatch.setattr(ds, "run", run)


WORKTREE = "repo/.claude/worktrees/wf-x-feed"


def fake_git_folders(base, monkeypatch):
    """A repository, a worktree of it and a plain folder, with git faked."""
    (base / WORKTREE).mkdir(parents=True)
    (base / "plain").mkdir()
    fake_tools(
        monkeypatch,
        {str(base / "repo"): ".git", str(base / WORKTREE): f"{base}/repo/.git"},
    )


def real_git_folders(base, monkeypatch):
    """The same folders made by real git, which sees no config or repository outside."""
    for name in [name for name in os.environ if name.startswith("GIT_")]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(base))
    (base / "repo").mkdir()
    (base / "plain").mkdir()
    git(base / "repo", "init", "-q")
    git(base / "repo", "commit", "-q", "--allow-empty", "-m", "start")
    git(base / "repo", "worktree", "add", "-q", str(base / WORKTREE))


@pytest.fixture(
    params=[
        pytest.param(fake_git_folders, id="fake git"),
        pytest.param(real_git_folders, id="real git", marks=pytest.mark.slow),
    ]
)
def git_folders(request, tmp_path, monkeypatch):
    base = tmp_path.resolve()
    request.param(base, monkeypatch)
    return base


@pytest.mark.parametrize(
    "folder, want",
    [
        pytest.param("repo", "repo", id="a main checkout is itself"),
        pytest.param(
            WORKTREE,
            "repo",
            id="a worktree leads to the main checkout of its repository",
        ),
    ],
)
def test_checkout_of_a_folder_in_a_repository(git_folders, folder, want):
    assert ds.checkout_of(str(git_folders / folder)) == git_folders / want


def test_checkout_of_a_folder_in_no_git_repository_is_none(git_folders):
    assert ds.checkout_of(str(git_folders / "plain")) is None


def test_checkout_of_a_folder_that_is_gone_is_none(tmp_path, monkeypatch):
    fake_tools(monkeypatch, {})

    assert ds.checkout_of(str(tmp_path / "gone")) is None


def test_checkout_of_asks_git_in_the_c_locale_so_its_message_is_untranslated(
    tmp_path, monkeypatch
):
    seen = []

    def run(command, cwd=None):
        seen.append(os.environ.get("LC_ALL"))
        return completed(".git\n")

    monkeypatch.setenv("LC_ALL", "sv_SE.UTF-8")
    monkeypatch.setattr(ds, "run", run)

    ds.checkout_of(str(tmp_path))

    assert seen == ["C"]


def hold(project, unit, without=None, text=None):
    """A ledger at the project root whose record waits for wf-y.2 in /work/p.

    `without` leaves that field's line out of the record; `text` replaces it.
    """
    record = record_file(
        unit,
        HELD_SESSION,
        "blocked",
        "waiting on other work",
        waiting_on="work",
        work="wf-y.2",
        work_project="/work/p",
        why=WHY,
    )
    lines = [
        line
        for line in record.splitlines()
        if without is None or not line.startswith(f"{without}: ")
    ]
    ledger = project / f".dispatch/{unit}-feed"
    write_ledger(ledger, records={unit: text or "\n".join(lines) + "\n"})
    return ledger


def held_output(project, unit, dispatcher="dispatcher:stopped"):
    return (
        f"{unit} in {project} {dispatcher} session:{HELD_SESSION} "
        f"waits for wf-y.2 in /work/p: {WHY}\n"
    )


def listed_in(*folders, pid=None):
    """A successful `claude agents`: the owner in the first folder, then the run's.

    The run's session is stopped unless `pid` is given.
    """
    owner = agent_entry(id="0e0e0e0e", sessionId="0e0e0e0e", cwd=str(folders[0]))
    stopped = [
        {"id": HELD_SESSION, "sessionId": HELD_SESSION, "cwd": str(folder), "pid": pid}
        for folder in folders[1:]
    ]
    return completed(json.dumps([owner, *stopped]))


@pytest.fixture
def projects(tmp_path, monkeypatch):
    """The owner's project p, the current directory, and another project q."""
    base = tmp_path.resolve()
    p, q = base / "p", base / "q"
    p.mkdir()
    q.mkdir()
    monkeypatch.chdir(p)
    monkeypatch.setenv("DISPATCH_STATUS_SOCKET_DIR", str(base / "socks"))
    return p, q


def two_projects(monkeypatch, p, q, q_answer=None, pid=None):
    fake_tools(
        monkeypatch,
        {None: f"{p}/.git", str(p): f"{p}/.git", str(q): q_answer or f"{q}/.git"},
        listed_in(p, q, pid=pid),
    )


@pytest.fixture
def lock():
    """Take every permission off a path, and give it back after the test."""
    locked = []

    def take(path):
        path.chmod(0)
        locked.append(path)

    yield take
    for path in reversed(locked):
        path.chmod(0o755)


def run_waiting(capsys):
    try:
        ds.main(["waiting"])
        code = 0
    except SystemExit as exit_:
        code = exit_.code
    out, err = capsys.readouterr()
    return code, out, err


@pytest.mark.parametrize(
    "locked",
    [
        pytest.param(".dispatch", id="a project whose .dispatch may not be read"),
        pytest.param(".", id="a project whose root may not be entered"),
    ],
)
def test_waiting_names_a_project_it_cannot_read_and_lists_the_rest(
    monkeypatch, capsys, projects, lock, locked
):
    p, q = projects
    hold(p, "wf-p")
    hold(q, "wf-q")
    two_projects(monkeypatch, p, q)
    lock(q / locked)

    code, out, err = run_waiting(capsys)

    assert (code, out) == (1, held_output(p, "wf-p"))
    assert_one_line_holding(err.splitlines(), str(q), "Permission denied")


@pytest.mark.parametrize(
    "locked",
    [
        pytest.param(
            ".claude/worktrees", id="a project whose worktrees may not be listed"
        ),
        pytest.param(
            ".claude/worktrees/wf-w-feed/.dispatch",
            id="a worktree whose .dispatch may not be listed",
        ),
    ],
)
def test_waiting_names_a_worktree_folder_it_cannot_read_and_lists_the_rest(
    monkeypatch, capsys, projects, lock, locked
):
    p, q = projects
    hold(p, "wf-p")
    hold(q, "wf-q")
    hold(q / ".claude/worktrees/wf-w-feed", "wf-w")
    two_projects(monkeypatch, p, q)
    lock(q / locked)

    code, out, err = run_waiting(capsys)

    assert (code, out) == (1, held_output(p, "wf-p") + held_output(q, "wf-q"))
    assert_one_line_holding(err.splitlines(), str(q / locked), "Permission denied")


def the_ledger_dir(ledger):
    return ledger


def the_record(ledger):
    return ledger / "work-status/wf-a"


def the_record_folder(ledger):
    return ledger / "work-status"


def the_folder_its_status_links_into(ledger):
    """Make the status file a link into a folder of its own, which it returns."""
    elsewhere = ledger.parent.parent / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "status").write_text("state: running\n")
    (ledger / "status").symlink_to(elsewhere / "status")
    return elsewhere


@pytest.mark.parametrize(
    "path_to_lock",
    [
        pytest.param(the_ledger_dir, id="a ledger dir that may not be entered"),
        pytest.param(the_record, id="a record that may not be read"),
        pytest.param(the_record_folder, id="a work-status dir that may not be read"),
        pytest.param(
            the_folder_its_status_links_into,
            id="a status file that may not be looked up",
        ),
    ],
)
def test_waiting_names_a_ledger_it_cannot_read_and_lists_the_projects_other_runs(
    monkeypatch, capsys, projects, lock, path_to_lock
):
    p, q = projects
    broken = hold(p, "wf-a")
    hold(p, "wf-p")
    two_projects(monkeypatch, p, q)
    lock(path_to_lock(broken))

    code, out, err = run_waiting(capsys)

    assert (code, out) == (1, held_output(p, "wf-p"))
    assert_one_line_holding(err.splitlines(), str(broken), "Permission denied")


def test_waiting_names_a_folder_git_refuses_in_one_line_and_lists_the_rest(
    monkeypatch, capsys, projects
):
    p, q = projects
    hold(p, "wf-p")
    refusal = completed(
        returncode=128,
        stderr=(
            f"fatal: detected dubious ownership in repository at '{q}'\n"
            "To add an exception for this directory, call:\n"
            "\n"
            f"\tgit config --global --add safe.directory {q}\n"
        ),
    )
    two_projects(monkeypatch, p, q, q_answer=refusal, pid=77)
    (p.parent / "socks").mkdir()
    (p.parent / "socks/77.sock").touch()

    code, out, err = run_waiting(capsys)

    assert (code, out) == (1, held_output(p, "wf-p", "dispatcher:alive"))
    assert_one_line_holding(err.splitlines(), str(q), "dubious ownership")


@pytest.mark.parametrize(
    "without, text, fact",
    [
        pytest.param(
            None, "version: 2\n", "version 1", id="a record of another version"
        ),
        pytest.param("why", None, "'why'", id="a record with no why"),
        pytest.param(
            "work project",
            None,
            "'work project'",
            id="a record with no work project",
        ),
        pytest.param("work", None, "'work'", id="a record with no work"),
        pytest.param("mode", None, "'mode'", id="a record with no mode"),
        pytest.param("unit", None, "'unit'", id="a record with no unit"),
    ],
)
def test_waiting_names_an_unreadable_record_and_lists_the_rest(
    monkeypatch, capsys, projects, without, text, fact
):
    p, q = projects
    broken = hold(p, "wf-a", without=without, text=text)
    hold(p, "wf-p")
    two_projects(monkeypatch, p, q)

    code, out, err = run_waiting(capsys)

    assert (code, out) == (1, held_output(p, "wf-p"))
    assert_one_line_holding(err.splitlines(), str(broken), fact)


def test_waiting_prints_one_line_for_a_project_whose_path_holds_a_newline(
    monkeypatch, capsys, projects
):
    p, _ = projects
    odd = p.parent / "q\nforged"
    hold(odd, "wf-q")
    two_projects(monkeypatch, p, odd)

    assert run_waiting(capsys) == (0, held_output(f"{p.parent}/q\\nforged", "wf-q"), "")


def test_waiting_names_a_project_whose_path_reads_as_a_run_and_lists_the_rest(
    monkeypatch, capsys, projects
):
    p, _ = projects
    forged = p.parent / f"p dispatcher:stopped waits for wf-y.2 in {p}: ready"
    hold(p, "wf-p")
    hold(forged, "wf-q")
    two_projects(monkeypatch, p, forged)

    code, out, err = run_waiting(capsys)

    assert (code, out) == (1, held_output(p, "wf-p"))
    assert_one_line_holding(err.splitlines(), repr(str(forged)))


def test_waiting_lists_a_project_whose_path_holds_spaces(monkeypatch, capsys, projects):
    p, _ = projects
    spaced = p.parent / "my other project"
    hold(spaced, "wf-q")
    two_projects(monkeypatch, p, spaced)

    assert run_waiting(capsys) == (0, held_output(spaced, "wf-q"), "")


def test_waiting_reads_the_project_it_runs_in_when_no_listed_session_is_there(
    monkeypatch, capsys, projects
):
    p, q = projects
    hold(p, "wf-p")
    fake_tools(
        monkeypatch,
        {None: f"{p}/.git", str(p): f"{p}/.git", str(q): f"{q}/.git"},
        listed_in(q),
    )

    assert run_waiting(capsys) == (0, held_output(p, "wf-p"), "")


def test_waiting_names_a_ledger_with_a_newline_in_its_name_in_one_line(
    monkeypatch, capsys, projects
):
    p, q = projects
    write_ledger(p / ".dispatch/a\nsecond line")
    hold(p, "wf-p")
    two_projects(monkeypatch, p, q)

    code, out, err = run_waiting(capsys)

    assert (code, out) == (1, held_output(p, "wf-p"))
    escaped = f"{p}/.dispatch/a\\nsecond line"
    assert_one_line_holding(err.splitlines(), escaped, "unsafe directory name")


BLIND_LINE = (
    "dispatch-status: the claude agents listing carries no pids (sandboxed?); "
    "run it outside the sandbox\n"
)


@pytest.mark.parametrize(
    "claude, message",
    [
        pytest.param(
            completed(returncode=1, stderr="unable to list agents\n"),
            "unable to list agents\n",
            id="a listing that fails gives its message and no run",
        ),
        pytest.param(
            completed(json.dumps([agent_entry(pid=None)])),
            BLIND_LINE,
            id="a listing where no entry has a pid gives no run",
        ),
        pytest.param(completed("[]"), BLIND_LINE, id="an empty listing gives no run"),
    ],
)
def test_waiting_stops_on_a_listing_it_cannot_use(
    monkeypatch, capsys, projects, claude, message
):
    p, _ = projects
    hold(p, "wf-p")
    fake_tools(monkeypatch, {None: f"{p}/.git", str(p): f"{p}/.git"}, claude)

    assert run_waiting(capsys) == (1, "", message)
