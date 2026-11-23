"""Units: transcripts.py, the decision points of Claude Code transcripts.

skipped_project, question_of, extract and number are pure: the parsed entries
of one file come in as `(line_number, object)` pairs, the points are the return
value. Transcripts.read is the real collaborator and is tested against a real
temp HOME, with no mocks, like the page store.
"""

import json
import os

import pytest
import wr
from weekly_review.transcripts import (
    Transcripts,
    extract,
    number,
    question_of,
    skipped_project,
)

START = wr.utc(2026, 11, 16, 7, 0)
END = wr.utc(2026, 11, 23, 7, 0)
IN_PERIOD = "2026-11-18T10:00:00.000Z"
LATER = "2026-11-18T10:05:00.000Z"
BEFORE_START = "2026-11-16T06:59:00.000Z"
AT_START = "2026-11-16T07:00:00.000Z"
AT_END = "2026-11-23T07:00:00.000Z"
PROJECT = "-Users-ba-repo"
PATH = "/home/u/.claude/projects/-Users-ba-repo/s.jsonl"


def assistant(ts, text):
    return {
        "type": "assistant",
        "timestamp": ts,
        "message": {"content": [{"type": "text", "text": text}]},
    }


def human(ts, content, **fields):
    return {
        "type": "user",
        "timestamp": ts,
        "origin": {"kind": "human"},
        "message": {"content": content},
        **fields,
    }


def dialog(ts, tool_id, questions):
    block = {
        "type": "tool_use",
        "id": tool_id,
        "name": "AskUserQuestion",
        "input": {"questions": questions},
    }
    return {"type": "assistant", "timestamp": ts, "message": {"content": [block]}}


def dialog_answer(ts, tool_id, text, **fields):
    block = {"type": "tool_result", "tool_use_id": tool_id, "content": text}
    return {"type": "user", "timestamp": ts, "message": {"content": [block]}, **fields}


def which_db():
    return [{"question": "Which db?", "options": ["pg", "sqlite"]}]


def lines(*entries):
    return list(enumerate(entries, start=1))


def point(**overrides):
    """What extract returns for the default pair: an assistant question, then "yes"."""
    return {
        "kind": "H",
        "project": PROJECT,
        "path": PATH,
        "line": 2,
        "ts": IN_PERIOD,
        "question": "Shall I land it?",
        "cand": True,
        "agent_before": "Shall I land it?",
        "user": "yes",
        "section": None,
        **overrides,
    }


def extracted(*entries):
    return extract(PROJECT, PATH, lines(*entries), START, END)


def default_pair():
    return [assistant(IN_PERIOD, "Shall I land it?"), human(IN_PERIOD, "yes")]


def test_an_assistant_question_and_the_humans_answer_make_one_point():
    assert extracted(*default_pair()) == [point()]


def test_an_agent_text_with_no_question_makes_a_point_that_is_not_a_candidate():
    got = extracted(assistant(IN_PERIOD, "Working on it."), human(IN_PERIOD, "ok"))

    assert got == [
        point(question="", cand=False, agent_before="Working on it.", user="ok")
    ]


def test_the_agent_texts_since_the_last_human_turn_are_joined_by_a_blank_line():
    got = extracted(
        assistant(IN_PERIOD, "First part."),
        assistant(IN_PERIOD, "Second part?"),
        human(IN_PERIOD, "yes"),
    )

    assert got == [
        point(
            line=3,
            question="Second part?",
            agent_before="First part.\n\nSecond part?",
        )
    ]


def test_the_agent_text_of_a_turn_that_is_not_a_candidate_is_cut_to_its_last_400_characters():
    got = extracted(assistant(IN_PERIOD, "x" * 500), human(IN_PERIOD, "ok"))

    assert got[0]["agent_before"] == "x" * 400


def test_a_long_closing_message_gives_the_section_of_its_full_text_not_of_the_cut_one():
    closing = "Open for you:\n" + "y" * 1600

    got = extracted(assistant(IN_PERIOD, closing), human(IN_PERIOD, "ok"))

    assert got[0]["section"] == "Open for you"


def test_the_users_text_is_cut_to_1200_characters():
    got = extracted(
        assistant(IN_PERIOD, "Working on it."), human(IN_PERIOD, "u" * 1500)
    )

    assert len(got[0]["user"]) == 1200


def test_text_blocks_of_a_human_turn_are_joined_by_a_newline():
    blocks = [{"type": "text", "text": "a"}, {"type": "text", "text": "b"}]

    got = extracted(assistant(IN_PERIOD, "Shall I land it?"), human(IN_PERIOD, blocks))

    assert got == [point(user="a\nb")]


def test_a_system_reminder_is_stripped_from_the_users_text():
    got = extracted(
        assistant(IN_PERIOD, "Shall I land it?"),
        human(IN_PERIOD, "yes<system-reminder>noise</system-reminder>"),
    )

    assert got == [point()]


@pytest.mark.parametrize(
    "ts, want",
    [
        pytest.param(BEFORE_START, [], id="a turn before the start"),
        pytest.param(AT_END, [], id="a turn exactly at the end"),
        pytest.param(AT_START, [point(ts=AT_START)], id="a turn exactly at the start"),
    ],
)
def test_a_human_turn_counts_only_when_its_own_timestamp_is_in_the_period(ts, want):
    got = extracted(assistant(IN_PERIOD, "Shall I land it?"), human(ts, "yes"))

    assert got == want


@pytest.mark.parametrize(
    "entry",
    [
        pytest.param(human(IN_PERIOD, "yes", isSidechain=True), id="a sidechain turn"),
        pytest.param(human(IN_PERIOD, "yes", isMeta=True), id="a meta turn"),
        pytest.param(
            {**human(IN_PERIOD, "yes"), "origin": {"kind": "task-notification"}},
            id="a task notification",
        ),
        pytest.param(
            {**human(IN_PERIOD, "yes"), "origin": {"kind": "peer"}}, id="a peer message"
        ),
        pytest.param(
            human(
                IN_PERIOD, [{"type": "tool_result", "tool_use_id": "t", "content": "x"}]
            ),
            id="a tool result with no text",
        ),
    ],
)
def test_an_entry_that_is_not_a_human_turn_makes_no_point(entry):
    assert extracted(assistant(IN_PERIOD, "Shall I land it?"), entry) == []


def test_a_sidechain_assistant_text_is_not_part_of_the_context():
    got = extracted(
        assistant(IN_PERIOD, "Shall I land it?"),
        {**assistant(IN_PERIOD, "Side talk."), "isSidechain": True},
        human(IN_PERIOD, "yes"),
    )

    assert got == [point(line=3)]


def test_a_task_notification_does_not_reset_the_context():
    notification = {**human(IN_PERIOD, "done"), "origin": {"kind": "task-notification"}}

    got = extracted(
        assistant(IN_PERIOD, "Shall I land it?"), notification, human(LATER, "yes")
    )

    assert got == [point(line=3, ts=LATER)]


def test_a_human_turn_before_the_period_still_resets_the_context():
    got = extracted(
        assistant(BEFORE_START, "Old question?"),
        human(BEFORE_START, "no"),
        assistant(IN_PERIOD, "Shall I land it?"),
        human(IN_PERIOD, "yes"),
    )

    assert got == [point(line=4)]


def test_two_human_turns_come_in_line_order():
    got = extracted(
        assistant(IN_PERIOD, "Shall I land it?"),
        human(IN_PERIOD, "yes"),
        assistant(LATER, "Is that all?"),
        human(LATER, "no"),
    )

    assert [(p["line"], p["user"]) for p in got] == [(2, "yes"), (4, "no")]


def test_an_answered_dialog_makes_a_point_with_the_dialog_text_appended_to_the_context():
    got = extracted(
        assistant(IN_PERIOD, "Setting up storage."),
        dialog(IN_PERIOD, "t1", which_db()),
        dialog_answer(
            LATER, "t1", "ignored", toolUseResult={"answers": {"Which db?": "pg"}}
        ),
    )

    assert got == [
        point(
            kind="A",
            line=2,
            question="Which db?",
            agent_before=(
                "Setting up storage.\n[AskUserQuestion dialog] "
                '[{"question": "Which db?", "options": ["pg", "sqlite"]}]'
            ),
            user='{"Which db?": "pg"}',
        )
    ]


def test_a_dialog_after_a_long_closing_message_gives_the_section_of_the_full_text():
    closing = "Open for you:\n" + "y" * 3000

    got = extracted(
        assistant(IN_PERIOD, closing),
        dialog(IN_PERIOD, "t1", which_db()),
        dialog_answer(LATER, "t1", "pg"),
    )

    assert got[0]["section"] == "Open for you"


def test_a_dialog_answered_without_structured_answers_uses_the_result_text():
    got = extracted(
        assistant(IN_PERIOD, "Setting up storage."),
        dialog(IN_PERIOD, "t1", which_db()),
        dialog_answer(LATER, "t1", "pg"),
    )

    assert got[0]["user"] == "pg"


def test_a_dialog_whose_questions_hold_no_question_mark_takes_its_question_from_the_context():
    got = extracted(
        assistant(IN_PERIOD, "Which one do you want?"),
        dialog(IN_PERIOD, "t1", [{"question": "Pick one", "options": ["a"]}]),
        dialog_answer(LATER, "t1", "a"),
    )

    assert got[0]["question"] == "Which one do you want?"


def test_a_dialog_asked_before_the_period_makes_no_point():
    got = extracted(
        dialog(BEFORE_START, "t1", which_db()), dialog_answer(IN_PERIOD, "t1", "pg")
    )

    assert got == []


def test_a_dialog_nobody_answered_makes_no_point():
    assert extracted(dialog(IN_PERIOD, "t1", which_db())) == []


def test_a_sidechain_dialog_makes_no_point():
    got = extracted(
        {**dialog(IN_PERIOD, "t1", which_db()), "isSidechain": True},
        dialog_answer(LATER, "t1", "pg"),
    )

    assert got == []


@pytest.mark.parametrize(
    "project, own, want",
    [
        pytest.param(
            "-private-tmp-eval-1", "-Users-ba-repo", True, id="a private tmp run"
        ),
        pytest.param(
            "-private-var-folders-ab-T-probe",
            "-Users-ba-repo",
            True,
            id="a private var folder",
        ),
        pytest.param(
            "-var-folders-ab-T-probe", "-Users-ba-repo", True, id="a var folder"
        ),
        pytest.param(
            "-Users-ba-other", "-Users-ba-repo", False, id="another real project"
        ),
        pytest.param(
            "-private-tmp-repo",
            "-private-tmp-repo",
            False,
            id="the repo's own project even under a private tmp",
        ),
    ],
)
def test_a_sandbox_project_is_skipped_except_the_repos_own(project, own, want):
    assert skipped_project(project, own) is want


@pytest.mark.parametrize(
    "text, want",
    [
        pytest.param("", "", id="no text"),
        pytest.param("All done.", "", id="no question"),
        pytest.param("Shall I land it?", "Shall I land it?", id="one question"),
        pytest.param(
            "Which db? Or which cache? Fine.", "Or which cache?", id="the last question"
        ),
        pytest.param("What next?\nSee below", "What next?", id="split at a newline"),
        pytest.param("Done! Ready? Yes. Go", "Ready?", id="split after an exclamation"),
    ],
)
def test_the_question_is_the_last_sentence_ending_in_a_question_mark(text, want):
    assert question_of(text) == want


def test_a_question_is_at_most_200_characters():
    assert len(question_of("w" * 300 + "?")) == 200


def test_points_are_numbered_by_kind_in_the_order_given():
    points = [point(kind="H"), point(kind="A"), point(kind="H")]

    assert [p["id"] for p in number(points)] == ["H0001", "A001", "H0002"]


def test_numbering_adds_the_id_and_keeps_every_other_field():
    assert number([point()]) == [{**point(), "id": "H0001"}]


def write_session(home, project, name, entries, mtime=END):
    directory = home / ".claude" / "projects" / project
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text("".join(f"{line}\n" for line in entries))
    os.utime(path, (mtime.timestamp(), mtime.timestamp()))
    return path


def pair_lines():
    return [json.dumps(entry) for entry in default_pair()]


def read(home, own="-Users-ba-repo"):
    return Transcripts(home).read(START, END, own)


def numbered(path, project=PROJECT, **overrides):
    return {**point(project=project, path=str(path)), "id": "H0001", **overrides}


def test_a_transcript_of_a_project_is_read_into_numbered_points(tmp_path):
    path = write_session(tmp_path, PROJECT, "s.jsonl", pair_lines())

    assert read(tmp_path) == [numbered(path)]


def test_a_home_without_projects_gives_no_points(tmp_path):
    assert read(tmp_path) == []


def test_a_line_that_is_not_json_is_skipped_and_still_counts_for_the_line_number(
    tmp_path,
):
    path = write_session(tmp_path, PROJECT, "s.jsonl", ["not json", *pair_lines()])

    assert read(tmp_path) == [numbered(path, line=3)]


def test_a_subagent_transcript_below_the_session_directory_is_not_read(tmp_path):
    write_session(tmp_path, PROJECT + "/s1/subagents", "agent.jsonl", pair_lines())

    assert read(tmp_path) == []


def test_a_file_that_is_not_a_jsonl_transcript_is_not_read(tmp_path):
    write_session(tmp_path, PROJECT, "notes.txt", pair_lines())

    assert read(tmp_path) == []


def test_a_sandbox_project_directory_is_skipped(tmp_path):
    write_session(tmp_path, "-private-tmp-eval-1", "s.jsonl", pair_lines())

    assert read(tmp_path) == []


def test_the_repos_own_project_directory_is_read_even_under_a_private_tmp(tmp_path):
    own = "-private-tmp-pytest-repo"
    path = write_session(tmp_path, own, "s.jsonl", pair_lines())

    assert read(tmp_path, own=own) == [numbered(path, project=own)]


def test_a_file_last_modified_before_the_start_is_not_read(tmp_path):
    write_session(
        tmp_path, PROJECT, "s.jsonl", pair_lines(), mtime=wr.utc(2026, 11, 16, 6, 0)
    )

    assert read(tmp_path) == []


def test_points_are_numbered_over_the_files_in_sorted_path_order(tmp_path):
    second = write_session(tmp_path, "-b-project", "s.jsonl", pair_lines())
    first = write_session(tmp_path, "-a-project", "s.jsonl", pair_lines())

    assert read(tmp_path) == [
        numbered(first, project="-a-project"),
        numbered(second, project="-b-project", id="H0002"),
    ]


def skill_loads(tmp_path, content):
    path = tmp_path / "s.jsonl"
    path.write_bytes(content)
    return Transcripts(tmp_path).skill_loads(str(path))


def test_the_lines_that_load_a_workflow_skill_are_numbered_from_one(tmp_path):
    content = (
        b'{"type":"user","text":"hello"}\n'
        b'{"type":"user","text":"Launching skill: workflow:dispatch"}\n'
        b"not json at all\n"
        b'{"name":"Skill","input":{"skill":"workflow:test-design"}}\n'
        b'{"name": "Skill", "input": {"skill": "claude-api"}}\n'
    )

    assert skill_loads(tmp_path, content) == [2, 4]


def test_a_transcript_with_no_workflow_skill_has_no_load_line(tmp_path):
    assert skill_loads(tmp_path, b'{"type":"user"}\n') == []


def test_a_line_that_is_not_utf8_is_read_and_the_lines_after_it_are_still_numbered(
    tmp_path,
):
    content = b'\xff\xfe broken\n{"input":{"skill":"workflow:dispatch"}}\n'

    assert skill_loads(tmp_path, content) == [2]


def test_a_transcript_that_cannot_be_read_has_no_answer(tmp_path):
    assert Transcripts(tmp_path).skill_loads(str(tmp_path / "missing.jsonl")) is None
