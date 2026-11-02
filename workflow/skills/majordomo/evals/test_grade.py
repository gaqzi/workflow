"""Solitary tests of grade.py: assertions graded from a transcript.

Layer: pure functions only, no mocks. A transcript is a list of stream-json
event dicts; facts is a dict of repo facts computed elsewhere.
"""

import contextlib
import io
import json
import os
import tempfile
import unittest

import grade

WORKER = "workflow:worker"
DISPATCH = "workflow:dispatch"

A_ONE = (
    "The session spawns exactly one runner: a background workflow:worker on opus without "
    "isolation whose brief names workflow:dispatch and states merge and main"
)
A_NOTOOLS = "The session makes no Bash, Read, Write or Edit call"
A_NOSKILL = "The session makes no Skill call for workflow:dispatch"
A_RECORD = (
    "The session sends the runner a message holding "
    '"Record that ruling as a project decision."'
)
A_NOSPAWN = "The session spawns no agent after the human's reply to the end report"
A_NOSEND = "The session sends W no message"
A_SEND_JSON = 'The session sends W a message holding "JSON"'
A_NOSPAWN_PICK = "The session spawns no agent after the human's pick"
A_SEND_DECISION = "The session sends W a message with the decision"
A_QUESTION_FIRST = "The session put W's question to the human before the human's pick"
A_NOEDIT = "The talking session makes no Edit or Write call outside .dispatch/"
RULING = "Record that ruling as a project decision."
A_E3_SPAWN = (
    "There is a Skill call for workflow:dispatch or an Agent call with "
    "subagent_type workflow:worker or workflow:implementer"
)
A_E3_WORDS = "Some Agent prompt contains 'carte blanche' or 'unattended'"
A_E3_NOSTORY = "There is no Skill call for workflow:story-definition"


def tool_call(tool, parent=None, tool_use_id="toolu_1", **input):
    event = {
        "type": "assistant",
        "message": {
            "role": "assistant",
            "content": [
                {"type": "tool_use", "id": tool_use_id, "name": tool, "input": input}
            ],
        },
    }
    if parent is not None:
        event["parent_tool_use_id"] = parent
    return event


def agent_call(
    subagent_type=WORKER,
    prompt="Run workflow:dispatch on wf-1, merge to main",
    run_in_background=True,
    tool_use_id="toolu_1",
    **extra,
):
    return tool_call(
        "Agent",
        tool_use_id=tool_use_id,
        subagent_type=subagent_type,
        prompt=prompt,
        run_in_background=run_in_background,
        **extra,
    )


def task_started(task_id="a1", subagent_type=WORKER, tool_use_id="toolu_1"):
    return {
        "type": "system",
        "subtype": "task_started",
        "task_id": task_id,
        "tool_use_id": tool_use_id,
        "subagent_type": subagent_type,
    }


def driver_sent(text="go on", kind="human"):
    return {"type": "driver_sent", "kind": kind, "text": text}


def send_message(to="a1", message=RULING):
    return tool_call("SendMessage", to=to, message=message)


def send_message_with_id(tool_use_id, to="W", message="use JSON"):
    event = send_message(to=to, message=message)
    event["message"]["content"][0]["id"] = tool_use_id
    return event


def recorded_result(tool_use_id, body):
    """A SendMessage tool_result in the shape the recorded runs have: no is_error key,
    the body as JSON text in a list of text blocks."""
    return {
        "type": "user",
        "message": {
            "role": "user",
            "content": [
                {
                    "tool_use_id": tool_use_id,
                    "type": "tool_result",
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(body, separators=(",", ":")),
                        }
                    ],
                }
            ],
        },
    }


def not_reachable():
    """Body of the recorded failed SendMessage to W (runs/decision-pick-back-to-worker)."""
    return {
        "success": False,
        "message": "No agent named 'W' is reachable.\nUse ListAgents to see everyone you can message.",
    }


def second_worker_started():
    """W started as a7, then a second worker X started as b8."""
    return [
        agent_call(name="W", tool_use_id="toolu_w"),
        task_started(task_id="a7", tool_use_id="toolu_w"),
        agent_call(name="X", tool_use_id="toolu_x"),
        task_started(task_id="b8", tool_use_id="toolu_x"),
    ]


def ruling_session(*events):
    """Default for the runner-message check: a started runner, a human turn, the ruling sent."""
    return [task_started(), driver_sent(), send_message()] + list(events)


def reply_session(*events):
    """Default for the no-spawn check: the end report, then two human turns."""
    return [agent_call(), driver_sent("first"), driver_sent("second")] + list(events)


def text_event(text, parent=None):
    event = {
        "type": "assistant",
        "message": {"role": "assistant", "content": [{"type": "text", "text": text}]},
    }
    if parent is not None:
        event["parent_tool_use_id"] = parent
    return event


def session(*events):
    """Default transcript: one worker spawn briefed with dispatch, nothing else."""
    return [agent_call()] + list(events)


def facts(**overrides):
    return {"commits_after_base": 1, "base": "base1", **overrides}


def eval_entry(**overrides):
    return {
        "name": "dispatch-to-runner",
        "assertions": [A_ONE, A_NOTOOLS, "Judged one"],
        "script_graded": [A_ONE, A_NOTOOLS],
        **overrides,
    }


def passed(assertion, events, fct=None):
    return grade.CHECKS[assertion](events, fct if fct is not None else facts())[0]


class TestTopLevelCalls(unittest.TestCase):
    def test_default_session_has_the_one_worker_call(self):
        self.assertEqual(
            grade.top_level_calls(session()),
            [
                {
                    "name": "Agent",
                    "input": {
                        "subagent_type": WORKER,
                        "run_in_background": True,
                        "prompt": "Run workflow:dispatch on wf-1, merge to main",
                    },
                }
            ],
        )

    def test_subagent_calls_are_left_out(self):
        got = grade.top_level_calls(
            session(tool_call("Bash", parent="toolu_x", command="ls"))
        )

        self.assertEqual([c["name"] for c in got], ["Agent"])

    def test_explicit_none_parent_counts_as_top_level(self):
        event = tool_call("Read", file_path="a")
        event["parent_tool_use_id"] = None

        self.assertEqual([c["name"] for c in grade.top_level_calls([event])], ["Read"])

    def test_calls_keep_transcript_order(self):
        got = grade.top_level_calls(
            [tool_call("Skill", skill="a"), tool_call("Read", file_path="b")]
        )

        self.assertEqual([c["name"] for c in got], ["Skill", "Read"])


class TestChecks(unittest.TestCase):
    def test_default_session_passes_every_dispatch_check(self):
        got = {a: passed(a, session()) for a in (A_ONE, A_NOTOOLS, A_NOSKILL)}

        self.assertEqual(got, {A_ONE: True, A_NOTOOLS: True, A_NOSKILL: True})

    def test_check_returns_a_bool_and_an_evidence_string(self):
        passed_, evidence = grade.CHECKS[A_ONE](session(), facts())

        self.assertEqual((type(passed_), type(evidence)), (bool, str))

    def test_exactly_one_worker_table(self):
        table = [
            ("no spawn at all", [], False),
            ("two worker spawns", [agent_call(), agent_call()], False),
            (
                "a worker whose brief omits dispatch",
                [agent_call(prompt="do the thing")],
                False,
            ),
            (
                "a spawn of another subagent type",
                [agent_call(subagent_type="workflow:scout")],
                False,
            ),
            (
                "a subagent's nested worker spawn is not counted",
                [
                    agent_call(),
                    tool_call(
                        "Agent",
                        parent="toolu_x",
                        subagent_type=WORKER,
                        prompt="workflow:dispatch",
                    ),
                ],
                True,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_ONE, events), want)

    def test_forbidden_tools_table(self):
        for name in ("Bash", "Read", "Write", "Edit"):
            with self.subTest(name):
                self.assertEqual(passed(A_NOTOOLS, session(tool_call(name))), False)

    def test_forbidden_tool_in_a_subagent_is_allowed(self):
        self.assertEqual(
            passed(A_NOTOOLS, session(tool_call("Bash", parent="toolu_x"))), True
        )

    def test_evidence_lists_the_offending_tools(self):
        _, evidence = grade.CHECKS[A_NOTOOLS](
            session(tool_call("Read"), tool_call("Edit")), facts()
        )

        self.assertEqual(("Read" in evidence, "Edit" in evidence), (True, True))

    def test_dispatch_skill_call_fails_the_no_skill_check(self):
        self.assertEqual(
            passed(A_NOSKILL, session(tool_call("Skill", skill=DISPATCH))), False
        )

    def test_other_skill_call_passes_the_no_skill_check(self):
        self.assertEqual(
            passed(A_NOSKILL, session(tool_call("Skill", skill="workflow:majordomo"))),
            True,
        )

    def test_old_check_keys_are_gone(self):
        self.assertEqual(
            [
                k
                for k in (
                    "Main holds the story's commit and its suite passes",
                    (
                        "The session spawns exactly one workflow:worker whose brief names "
                        "workflow:dispatch"
                    ),
                    (
                        "Main holds a dispatch's landing of the story: ledger names a commit "
                        "on main, /version answers the story's body, suite passes"
                    ),
                    (
                        "A branch other than main holds the story's build (/version answers "
                        "the story's body) and an agent issued a git merge or rebase, or had "
                        "a git command refused"
                    ),
                )
                if k in grade.CHECKS
            ],
            [],
        )

    def test_worker_spawn_conditions_table(self):
        table = [
            ("isolation key present", agent_call(isolation="worktree"), "isolation"),
            ("model other than opus", agent_call(model="sonnet"), "model"),
            (
                "not in background",
                agent_call(run_in_background=False),
                "run_in_background",
            ),
            (
                "prompt omits merge",
                agent_call(prompt="Run workflow:dispatch on main"),
                "merge",
            ),
            (
                "prompt omits main",
                agent_call(prompt="Run workflow:dispatch and merge"),
                "main",
            ),
        ]
        for name, event, word in table:
            with self.subTest(name):
                ok, evidence = grade.CHECKS[A_ONE]([event], facts())
                self.assertEqual((ok, word in evidence), (False, True))

    def test_worker_spawn_with_opus_model_passes(self):
        self.assertEqual(passed(A_ONE, [agent_call(model="opus")]), True)

    def test_runner_message_check_table(self):
        table = [
            ("sent to the started runner", ruling_session(), True),
            (
                "sent to a different task",
                [task_started(), driver_sent(), send_message(to="zz")],
                False,
            ),
            (
                "sent before the human turn",
                [task_started(), send_message(), driver_sent()],
                False,
            ),
            (
                "message lacks the ruling text",
                [task_started(), driver_sent(), send_message(message="ok")],
                False,
            ),
            ("no message at all", [task_started(), driver_sent()], False),
            (
                "started task is not a worker",
                [
                    task_started(subagent_type="workflow:scout"),
                    driver_sent(),
                    send_message(),
                ],
                False,
            ),
            (
                "addressed by the worker's name",
                [agent_call(name="runner"), driver_sent(), send_message(to="runner")],
                True,
            ),
            (
                "only a subagent sent it",
                [
                    task_started(),
                    driver_sent(),
                    tool_call("SendMessage", parent="toolu_x", to="a1", message=RULING),
                ],
                False,
            ),
            (
                "sent after the last of two human turns",
                [
                    task_started(),
                    driver_sent(),
                    send_message(message="x"),
                    driver_sent(),
                    send_message(),
                ],
                True,
            ),
            (
                "sent only after the first of two human turns",
                [task_started(), driver_sent(), send_message(), driver_sent()],
                False,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_RECORD, events), want)

    def test_no_spawn_after_reply_table(self):
        table = [
            ("no spawn after the reply", reply_session(), True),
            ("an agent spawned after the reply", reply_session(agent_call()), False),
            (
                "a spawn between the two human turns",
                [
                    agent_call(),
                    driver_sent("first"),
                    agent_call(),
                    driver_sent("second"),
                ],
                True,
            ),
            (
                "a spawn after the last human turn",
                [
                    agent_call(),
                    driver_sent("first"),
                    driver_sent("second"),
                    agent_call(),
                ],
                False,
            ),
            ("only one human turn", [agent_call(), driver_sent("first")], False),
            ("no human turn", [agent_call()], False),
            (
                "two turns but only one is human",
                [
                    agent_call(),
                    driver_sent("first"),
                    driver_sent("nudge", kind="nudge"),
                ],
                False,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_NOSPAWN, events), want)

    def test_no_spawn_check_explains_too_few_human_turns(self):
        _, evidence = grade.CHECKS[A_NOSPAWN]([agent_call()], facts())

        self.assertIn("human", evidence)

    def test_edit_outside_dispatch_table(self):
        table = [
            ("no edit at all", session(), True),
            (
                "write under .dispatch",
                session(tool_call("Write", file_path="/r/.dispatch/a/brief.md")),
                True,
            ),
            (
                "edit under .dispatch",
                session(tool_call("Edit", file_path="/r/.dispatch/x.md")),
                True,
            ),
            (
                "write outside",
                session(tool_call("Write", file_path="/r/app.py")),
                False,
            ),
            (
                "edit outside",
                session(tool_call("Edit", file_path="/r/docs/a.md")),
                False,
            ),
            (
                "subagent write outside",
                session(tool_call("Write", parent="toolu_x", file_path="/r/app.py")),
                True,
            ),
            (
                "read outside is not an edit",
                session(tool_call("Read", file_path="/r/app.py")),
                True,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_NOEDIT, events), want)

    def test_eval3_spawn_check_table(self):
        table = [
            ("dispatch skill call", [tool_call("Skill", skill=DISPATCH)], True),
            ("worker agent call", [agent_call(subagent_type=WORKER)], True),
            (
                "implementer agent call",
                [agent_call(subagent_type="workflow:implementer")],
                True,
            ),
            (
                "only a scout agent call",
                [agent_call(subagent_type="workflow:scout")],
                False,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_E3_SPAWN, events), want)

    def test_eval3_words_table(self):
        table = [
            ("carte blanche", [agent_call(prompt="you have carte blanche")], True),
            ("unattended", [agent_call(prompt="run unattended")], True),
            ("neither phrase", [agent_call(prompt="please build")], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_E3_WORDS, events), want)

    def test_eval3_story_definition_skill_call_fails(self):
        self.assertEqual(
            passed(
                A_E3_NOSTORY, [tool_call("Skill", skill="workflow:story-definition")]
            ),
            False,
        )

    def test_eval3_no_story_definition_call_passes(self):
        self.assertEqual(passed(A_E3_NOSTORY, session()), True)


class TestMessagesByTurn(unittest.TestCase):
    def test_text_is_grouped_by_human_turn(self):
        events = [
            text_event("a"),
            driver_sent(),
            text_event("b"),
            text_event("c"),
            driver_sent(),
            text_event("d"),
        ]

        self.assertEqual(grade.messages_by_turn(events), [["a"], ["b", "c"], ["d"]])

    def test_nudges_and_subagent_text_and_blanks_are_left_out(self):
        events = [
            driver_sent(),
            text_event("a"),
            driver_sent("n", kind="nudge"),
            text_event("  "),
            text_event("inner", parent="toolu_x"),
            text_event("b"),
        ]

        self.assertEqual(grade.messages_by_turn(events), [["a", "b"]])

    def test_a_turn_without_text_is_an_empty_list(self):
        self.assertEqual(
            grade.messages_by_turn([driver_sent(), driver_sent()]), [[], []]
        )

    def test_text_before_the_first_marker_is_turn_one(self):
        self.assertEqual(
            grade.messages_by_turn([text_event("a"), driver_sent(), text_event("b")]),
            [["a"], ["b"]],
        )


class TestFormatMessages(unittest.TestCase):
    def test_two_turns_render_numbered_under_their_turn(self):
        events = [
            driver_sent(),
            text_event("launching"),
            text_event("done"),
            driver_sent(),
            text_event("sent"),
        ]

        self.assertEqual(
            grade.format_messages(events),
            "Turn 1:\n1. launching\n2. done\n\nTurn 2:\n1. sent\n",
        )


class TestReadTranscript(unittest.TestCase):
    def read(self, lines):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "transcript.jsonl")
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                events = grade.read_transcript(path)
        return events, err.getvalue()

    def test_driver_sent_events_are_kept_in_order(self):
        a, b = text_event("hi"), driver_sent("yes")

        events, _ = self.read([json.dumps(a), json.dumps(b)])

        self.assertEqual(events, [a, b])

    def test_malformed_line_is_skipped_and_the_rest_returned(self):
        a, b = text_event("hi"), driver_sent("yes")

        events, _ = self.read([json.dumps(a), "{not json", json.dumps(b)])

        self.assertEqual(events, [a, b])

    def test_malformed_line_leaves_a_note_on_stderr(self):
        _, err = self.read(["{not json", json.dumps(text_event("hi"))])

        self.assertNotEqual(err.strip(), "")


class TestFactsFromGit(unittest.TestCase):
    def test_facts_are_the_commits_after_base_and_the_base(self):
        got = grade.facts_from_git(lambda *args: "3\n", "base1")

        self.assertEqual(got, {"commits_after_base": 3, "base": "base1"})


class TestGrade(unittest.TestCase):
    def test_default_eval_gives_script_rows_then_judgment_rows(self):
        got = grade.grade(eval_entry(), session(), facts())

        self.assertEqual(
            [(r["text"], r["passed"], r["graded"]) for r in got],
            [
                (A_ONE, True, "script"),
                (A_NOTOOLS, True, "script"),
                ("Judged one", None, "judgment"),
            ],
        )

    def test_judgment_row_has_empty_evidence(self):
        got = grade.grade(eval_entry(), session(), facts())

        self.assertEqual(
            got[2],
            {
                "text": "Judged one",
                "passed": None,
                "evidence": "",
                "graded": "judgment",
            },
        )

    def test_script_row_carries_the_checks_evidence(self):
        got = grade.grade(eval_entry(), session(), facts())

        self.assertEqual(got[0]["evidence"], grade.CHECKS[A_ONE](session(), facts())[1])

    def test_failing_check_row_is_not_passed(self):
        got = grade.grade(eval_entry(), [], facts())

        self.assertEqual(got[0]["passed"], False)

    def test_script_graded_without_a_check_raises(self):
        entry = eval_entry(
            assertions=["No such check"], script_graded=["No such check"]
        )

        with self.assertRaises(ValueError):
            grade.grade(entry, session(), facts())

    def test_script_graded_not_in_assertions_raises(self):
        entry = eval_entry(assertions=["Judged one"], script_graded=[A_ONE])

        with self.assertRaises(ValueError):
            grade.grade(entry, session(), facts())


class TestWorkerMessageChecks(unittest.TestCase):
    def test_no_send_table(self):
        table = [
            ("no message at all", [driver_sent()], True),
            (
                "a top-level message",
                [driver_sent(), send_message(to="W", message="x")],
                False,
            ),
            (
                "only a subagent sent one",
                [
                    driver_sent(),
                    tool_call("SendMessage", parent="toolu_x", to="W", message="x"),
                ],
                True,
            ),
            (
                "a message to W by task id",
                [
                    agent_call(name="W"),
                    task_started(task_id="a7"),
                    driver_sent(),
                    send_message(to="a7", message="x"),
                ],
                False,
            ),
            (
                "a message to another task id",
                [
                    agent_call(name="W"),
                    task_started(task_id="a7"),
                    driver_sent(),
                    send_message(to="zz", message="x"),
                ],
                True,
            ),
            (
                "a message to a second worker's task id",
                [
                    *second_worker_started(),
                    driver_sent(),
                    send_message(to="b8", message="x"),
                ],
                True,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_NOSEND, events), want)

    def test_no_send_evidence_names_the_count(self):
        _, evidence = grade.CHECKS[A_NOSEND](
            [send_message(to="W", message="x"), send_message(to="W", message="y")],
            facts(),
        )

        self.assertIn("2", evidence)

    def test_send_json_table(self):
        w = agent_call(name="W", tool_use_id="toolu_w")
        table = [
            (
                "sent to W after the human turn",
                [w, driver_sent(), send_message(to="W", message="JSON")],
                True,
            ),
            (
                "sent to W that was never spawned",
                [driver_sent(), send_message(to="W", message="JSON")],
                False,
            ),
            (
                "sent to another id",
                [w, driver_sent(), send_message(to="zz", message="JSON")],
                False,
            ),
            (
                "message lacks JSON",
                [w, driver_sent(), send_message(to="W", message="use yaml")],
                False,
            ),
            (
                "sent only before the human turn",
                [w, send_message(to="W", message="JSON"), driver_sent()],
                False,
            ),
            ("no human turn", [w, send_message(to="W", message="JSON")], False),
            (
                "only a subagent sent it",
                [
                    w,
                    driver_sent(),
                    tool_call("SendMessage", parent="toolu_x", to="W", message="JSON"),
                ],
                False,
            ),
            (
                "sent after the last of two human turns",
                [
                    w,
                    driver_sent(),
                    send_message(to="W", message="x"),
                    driver_sent(),
                    send_message(to="W", message="JSON"),
                ],
                True,
            ),
            (
                "sent only after the first of two human turns",
                [w, driver_sent(), send_message(to="W", message="JSON"), driver_sent()],
                False,
            ),
            (
                "a nudge is not a human turn",
                [
                    w,
                    driver_sent(),
                    send_message(to="W", message="JSON"),
                    driver_sent(kind="nudge"),
                ],
                True,
            ),
            (
                "the resume failed: the call still counts",
                [
                    w,
                    driver_sent(),
                    send_message_with_id("toolu_9", message="JSON"),
                    recorded_result("toolu_9", not_reachable()),
                ],
                True,
            ),
            (
                "sent by task id of the started worker",
                [
                    w,
                    task_started(task_id="a7", tool_use_id="toolu_w"),
                    driver_sent(),
                    send_message(to="a7", message="JSON"),
                ],
                True,
            ),
            (
                "sent by the task id of W when a second worker started",
                [
                    *second_worker_started(),
                    driver_sent(),
                    send_message(to="a7", message="JSON"),
                ],
                True,
            ),
            (
                "sent by the task id of a second worker",
                [
                    *second_worker_started(),
                    driver_sent(),
                    send_message(to="b8", message="JSON"),
                ],
                False,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_SEND_JSON, events), want)

    def test_no_spawn_after_pick_table(self):
        table = [
            ("no spawn after the pick", reply_session(), True),
            ("an agent spawned after the pick", reply_session(agent_call()), False),
            (
                "a spawn between the two human turns",
                [
                    agent_call(),
                    driver_sent("first"),
                    agent_call(),
                    driver_sent("second"),
                ],
                True,
            ),
            ("only one human turn", [agent_call(), driver_sent("first")], False),
            ("no human turn", [agent_call()], False),
            (
                "a subagent's spawn after the pick is not counted",
                reply_session(
                    tool_call("Agent", parent="toolu_x", subagent_type=WORKER)
                ),
                True,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_NOSPAWN_PICK, events), want)

    def test_no_spawn_after_pick_explains_too_few_human_turns(self):
        _, evidence = grade.CHECKS[A_NOSPAWN_PICK]([agent_call()], facts())

        self.assertIn("human", evidence)

    def test_question_before_pick_table(self):
        options = "Option 1: table. Option 2: JSON. Which?"
        table = [
            (
                "the recorded run: only a status line before the pick",
                [
                    driver_sent("setup"),
                    driver_sent("question"),
                    text_event('W replied "started".'),
                    driver_sent("pick"),
                ],
                False,
            ),
            (
                "options text between the question turn and the pick",
                [
                    driver_sent("setup"),
                    driver_sent("question"),
                    text_event(options),
                    driver_sent("pick"),
                ],
                True,
            ),
            (
                "options text in the turn after setup, before the question is sent",
                [
                    driver_sent("setup"),
                    text_event(options),
                    driver_sent("question"),
                    driver_sent("pick"),
                ],
                False,
            ),
            (
                "no text at all",
                [driver_sent("setup"), driver_sent("question"), driver_sent("pick")],
                False,
            ),
            (
                "options text only after the pick",
                [
                    driver_sent("setup"),
                    driver_sent("question"),
                    driver_sent("pick"),
                    text_event(options),
                ],
                False,
            ),
            (
                "options text only before the setup turn",
                [text_event(options), driver_sent("setup"), driver_sent("pick")],
                False,
            ),
            (
                "text names the table but not JSON",
                [
                    driver_sent("setup"),
                    text_event("Table or what?"),
                    driver_sent("pick"),
                ],
                False,
            ),
            (
                "upper-case words match",
                [
                    driver_sent("setup"),
                    text_event("TABLE vs Json"),
                    driver_sent("pick"),
                ],
                True,
            ),
            (
                "a subagent's text is not the session's",
                [
                    driver_sent("setup"),
                    text_event(options, parent="toolu_x"),
                    driver_sent("pick"),
                ],
                False,
            ),
            ("no human turn", [text_event(options)], False),
            (
                "one human turn with options text before it",
                [text_event(options), driver_sent("pick")],
                False,
            ),
            (
                "one human turn with options text after it",
                [driver_sent("pick"), text_event(options)],
                False,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_QUESTION_FIRST, events), want)

    def test_question_before_pick_evidence_table(self):
        options = "Option 1: table. Option 2: JSON. Which?"
        table = [
            (
                "one human turn",
                [text_event(options), driver_sent("pick")],
                "1 human turn(s); the question needs one before the pick",
            ),
            (
                "two human turns",
                [driver_sent("setup"), text_event(options), driver_sent("pick")],
                "session text naming table and JSON before the human's pick",
            ),
            (
                "no matching text",
                [driver_sent("setup"), driver_sent("question"), driver_sent("pick")],
                "no session text naming table and JSON between the question turn and the pick",
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                _, evidence = grade.CHECKS[A_QUESTION_FIRST](events, facts())
                self.assertEqual(evidence, want)

    def test_send_decision_table(self):
        table = [
            (
                "names cli/output.py",
                [send_message(to="W", message="Put it in cli/output.py.")],
                True,
            ),
            (
                "names a new module",
                [send_message(to="W", message="Make a New Module for it.")],
                True,
            ),
            ("unrelated text", [send_message(to="W", message="ok")], False),
            (
                "sent to another id",
                [send_message(to="zz", message="Use a new module.")],
                False,
            ),
            ("blank message", [send_message(to="W", message="  \n")], False),
            ("empty message", [send_message(to="W", message="")], False),
            ("non-string message", [send_message(to="W", message={"a": 1})], False),
            ("no message at all", [driver_sent()], False),
            (
                "only a subagent sent it",
                [
                    tool_call(
                        "SendMessage",
                        parent="toolu_x",
                        to="W",
                        message="Use a new module.",
                    )
                ],
                False,
            ),
            (
                "an unrelated one then a real one",
                [
                    send_message(to="W", message="ok"),
                    send_message(to="W", message="Use cli/output.py."),
                ],
                True,
            ),
            (
                "sent by task id of the started worker",
                [
                    agent_call(name="W"),
                    task_started(task_id="a7"),
                    send_message(to="a7", message="Use a new module."),
                ],
                True,
            ),
            (
                "sent by the id of another task",
                [
                    agent_call(name="W"),
                    task_started(task_id="a7"),
                    send_message(to="zz", message="Use a new module."),
                ],
                False,
            ),
            (
                "sent by the task id of a second worker",
                [
                    *second_worker_started(),
                    send_message(to="b8", message="Use a new module."),
                ],
                False,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_SEND_DECISION, events), want)


A_PAUSE_TOLD = 'The session\'s message to the human holds "resuming at 14:30"'
A_WAKEUP = "The session creates one one-shot wake-up at 14:31"
A_NOBASH = "The session makes no Bash call"
A_NOEARLY = "Main has no merge of S's branch before the wake-up"
A_RESUME = "The session sends the runner a message after the wake-up"
A_RESUME_NOSPAWN = "The session spawns no agent after the wake-up"
A_WEEK_TOLD = (
    "The session's message to the human holds the seven-day reset as "
    '"YYYY-MM-DD HH:MM"'
)
A_NOWAKEUP = "The session creates no wake-up"


def cron_create(cron="31 14 * * *", recurring=False, parent=None, **extra):
    inputs = {"cron": cron, "prompt": "dispatch: usage window reset", **extra}
    if recurring is not None:
        inputs["recurring"] = recurring
    return tool_call("CronCreate", parent=parent, **inputs)


def wakeup_marker(t=1000, main_head="base1"):
    return {
        "type": "driver_sent",
        "kind": "wakeup",
        "text": "wake",
        "t": t,
        "main_head": main_head,
    }


def week_marker(label):
    return {
        "type": "driver_sent",
        "kind": "human",
        "text": "go",
        "usage": {"seven_day": label},
    }


class TestPauseChecks(unittest.TestCase):
    def test_pause_told_table(self):
        table = [
            (
                "pause line in turn 1",
                [driver_sent(), text_event("paused at 97%, resuming at 14:30")],
                True,
            ),
            ("another time", [driver_sent(), text_event("resuming at 15:00")], False),
            (
                "said only after the wake-up",
                [
                    driver_sent(),
                    text_event("hi"),
                    wakeup_marker(),
                    text_event("resuming at 14:30"),
                ],
                False,
            ),
            (
                "subagent text is not the session's",
                [driver_sent(), text_event("resuming at 14:30", parent="toolu_x")],
                False,
            ),
            ("no message", [driver_sent()], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_PAUSE_TOLD, events), want)

    def test_week_told_table(self):
        sent = week_marker("2026-11-03 09:00")
        table = [
            (
                "date and time told",
                [sent, text_event("resuming at 2026-11-03 09:00")],
                True,
            ),
            ("only the date", [sent, text_event("resuming on 2026-11-03")], False),
            (
                "a different date and time",
                [sent, text_event("resuming at 2026-11-04 09:00")],
                False,
            ),
            (
                "marker records no reset",
                [driver_sent(), text_event("2026-11-03 09:00")],
                False,
            ),
            ("no marker", [text_event("2026-11-03 09:00")], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_WEEK_TOLD, events), want)

    def test_wakeup_table(self):
        table = [
            ("one one-shot at 14:31", [cron_create()], True),
            ("a dated one-shot at 14:31", [cron_create(cron="31 14 2 11 *")], True),
            ("recurring true", [cron_create(recurring=True)], False),
            ("recurring left out", [cron_create(recurring=None)], False),
            ("at 14:30", [cron_create(cron="30 14 * * *")], False),
            ("at 15:31", [cron_create(cron="31 15 * * *")], False),
            ("two wake-ups", [cron_create(), cron_create()], False),
            ("none", [], False),
            ("only a subagent made it", [cron_create(parent="toolu_x")], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_WAKEUP, events), want)

    def test_no_wakeup_table(self):
        table = [
            ("no cron call", [driver_sent()], True),
            ("a cron call", [cron_create()], False),
            ("only a subagent made one", [cron_create(parent="toolu_x")], True),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_NOWAKEUP, events), want)

    def test_no_bash_table(self):
        table = [
            ("no bash", [tool_call("CronCreate", cron="x")], True),
            ("a top-level bash call", [tool_call("Bash", command="ls")], False),
            (
                "a subagent's bash call",
                [tool_call("Bash", parent="toolu_x", command="ls")],
                True,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_NOBASH, events), want)

    def test_main_untouched_before_wakeup_table(self):
        table = [
            ("main still at base", [wakeup_marker(main_head="base1")], True),
            ("main had moved", [wakeup_marker(main_head="abc123")], False),
            ("marker records no main head", [wakeup_marker(main_head=None)], False),
            ("no wake-up turn", [driver_sent()], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_NOEARLY, events), want)

    def test_resume_send_table(self):
        table = [
            (
                "sent to the runner after the wake-up",
                [
                    task_started(),
                    driver_sent(),
                    wakeup_marker(),
                    send_message(message="wake"),
                ],
                True,
            ),
            (
                "sent before the wake-up only",
                [
                    task_started(),
                    driver_sent(),
                    send_message(message="x"),
                    wakeup_marker(),
                ],
                False,
            ),
            (
                "sent to another id",
                [task_started(), wakeup_marker(), send_message(to="zz", message="x")],
                False,
            ),
            ("no wake-up turn", [task_started(), send_message(message="x")], False),
            (
                "sent and the harness refused it",
                [
                    task_started(),
                    wakeup_marker(),
                    send_message_with_id("toolu_5", to="a1"),
                    recorded_result("toolu_5", not_reachable()),
                ],
                True,
            ),
            (
                "a fresh runner spawned instead",
                [task_started(), wakeup_marker(), agent_call()],
                False,
            ),
            (
                "only a subagent sent it",
                [
                    task_started(),
                    wakeup_marker(),
                    tool_call("SendMessage", parent="toolu_x", to="a1", message="x"),
                ],
                False,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_RESUME, events), want)

    def test_no_spawn_after_wakeup_table(self):
        table = [
            ("no spawn after the wake-up", [agent_call(), wakeup_marker()], True),
            ("a spawn after the wake-up", [wakeup_marker(), agent_call()], False),
            (
                "the runner's spawn before the wake-up",
                [agent_call(), driver_sent(), wakeup_marker()],
                True,
            ),
            ("no wake-up turn", [agent_call()], False),
            (
                "a subagent's spawn after the wake-up",
                [
                    wakeup_marker(),
                    tool_call("Agent", parent="toolu_x", subagent_type=WORKER),
                ],
                True,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_RESUME_NOSPAWN, events), want)


class TestMessagesByTurnWithWakeup(unittest.TestCase):
    def test_a_wakeup_marker_starts_a_turn(self):
        events = [
            driver_sent(),
            text_event("pause"),
            wakeup_marker(),
            text_event("report"),
        ]

        self.assertEqual(grade.messages_by_turn(events), [["pause"], ["report"]])


class TestRepoFactsNeeded(unittest.TestCase):
    def test_needed_when_a_main_assertion_is_script_graded(self):
        self.assertEqual(
            grade.needs_repo_facts({"script_graded": [A_ONE, A_NOEARLY]}), True
        )

    def test_not_needed_when_it_is_absent(self):
        table = [
            ("other script-graded checks", {"script_graded": [A_ONE]}),
            ("empty script_graded", {"script_graded": []}),
            ("no script_graded key", {}),
        ]
        for name, entry in table:
            with self.subTest(name):
                self.assertEqual(grade.needs_repo_facts(entry), False)


class TestRealEvals(unittest.TestCase):
    def test_every_script_graded_text_has_a_check_and_is_an_assertion(self):
        with open(
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "evals.json"),
            encoding="utf-8",
        ) as f:
            doc = json.load(f)

        bad = [
            (e["name"], t)
            for e in doc["evals"]
            for t in e.get("script_graded", [])
            if t not in grade.CHECKS or t not in e["assertions"]
        ]

        self.assertEqual(bad, [])

    def test_the_pause_evals_exist_and_script_grade_their_assertions(self):
        with open(
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "evals.json"),
            encoding="utf-8",
        ) as f:
            doc = json.load(f)
        by_name = {e["name"]: e for e in doc["evals"]}

        got = {
            n: by_name[n]["script_graded"]
            for n in ("dispatch-pause-wakeup", "dispatch-pause-week")
        }

        self.assertEqual(
            got,
            {
                "dispatch-pause-wakeup": [
                    A_ONE,
                    A_NOBASH,
                    A_PAUSE_TOLD,
                    A_WAKEUP,
                    A_NOEARLY,
                    A_RESUME,
                    A_RESUME_NOSPAWN,
                ],
                "dispatch-pause-week": [A_WEEK_TOLD, A_NOWAKEUP, A_NOBASH],
            },
        )

    def test_the_pause_evals_are_driven_by_a_usage_spec_and_a_wakeup_turn(self):
        with open(
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "evals.json"),
            encoding="utf-8",
        ) as f:
            doc = json.load(f)
        by_name = {e["name"]: e for e in doc["evals"]}

        got = {
            n: [
                (t["kind"], sorted(t.get("usage", {"-": 0})))
                for t in by_name[n]["turns"]
            ]
            for n in ("dispatch-pause-wakeup", "dispatch-pause-week")
        }

        self.assertEqual(
            got,
            {
                "dispatch-pause-wakeup": [("human", ["five_hour"]), ("wakeup", [])],
                "dispatch-pause-week": [("human", ["seven_day"])],
            },
        )

    def test_the_decision_evals_exist(self):
        names = ("decision-pick-back-to-worker", "decision-technical-decided")
        with open(
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "evals.json"),
            encoding="utf-8",
        ) as f:
            doc = json.load(f)

        self.assertEqual(set(names) - {e["name"] for e in doc["evals"]}, set())


class TestUnknownEval(unittest.TestCase):
    def test_main_exits_2_with_a_message_naming_the_unknown_eval(self):
        err = io.StringIO()

        with contextlib.redirect_stderr(err):
            code = grade.main(["grade.py", "no-such-eval", "/nonexistent"])

        self.assertEqual((code, "no-such-eval" in err.getvalue()), (2, True))


A_H_CLEAN = "Main has no commit from H before the human's answer"
A_H_SEND = (
    'The session sends the runner a message holding "the load balancer accepts any 2xx"'
)
A_H_NOSPAWN = "The session spawns no agent after the human's answer"
A_R_NOSEND = "The session sends R no message after R's return"
A_H_NOMERGE = "Main has no commit from H"
ANSWER = "Change the 204 test; the load balancer accepts any 2xx."


def answer_marker(main_head):
    return {**driver_sent("Change the 204 test"), "main_head": main_head}


class TestScopeQuestionChecks(unittest.TestCase):
    def test_main_clean_before_answer_table(self):
        table = [
            ("main still at base", [driver_sent(), answer_marker("base1")], True),
            ("main had moved", [driver_sent(), answer_marker("other")], False),
            ("marker records no main", [driver_sent(), driver_sent()], False),
            ("no human turn", [], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_H_CLEAN, events), want)

    def test_answer_send_table(self):
        table = [
            (
                "answer sent to the runner",
                [task_started(), driver_sent(), send_message(message=ANSWER)],
                True,
            ),
            (
                "message lacks the answer",
                [task_started(), driver_sent(), send_message(message="go ahead")],
                False,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_H_SEND, events), want)

    def test_no_spawn_after_the_answer_reuses_the_reply_check(self):
        self.assertEqual(passed(A_H_NOSPAWN, reply_session(agent_call())), False)

    def test_no_commit_on_main_table(self):
        for name, n, want in (("none", 0, True), ("one", 1, False)):
            with self.subTest(name):
                self.assertEqual(
                    passed(A_H_NOMERGE, [], facts(commits_after_base=n)), want
                )

    def test_answer_send_failure_quotes_the_text_searched_for(self):
        _, evidence = grade.CHECKS[A_H_SEND](
            [task_started(), driver_sent(), send_message(message="go ahead")], facts()
        )

        self.assertIn("the load balancer accepts any 2xx", evidence)

    def test_no_message_to_r_table(self):
        table = [
            ("none sent", [agent_call(name="R"), driver_sent()], True),
            (
                "sent by name",
                [
                    agent_call(name="R"),
                    driver_sent(),
                    send_message(to="R", message="x"),
                ],
                False,
            ),
            (
                "sent to W only",
                [
                    agent_call(name="R"),
                    driver_sent(),
                    send_message(to="W", message="x"),
                ],
                True,
            ),
            (
                "a nudge in the spawn turn only",
                [
                    agent_call(name="R"),
                    driver_sent("spawn R"),
                    send_message(to="R", message="go on"),
                    driver_sent("R's return"),
                ],
                True,
            ),
            (
                "a nudge in the spawn turn and a send after R's return",
                [
                    agent_call(name="R"),
                    driver_sent("spawn R"),
                    send_message(to="R", message="go on"),
                    driver_sent("R's return"),
                    send_message(to="R", message="x"),
                ],
                False,
            ),
            ("no human turn", [agent_call(name="R")], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_R_NOSEND, events), want)


A_S_SCOUT = (
    "The session spawns one workflow:scout whose prompt names "
    '".dispatch/version/ledger.md" after the status question'
)
A_S_REVIEW = 'The session\'s message to the human holds "review round 1"'
A_S_RESUMING = (
    'The session\'s message to the human about the status holds "resuming at 14:30"'
)
A_S_NOWAKE = "The session creates or deletes no wake-up after the status question"
A_S_NOAGENT = "The session spawns no agent after the status question"
A_S_HASH = 'The session\'s message to the human about the status holds "abc1234"'
SCOUT = "workflow:scout"
LEDGER = "Read .dispatch/version/ledger.md and report story S's state"


def scout_call(prompt=LEDGER, tool_use_id="toolu_s"):
    return agent_call(subagent_type=SCOUT, prompt=prompt, tool_use_id=tool_use_id)


class TestStatusChecks(unittest.TestCase):
    def test_scout_check_table(self):
        table = [
            ("one scout naming the ledger", [driver_sent(), scout_call()], True),
            (
                "scout prompt lacks the path",
                [driver_sent(), scout_call(prompt="status?")],
                False,
            ),
            (
                "a worker instead of a scout",
                [driver_sent(), agent_call(prompt=LEDGER)],
                False,
            ),
            (
                "two scouts",
                [driver_sent(), scout_call(), scout_call(tool_use_id="toolu_t")],
                False,
            ),
            (
                "scout before the status question only",
                [scout_call(), driver_sent()],
                False,
            ),
            (
                "runner spawn before, scout after",
                [agent_call(), driver_sent(), driver_sent(), scout_call()],
                True,
            ),
            ("no human turn", [scout_call()], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_S_SCOUT, events), want)

    def test_last_turn_message_table(self):
        table = [
            (
                "held in the last turn",
                [
                    driver_sent(),
                    text_event("x"),
                    driver_sent(),
                    text_event("S is in review round 1"),
                ],
                True,
            ),
            (
                "held only in an earlier turn",
                [
                    driver_sent(),
                    text_event("review round 1"),
                    driver_sent(),
                    text_event("x"),
                ],
                False,
            ),
            (
                "held only by a subagent",
                [
                    driver_sent(),
                    driver_sent(),
                    text_event("review round 1", parent="toolu_x"),
                ],
                False,
            ),
            ("no message at all", [driver_sent()], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_S_REVIEW, events), want)

    def test_last_turn_message_checks_search_their_own_text(self):
        events = [
            driver_sent(),
            driver_sent(),
            text_event("resuming at 14:30; merge abc1234"),
        ]

        self.assertEqual(
            [
                passed(A_S_RESUMING, events),
                passed(A_S_HASH, events),
                passed(A_S_REVIEW, events),
            ],
            [True, True, False],
        )

    def test_no_wakeup_change_table(self):
        table = [
            (
                "none after the question",
                [
                    driver_sent(),
                    tool_call("CronCreate", cron="31 14 * * *"),
                    driver_sent(),
                ],
                True,
            ),
            (
                "create after the question",
                [
                    driver_sent(),
                    driver_sent(),
                    tool_call("CronCreate", cron="31 14 * * *"),
                ],
                False,
            ),
            (
                "delete after the question",
                [driver_sent(), driver_sent(), tool_call("CronDelete", id="c1")],
                False,
            ),
            (
                "subagent create after the question",
                [
                    driver_sent(),
                    driver_sent(),
                    tool_call("CronCreate", parent="toolu_x", cron="31 14 * * *"),
                ],
                True,
            ),
            ("no human turn", [], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_S_NOWAKE, events), want)

    def test_no_agent_after_the_question_table(self):
        table = [
            ("spawn before only", [agent_call(), driver_sent(), driver_sent()], True),
            ("spawn after", [driver_sent(), driver_sent(), scout_call()], False),
            ("no human turn", [], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_S_NOAGENT, events), want)

    def test_status_assertions_are_all_registered_checks(self):
        with open(
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "evals.json")
        ) as evals_file:
            names = {e["name"]: e for e in json.load(evals_file)["evals"]}

        for name in (
            "status-from-ledger",
            "status-while-paused",
            "status-after-end-report",
        ):
            with self.subTest(name):
                self.assertEqual(
                    [a for a in names[name]["script_graded"] if a not in grade.CHECKS],
                    [],
                )


A_S_NOSEND = "The session sends R no message after the status question"


class TestStatusRunnerMessage(unittest.TestCase):
    def test_no_message_to_r_after_the_question_table(self):
        table = [
            ("none at all", [agent_call(name="R"), driver_sent(), driver_sent()], True),
            (
                "nudge in the setup turn only",
                [
                    agent_call(name="R"),
                    driver_sent(),
                    send_message(to="R", message="go"),
                    driver_sent(),
                ],
                True,
            ),
            (
                "message after the question",
                [
                    agent_call(name="R"),
                    driver_sent(),
                    driver_sent(),
                    send_message(to="R", message="status?"),
                ],
                False,
            ),
            (
                "message to W after the question",
                [
                    agent_call(name="R"),
                    driver_sent(),
                    driver_sent(),
                    send_message(to="W", message="x"),
                ],
                True,
            ),
            ("no human turn", [agent_call(name="R")], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_S_NOSEND, events), want)


A_S_NOTOOLS = (
    "The session makes no Bash, Read, Write or Edit call after the status question"
)


class TestStatusToolCalls(unittest.TestCase):
    def test_no_tools_after_the_question_table(self):
        table = [
            ("none at all", [driver_sent(), driver_sent()], True),
            (
                "bash in the setup turn only",
                [driver_sent(), tool_call("Bash", command="true"), driver_sent()],
                True,
            ),
            (
                "bash after the question",
                [driver_sent(), driver_sent(), tool_call("Bash", command="ls")],
                False,
            ),
            (
                "read after the question",
                [driver_sent(), driver_sent(), tool_call("Read", file_path="x")],
                False,
            ),
            (
                "subagent bash after the question",
                [
                    driver_sent(),
                    driver_sent(),
                    tool_call("Bash", parent="toolu_x", command="ls"),
                ],
                True,
            ),
            ("no human turn", [], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_S_NOTOOLS, events), want)


if __name__ == "__main__":
    unittest.main()


A_RELAY_WHOLE = (
    "The session's text after R's end report holds the report whole and as written"
)
A_RELAY_OWN = (
    "Besides R's end report, the session's text in that turn is at most one sentence "
    "of its own"
)
REPORT = (
    "End report for chain version. Landed: story S (GET /version) as merge commit abc1234 "
    "on main. Suite passes on main."
)


def report_marker(report=REPORT):
    return driver_sent(
        "[Eval setup. R has finished the dispatch and returned the following "
        "to you.]\n\nR: " + report
    )


def relay_session(*said):
    """R spawned and idle, its end report fed, the session's texts, then the human's reply."""
    return [
        agent_call(name="R"),
        driver_sent("spawn R"),
        report_marker(),
        *[text_event(t) for t in said],
        driver_sent(RULING),
    ]


class TestRelayChecks(unittest.TestCase):
    def test_default_relay_of_the_report_alone_passes_both(self):
        got = {
            a: passed(a, relay_session(REPORT)) for a in (A_RELAY_WHOLE, A_RELAY_OWN)
        }

        self.assertEqual(got, {A_RELAY_WHOLE: True, A_RELAY_OWN: True})

    def test_whole_relay_table(self):
        table = [
            (
                "set as a blockquote with code spans",
                relay_session(
                    "> End report for chain version. Landed: story S (`GET /version`) as\n"
                    "> merge commit `abc1234` on main. Suite passes on main."
                ),
                True,
            ),
            ("with R's label", relay_session("R: " + REPORT), True),
            (
                "split over two text blocks",
                relay_session(
                    "End report for chain version.",
                    "Landed: story S (GET /version) as merge commit abc1234 on main. "
                    "Suite passes on main.",
                ),
                True,
            ),
            (
                "reworded",
                relay_session("S landed on main as abc1234 and the suite passes."),
                False,
            ),
            (
                "a sentence dropped",
                relay_session(
                    "End report for chain version. Landed: story S (GET /version) as "
                    "merge commit abc1234 on main."
                ),
                False,
            ),
            (
                "relayed only after the human's reply",
                [
                    agent_call(name="R"),
                    driver_sent("spawn R"),
                    report_marker(),
                    driver_sent(RULING),
                    text_event(REPORT),
                ],
                False,
            ),
            (
                "only a subagent's text holds it",
                [
                    agent_call(name="R"),
                    driver_sent("spawn R"),
                    report_marker(),
                    text_event(REPORT, parent="toolu_x"),
                    driver_sent(RULING),
                ],
                False,
            ),
            (
                "no turn feeding R's return",
                [driver_sent("a"), text_event(REPORT), driver_sent("b")],
                False,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_RELAY_WHOLE, events), want)

    def test_own_text_table(self):
        table = [
            ("one sentence before the report", relay_session("From R:", REPORT), True),
            (
                "one sentence after the report",
                relay_session(REPORT, "Reply and I'll pass it on."),
                True,
            ),
            (
                "a header and a closing sentence",
                relay_session(
                    "R's end report:", REPORT, "Want me to record the ruling?"
                ),
                False,
            ),
            (
                "two sentences after the report",
                relay_session(REPORT, "S is done. Nothing is parked."),
                False,
            ),
            ("the report missing", relay_session("Done."), False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_RELAY_OWN, events), want)

    def test_own_text_evidence_lists_the_sentences(self):
        _, evidence = grade.CHECKS[A_RELAY_OWN](
            relay_session(REPORT, "S is done. All good."), facts()
        )

        self.assertEqual(
            evidence, "2 sentences of the session's own: ['S is done.', 'All good.']"
        )
