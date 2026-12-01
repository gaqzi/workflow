"""The pure functions of majordomo's dispatch-status script.

Solitary unit layer: data in, data out, no subprocess, no mock. Discovery of
ledger directories, `git worktree list` and `claude agents` are I/O and belong
to the coordinator, which the black-box test covers.

State nouns:
- dispatch: one discovered dispatch, a dict with
    dir        ledger directory name ("A-alpha")
    status     parsed status dict, or None when there is no status file
    questions  text of questions.md, or None when absent
    ledger     path of the ledger directory
    worktree   path of the worktree holding the ledger, or None at the root
- agent_entry: one item of the parsed `claude agents --json --all` list.
The default dispatch is epic A of the acceptance background.
"""

import importlib.machinery
import importlib.util
from pathlib import Path

import pytest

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
        "questions": None,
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


STATUS_TEXT = (
    "epic: A\nsession: aaaa0001\nstate: running\nstory: A.2\nquestions: 0\n"
    "written: 2026-11-20T10:00\n"
)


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

    assert ds.show_lines(dispatch_b(), branches) == [
        "state: waiting on the human",
        "session: bbbb0002",
        "branch: worktree-B-beta",
        "worktree: /repo/.claude/worktrees/B-beta",
        "ledger: /repo/.claude/worktrees/B-beta/.dispatch/B-beta/ledger.md",
    ]


def test_show_lines_of_a_ledger_at_the_project_root_say_unknown():
    assert ds.show_lines(dispatch(), {}) == [
        "state: running",
        "session: aaaa0001",
        "branch: unknown",
        "worktree: unknown",
        "ledger: /repo/.dispatch/A-alpha/ledger.md",
    ]


def test_show_lines_of_a_status_with_no_session_say_none():
    entry = dispatch(status={k: v for k, v in status().items() if k != "session"})

    assert ds.show_lines(entry, {})[1] == "session: none"


def test_show_lines_of_a_dispatch_with_no_status_say_no_status():
    assert ds.show_lines(no_status(), {})[0] == "state: no-status"


def test_show_text_puts_the_questions_verbatim_after_the_lines():
    branches = {f"{ROOT}/.claude/worktrees/B-beta": "worktree-B-beta"}

    assert ds.show_text(dispatch_b(), branches) == (
        "state: waiting on the human\n"
        "session: bbbb0002\n"
        "branch: worktree-B-beta\n"
        "worktree: /repo/.claude/worktrees/B-beta\n"
        "ledger: /repo/.claude/worktrees/B-beta/.dispatch/B-beta/ledger.md\n"
        "## B.1: Which date format?\nISO or local?\n"
    )


def test_show_text_without_a_questions_file_ends_after_the_lines():
    assert ds.show_text(dispatch(), {}) == (
        "state: running\n"
        "session: aaaa0001\n"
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


# socket_path, address_text


def test_socket_path_is_the_pid_under_the_socket_directory():
    assert ds.socket_path(83892, "/tmp/cc-socks") == "/tmp/cc-socks/83892.sock"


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
