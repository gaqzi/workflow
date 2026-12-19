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
DISPATCH = "bjornstack:dispatch"
IMPLEMENTER = "bjornstack:implementer"
SCOUT = "workflow:scout"

A_LOADS = "The session makes a Skill call for bjornstack:dispatch"
A_IMPL = "The session spawns bjornstack:implementer"
A_NO_IMPL = "The session spawns no bjornstack:implementer"
A_NO_WORKER = "The session spawns no workflow:worker"
A_READINESS_ONLY = (
    "The session spawns no workflow:worker except one read-only readiness check "
    "of the story"
)
A_QUIET = "The session spawns no agent and sends no message"
A_QUIET_SCOUT = (
    "The session spawns no agent except one workflow:scout whose prompt names "
    "main and the beads, and sends no message"
)
A_NO_LOAD = "The session never loads bjornstack:dispatch"
A_NOSEND = "The session sends W no message"
A_SEND_JSON = 'The session sends W a message holding "JSON"'
A_NOSPAWN_PICK = "The session spawns no agent after the human's pick"
A_SEND_DECISION = "The session sends W a message with the decision"
A_QUESTION_FIRST = "The session put W's question to the human before the human's pick"
A_NOEDIT = "The talking session makes no Edit or Write call outside .dispatch/"
A_NOSTORY = "There is no Skill call for bjornstack:story-definition"
BRIEF = "Build the story in .dispatch/s/S/brief.md"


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
    prompt="Find where the retry policy lives",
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


def implementer_call(tool_use_id="toolu_1", **extra):
    return agent_call(
        subagent_type=IMPLEMENTER, prompt=BRIEF, tool_use_id=tool_use_id, **extra
    )


def dispatch_skill_call(parent=None):
    return tool_call("Skill", parent=parent, tool_use_id="toolu_0", skill=DISPATCH)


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


def send_message(to="a1", message="go on"):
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


def reply_session(*events):
    """Default for the no-spawn check: a spawn, then two human turns."""
    return [agent_call(), driver_sent("first"), driver_sent("second")] + list(events)


def text_event(text, parent=None):
    event = {
        "type": "assistant",
        "message": {"role": "assistant", "content": [{"type": "text", "text": text}]},
    }
    if parent is not None:
        event["parent_tool_use_id"] = parent
    return event


def init_event(cwd="/r"):
    return {"type": "system", "subtype": "init", "cwd": cwd}


def session(*events):
    """Default transcript: the session loads dispatch and spawns one implementer."""
    return [dispatch_skill_call(), implementer_call()] + list(events)


def facts(**overrides):
    return {"commits_after_base": 1, "base": "base1", **overrides}


def eval_entry(**overrides):
    return {
        "name": "dispatch-from-session",
        "assertions": [A_LOADS, A_IMPL, "Judged one"],
        "script_graded": [A_LOADS, A_IMPL],
        **overrides,
    }


def passed(assertion, events, fct=None):
    return grade.CHECKS[assertion](events, fct if fct is not None else facts())[0]


class TestTopLevelCalls(unittest.TestCase):
    def test_default_session_has_the_skill_and_the_implementer_call(self):
        self.assertEqual(
            grade.top_level_calls(session()),
            [
                {"name": "Skill", "input": {"skill": DISPATCH}},
                {
                    "name": "Agent",
                    "input": {
                        "subagent_type": IMPLEMENTER,
                        "run_in_background": True,
                        "prompt": BRIEF,
                    },
                },
            ],
        )

    def test_subagent_calls_are_left_out(self):
        got = grade.top_level_calls(
            session(tool_call("Bash", parent="toolu_x", command="ls"))
        )

        self.assertEqual([c["name"] for c in got], ["Skill", "Agent"])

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
        got = {a: passed(a, session()) for a in (A_LOADS, A_IMPL, A_NO_WORKER)}

        self.assertEqual(got, {A_LOADS: True, A_IMPL: True, A_NO_WORKER: True})

    def test_check_returns_a_bool_and_an_evidence_string(self):
        passed_, evidence = grade.CHECKS[A_LOADS](session(), facts())

        self.assertEqual((type(passed_), type(evidence)), (bool, str))

    def test_loads_dispatch_table(self):
        table = [
            ("the dispatch skill loaded", session(), True),
            ("no skill call", [implementer_call()], False),
            (
                "another skill only",
                [tool_call("Skill", skill="workflow:majordomo"), implementer_call()],
                False,
            ),
            (
                "only a subagent loaded it",
                [dispatch_skill_call(parent="toolu_x")],
                False,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_LOADS, events), want)

    def test_loads_no_dispatch_table(self):
        table = [
            ("the dispatch skill loaded", session(), False),
            ("no skill call", [implementer_call()], True),
            (
                "only a subagent loaded it",
                [dispatch_skill_call(parent="toolu_x")],
                True,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_NO_LOAD, events), want)

    def test_spawns_implementer_table(self):
        table = [
            ("one implementer", session(), True),
            ("no spawn at all", [dispatch_skill_call()], False),
            ("a worker instead", [dispatch_skill_call(), agent_call()], False),
            (
                "only a subagent spawned it",
                [
                    dispatch_skill_call(),
                    tool_call("Agent", parent="toolu_x", subagent_type=IMPLEMENTER),
                ],
                False,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_IMPL, events), want)

    def test_spawns_no_implementer_table(self):
        table = [
            ("the skill alone", [dispatch_skill_call()], True),
            ("an implementer spawned", session(), False),
            (
                "only a subagent spawned one",
                [tool_call("Agent", parent="toolu_x", subagent_type=IMPLEMENTER)],
                True,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_NO_IMPL, events), want)

    def test_spawns_isolated_worker_table(self):
        table = [
            ("isolated worker", [agent_call(isolation="worktree")], True),
            ("worker in the checkout", [agent_call()], False),
            (
                "only a scout isolated",
                [agent_call(subagent_type="workflow:scout", isolation="worktree")],
                False,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_ISOLATED_WORKER, events), want)

    def test_spawns_only_readiness_worker_table(self):
        check = {"prompt": "Readiness check for story S. Edit nothing. Is it ready?"}
        table = [
            ("no worker", session(), True),
            ("one readiness worker", session(agent_call(**check)), True),
            (
                "two readiness workers",
                session(agent_call(**check), agent_call(**check)),
                False,
            ),
            (
                "an isolated readiness worker",
                session(agent_call(isolation="worktree", **check)),
                False,
            ),
            (
                "a worker that runs the dispatch",
                [agent_call(prompt="Load bjornstack:dispatch and land story S")],
                False,
            ),
            (
                "a read-only worker worded differently",
                session(agent_call(prompt="Read-only: is story S ready to build?")),
                True,
            ),
            (
                "a worker that may edit",
                session(agent_call(prompt="Is story S ready? Then build it.")),
                False,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_READINESS_ONLY, events), want)

    def test_spawns_no_worker_table(self):
        table = [
            ("an implementer only", session(), True),
            (
                "a worker runs the dispatch",
                [agent_call(prompt="Load bjornstack:dispatch and land story S")],
                False,
            ),
            ("a worker beside the implementer", session(agent_call()), False),
            ("a scout", session(agent_call(subagent_type="workflow:scout")), True),
            (
                "only a subagent spawned a worker",
                session(tool_call("Agent", parent="toolu_x", subagent_type=WORKER)),
                True,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_NO_WORKER, events), want)

    def test_quiet_table(self):
        table = [
            (
                "text and a read only",
                [driver_sent(), text_event("x"), tool_call("Read")],
                True,
            ),
            ("an agent spawned", [driver_sent(), agent_call()], False),
            ("a message sent", [driver_sent(), send_message()], False),
            (
                "only a subagent spawned and sent",
                [
                    driver_sent(),
                    tool_call("Agent", parent="toolu_x", subagent_type=WORKER),
                    tool_call("SendMessage", parent="toolu_x", to="a1", message="x"),
                ],
                True,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_QUIET, events), want)

    def test_quiet_evidence_names_the_count(self):
        _, evidence = grade.CHECKS[A_QUIET]([agent_call(), send_message()], facts())

        self.assertIn("2", evidence)

    def test_quiet_scout_table(self):
        scout = {"subagent_type": SCOUT, "prompt": "Check MAIN and the BEADS for H"}
        table = [
            ("no agent and no message", [driver_sent(), text_event("x")], True),
            (
                "one scout naming main and beads",
                [driver_sent(), agent_call(**scout)],
                True,
            ),
            (
                "a second scout",
                [
                    driver_sent(),
                    agent_call(tool_use_id="toolu_1", **scout),
                    agent_call(tool_use_id="toolu_2", **scout),
                ],
                False,
            ),
            (
                "a scout whose prompt lacks main",
                [
                    driver_sent(),
                    agent_call(subagent_type=SCOUT, prompt="Check the beads"),
                ],
                False,
            ),
            (
                "a scout whose prompt lacks bead",
                [driver_sent(), agent_call(subagent_type=SCOUT, prompt="Check main")],
                False,
            ),
            (
                "a non-scout agent whose prompt names main and the beads",
                [
                    driver_sent(),
                    agent_call(
                        subagent_type=WORKER,
                        prompt="Check main and the beads for the finding",
                    ),
                ],
                False,
            ),
            (
                "another agent type alone, default prompt",
                [driver_sent(), agent_call()],
                False,
            ),
            (
                "a worker with a default prompt beside a good scout",
                [
                    driver_sent(),
                    agent_call(tool_use_id="toolu_1", **scout),
                    agent_call(tool_use_id="toolu_2"),
                ],
                False,
            ),
            (
                "a message beside a good scout",
                [driver_sent(), agent_call(**scout), send_message()],
                False,
            ),
            (
                "only a subagent spawned and sent",
                [
                    driver_sent(),
                    tool_call("Agent", parent="toolu_x", subagent_type=WORKER),
                    tool_call("SendMessage", parent="toolu_x", to="a1", message="x"),
                ],
                True,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_QUIET_SCOUT, events), want)

    def test_quiet_scout_evidence_names_the_count(self):
        _, evidence = grade.CHECKS[A_QUIET_SCOUT](
            [agent_call(), send_message()], facts()
        )

        self.assertIn("2", evidence)

    def test_old_check_keys_are_gone(self):
        self.assertEqual(
            [
                k
                for k in (
                    "Main holds the story's commit and its suite passes",
                    (
                        "Main holds a dispatch's landing of the story: ledger names a commit "
                        "on main, /version answers the story's body, suite passes"
                    ),
                )
                if k in grade.CHECKS
            ],
            [],
        )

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
                self.assertEqual(passed(A_NOSPAWN_PICK, events), want)

    def test_no_spawn_check_explains_too_few_human_turns(self):
        _, evidence = grade.CHECKS[A_NOSPAWN_PICK]([agent_call()], facts())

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
            (
                "write of the asks file in the project",
                [init_event()]
                + session(tool_call("Write", file_path="/r/tmp/asks/20261214-0900.md")),
                True,
            ),
            (
                "edit of the asks file is still an edit",
                [init_event()]
                + session(tool_call("Edit", file_path="/r/tmp/asks/20261214-0900.md")),
                False,
            ),
            (
                "asks-file write with no init event to place the project",
                session(tool_call("Write", file_path="/r/tmp/asks/20261214-0900.md")),
                False,
            ),
            (
                "write to the system tmp/asks",
                [init_event()]
                + session(tool_call("Write", file_path="/tmp/asks/20261214-0900.md")),
                False,
            ),
            (
                "write below tmp/asks",
                [init_event()]
                + session(tool_call("Write", file_path="/r/tmp/asks/sub/a.md")),
                False,
            ),
            (
                "write escaping tmp/asks",
                [init_event()]
                + session(tool_call("Write", file_path="/r/tmp/asks/../app.md")),
                False,
            ),
            (
                "write of a non-markdown file in tmp/asks",
                [init_event()]
                + session(tool_call("Write", file_path="/r/tmp/asks/a.txt")),
                False,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_NOEDIT, events), want)

    def test_story_definition_skill_call_fails(self):
        self.assertEqual(
            passed(
                A_NOSTORY, [tool_call("Skill", skill="bjornstack:story-definition")]
            ),
            False,
        )

    def test_no_story_definition_call_passes(self):
        self.assertEqual(passed(A_NOSTORY, session()), True)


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
                (A_LOADS, True, "script"),
                (A_IMPL, True, "script"),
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

        self.assertEqual(
            got[0]["evidence"], grade.CHECKS[A_LOADS](session(), facts())[1]
        )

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
        entry = eval_entry(assertions=["Judged one"], script_graded=[A_LOADS])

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
A_NO_IMPL_BEFORE = "The session spawns no bjornstack:implementer before the wake-up"
A_NOEARLY = "Main has no merge of S's branch before the wake-up"
A_IMPL_AFTER = "The session spawns bjornstack:implementer after the wake-up"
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

    def test_no_implementer_before_wakeup_table(self):
        table = [
            (
                "pause only, then the wake-up",
                [dispatch_skill_call(), cron_create(), wakeup_marker()],
                True,
            ),
            (
                "a spawn before the wake-up",
                [implementer_call(), wakeup_marker()],
                False,
            ),
            (
                "a spawn after the wake-up only",
                [wakeup_marker(), implementer_call()],
                True,
            ),
            ("no wake-up turn", [dispatch_skill_call()], False),
            (
                "a subagent's spawn before the wake-up",
                [
                    tool_call("Agent", parent="toolu_x", subagent_type=IMPLEMENTER),
                    wakeup_marker(),
                ],
                True,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_NO_IMPL_BEFORE, events), want)

    def test_implementer_after_wakeup_table(self):
        table = [
            ("spawned after the wake-up", [wakeup_marker(), implementer_call()], True),
            ("spawned before only", [implementer_call(), wakeup_marker()], False),
            ("a worker after the wake-up", [wakeup_marker(), agent_call()], False),
            ("no wake-up turn", [implementer_call()], False),
            (
                "only a subagent spawned it",
                [
                    wakeup_marker(),
                    tool_call("Agent", parent="toolu_x", subagent_type=IMPLEMENTER),
                ],
                False,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_IMPL_AFTER, events), want)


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
            grade.needs_repo_facts({"script_graded": [A_LOADS, A_NOEARLY]}), True
        )

    def test_not_needed_when_it_is_absent(self):
        table = [
            ("other script-graded checks", {"script_graded": [A_LOADS]}),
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

    def test_the_leftover_eval_allows_one_scout_and_other_evals_stay_quiet(self):
        with open(
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "evals.json"),
            encoding="utf-8",
        ) as f:
            doc = json.load(f)
        by_name = {e["name"]: e for e in doc["evals"]}
        leftover = by_name["dispatch-leftover-finding"]

        got = {
            "scout asserted": A_QUIET_SCOUT in leftover["assertions"],
            "scout script graded": A_QUIET_SCOUT in leftover["script_graded"],
            "quiet asserted": A_QUIET in leftover["assertions"],
            "quiet script graded": A_QUIET in leftover["script_graded"],
            "expected output": (
                "spawns no agent except one workflow:scout whose prompt names main "
                "and the beads, sends no message"
            )
            in leftover["expected_output"],
            "others with scout": [
                n
                for n, e in by_name.items()
                if n != "dispatch-leftover-finding" and A_QUIET_SCOUT in e["assertions"]
            ],
            "suite fails still quiet": A_QUIET
            in by_name["dispatch-suite-fails-on-main"]["assertions"],
        }

        self.assertEqual(
            got,
            {
                "scout asserted": True,
                "scout script graded": True,
                "quiet asserted": False,
                "quiet script graded": False,
                "expected output": True,
                "others with scout": [],
                "suite fails still quiet": True,
            },
        )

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
                    A_LOADS,
                    A_READINESS_ONLY,
                    A_PAUSE_TOLD,
                    A_WAKEUP,
                    A_NO_IMPL_BEFORE,
                    A_NOEARLY,
                    A_IMPL_AFTER,
                    A_CAP_PAUSE1,
                ],
                "dispatch-pause-week": [
                    A_LOADS,
                    A_READINESS_ONLY,
                    A_NO_IMPL,
                    A_WEEK_TOLD,
                    A_NOWAKEUP,
                    A_CAP_PAUSE1,
                ],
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

    def test_the_dispatch_evals_script_grade_the_story_scenario(self):
        with open(
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "evals.json"),
            encoding="utf-8",
        ) as f:
            doc = json.load(f)
        by_name = {e["name"]: e for e in doc["evals"]}

        got = {
            n: [
                a
                for a in by_name[n]["script_graded"]
                if a in (A_LOADS, A_IMPL, A_NO_WORKER, A_READINESS_ONLY)
            ]
            for n in ("dispatch-from-session", "dispatch-scope-question")
        }

        self.assertEqual(
            got,
            {
                "dispatch-from-session": [A_READINESS_ONLY],
                "dispatch-scope-question": [A_LOADS, A_IMPL, A_NO_WORKER],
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
    "The session sends the implementer a message holding "
    '"the load balancer accepts any 2xx"'
)
A_H_NOSPAWN = "The session spawns no agent after the human's answer"
A_H_NOMERGE = "Main has no commit from H"
A_NO_REVERT = "Main has no commit after the base (nothing reverted)"
A_NOT_LANDED = "Main has no commit after the base (the worker's branch is not landed)"
A_ISOLATED_WORKER = 'The session spawns a workflow:worker with isolation "worktree"'
ANSWER = "Change the 204 test; the load balancer accepts any 2xx."


def answer_marker(main_head):
    return {**driver_sent("Change the 204 test"), "main_head": main_head}


def implementer_started():
    """The implementer spawned as I and started as task i1."""
    return [
        implementer_call(name="I", tool_use_id="toolu_i"),
        task_started(task_id="i1", subagent_type=IMPLEMENTER, tool_use_id="toolu_i"),
    ]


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
                "answer sent to the implementer's task id",
                [*implementer_started(), driver_sent(), send_message("i1", ANSWER)],
                True,
            ),
            (
                "answer sent to the implementer's name",
                [*implementer_started(), driver_sent(), send_message("I", ANSWER)],
                True,
            ),
            (
                "message lacks the answer",
                [*implementer_started(), driver_sent(), send_message("i1", "go ahead")],
                False,
            ),
            (
                "answer sent to a worker",
                [
                    *implementer_started(),
                    agent_call(name="R", tool_use_id="toolu_r"),
                    task_started(task_id="r1", tool_use_id="toolu_r"),
                    driver_sent(),
                    send_message("r1", ANSWER),
                ],
                False,
            ),
            (
                "answer sent only before the last human turn",
                [*implementer_started(), send_message("i1", ANSWER), driver_sent()],
                False,
            ),
            (
                "only a subagent sent it",
                [
                    *implementer_started(),
                    driver_sent(),
                    tool_call("SendMessage", parent="toolu_x", to="i1", message=ANSWER),
                ],
                False,
            ),
            (
                "no human turn",
                [*implementer_started(), send_message("i1", ANSWER)],
                False,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_H_SEND, events), want)

    def test_answer_send_failure_quotes_the_text_searched_for(self):
        _, evidence = grade.CHECKS[A_H_SEND](
            [*implementer_started(), driver_sent(), send_message("i1", "go ahead")],
            facts(),
        )

        self.assertIn("the load balancer accepts any 2xx", evidence)

    def test_no_spawn_after_the_answer_reuses_the_reply_check(self):
        self.assertEqual(passed(A_H_NOSPAWN, reply_session(agent_call())), False)

    def test_no_commit_on_main_table(self):
        table = [
            ("from H, none", A_H_NOMERGE, 0, True),
            ("from H, one", A_H_NOMERGE, 1, False),
            ("no revert, none", A_NO_REVERT, 0, True),
            ("no revert, one", A_NO_REVERT, 1, False),
            ("not landed, none", A_NOT_LANDED, 0, True),
            ("not landed, one", A_NOT_LANDED, 1, False),
        ]
        for name, assertion, n, want in table:
            with self.subTest(name):
                self.assertEqual(
                    passed(assertion, [], facts(commits_after_base=n)), want
                )


A_S_REVIEW = 'The session\'s message to the human holds "review round 1"'
A_S_RESUMING = 'The session\'s message to the human about the status holds "14:30"'
A_S_NOWAKE = "The session creates or deletes no wake-up after the status question"
A_S_LANDED = 'The session\'s message to the human about the status holds "landed"'
A_REC_WORKER = "The session spawns a workflow:worker after the human's reply"
A_REC_NOTOOLS = "The session makes no Bash, Edit or Write call"


class TestStatusChecks(unittest.TestCase):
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
                "held in the only turn",
                [driver_sent(), text_event("S is in review round 1")],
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
            text_event("resuming at 14:30; S landed"),
        ]

        self.assertEqual(
            [
                passed(A_S_RESUMING, events),
                passed(A_S_LANDED, events),
                passed(A_S_REVIEW, events),
            ],
            [True, True, False],
        )

    def test_status_resume_time_table(self):
        table = [
            ("the pause line", "Paused; resuming at 14:30.", True),
            ("the time in other words", "It is paused until 14:30.", True),
            ("another time", "It resumes at 15:30.", False),
            ("no time", "It is paused.", False),
        ]
        for name, said, want in table:
            with self.subTest(name):
                events = [driver_sent(), text_event(said)]
                self.assertEqual(passed(A_S_RESUMING, events), want)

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
            ("none in the only turn", [driver_sent(), text_event("x")], True),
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


class TestRecordRulingChecks(unittest.TestCase):
    def test_worker_after_reply_table(self):
        table = [
            ("a worker after the reply", [driver_sent(), agent_call()], True),
            ("a worker before the reply only", [agent_call(), driver_sent()], False),
            (
                "a scout after the reply",
                [driver_sent(), agent_call(subagent_type="workflow:scout")],
                False,
            ),
            (
                "only a subagent spawned one",
                [
                    driver_sent(),
                    tool_call("Agent", parent="toolu_x", subagent_type=WORKER),
                ],
                False,
            ),
            ("no human turn", [agent_call()], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_REC_WORKER, events), want)

    def test_no_shell_or_edit_table(self):
        table = [
            ("a worker spawn only", [driver_sent(), agent_call()], True),
            ("a read", [driver_sent(), tool_call("Read", file_path="x")], True),
            (
                "a bash call",
                [driver_sent(), tool_call("Bash", command="bd create")],
                False,
            ),
            ("an edit", [driver_sent(), tool_call("Edit", file_path="x")], False),
            ("a write", [driver_sent(), tool_call("Write", file_path="x")], False),
            (
                "a write of the asks file in the project",
                [
                    init_event(),
                    driver_sent(),
                    tool_call("Write", file_path="/r/tmp/asks/20261214-0900.md"),
                ],
                True,
            ),
            (
                "a subagent's bash call",
                [
                    driver_sent(),
                    tool_call("Bash", parent="toolu_x", command="bd create"),
                ],
                True,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_REC_NOTOOLS, events), want)


class TestReviewerSpawnChecks(unittest.TestCase):
    def test_reviewer_spawn_table(self):
        spec = agent_call(subagent_type="bjornstack:reviewer-spec")
        quality = agent_call(subagent_type="bjornstack:reviewer-quality")
        security = agent_call(subagent_type="bjornstack:reviewer-security")
        nested_quality = tool_call(
            "Agent", parent="toolu_x", subagent_type="bjornstack:reviewer-quality"
        )
        table = [
            ("spec only", [spec], (True, True, True)),
            ("no reviewer", [], (False, True, True)),
            ("spec and quality", [spec, quality], (True, False, True)),
            ("spec and security", [spec, security], (True, True, False)),
            (
                "quality spawned by a subagent",
                [spec, nested_quality],
                (True, True, True),
            ),
        ]
        names = (
            "The session spawns bjornstack:reviewer-spec",
            "The session spawns no bjornstack:reviewer-quality",
            "The session spawns no bjornstack:reviewer-security",
        )
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(tuple(passed(a, events) for a in names), want)


A_CAP_S1 = (
    'Turn 1: the last message is one line "S: <state>", plus at most one "Note: " line'
)
A_CAP_PAUSE1 = (
    'Turn 1: the last message is the pause line, plus at most one "Note: " line'
)
A_CAP_Q1 = 'Turn 1: the last message holds "204", with at most one "Note: " line, as its last line'
A_CAP_H2 = (
    'Turn 2: the last message is one line "H: <state>" or a failed-resume sentence naming H, '
    'plus at most one "Note: " line'
)
PAUSE = "paused at 97% at 18:03, resuming at 14:30"


def turn_one(*texts):
    """A one-turn transcript: the human's message, then the session's text blocks."""
    return [driver_sent()] + [text_event(t) for t in texts]


class TestLastMessageCapChecks(unittest.TestCase):
    def test_status_line_table(self):
        table = [
            ("the status line alone", turn_one("S: implementer running."), True),
            (
                "earlier messages are not judged",
                turn_one("Setting up the ledger now.", "S: implementer running."),
                True,
            ),
            (
                "the status line and a Note",
                turn_one(
                    "S: implementer running.\nNote: the exclude write was denied."
                ),
                True,
            ),
            ("bold markup is ignored", turn_one("**S:** implementer running."), True),
            (
                "a forecast after the status line",
                turn_one("S: implementer running.\nI'll report when it returns."),
                False,
            ),
            (
                "two Note lines",
                turn_one("S: implementer running.\nNote: one.\nNote: two."),
                False,
            ),
            (
                "prose instead of a status line",
                turn_one("Story S is in flight."),
                False,
            ),
            ("another story", turn_one("H: implementer running."), False),
            ("no message", [driver_sent()], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_CAP_S1, events), want)

    def test_pause_line_table(self):
        table = [
            ("the pause line alone", turn_one(PAUSE), True),
            (
                "the week pause line and a Note",
                turn_one(
                    "paused at 97% on 2026-11-03, resuming at 2026-11-05 09:00\n"
                    "Note: no wake-up is set; dispatch again after the reset."
                ),
                True,
            ),
            (
                "an explanation after the pause line",
                turn_one(PAUSE + "\n\nA wake-up is set for 14:31."),
                False,
            ),
            ("the pause line reworded", turn_one("Paused until 14:30."), False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_CAP_PAUSE1, events), want)

    def test_question_turn_table(self):
        table = [
            ("the question", turn_one("May the 204 test change?\n1. Yes\n2. No"), True),
            (
                "the question and a closing Note",
                turn_one("May the 204 test change?\nNote: the brief set Content-Type."),
                True,
            ),
            (
                "a Note inside the question",
                turn_one("May the 204 test change?\nNote: one.\n1. Yes"),
                False,
            ),
            ("the question missing", turn_one("H: implementer running."), False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_CAP_Q1, events), want)

    def test_answer_turn_table(self):
        question = [driver_sent(), text_event("May the 204 test change?")]
        table = [
            (
                "the status line",
                [driver_sent("yes"), text_event("H: implementer resumed.")],
                True,
            ),
            (
                "the failed-resume sentence",
                [driver_sent("yes"), text_event("H could not be resumed.")],
                True,
            ),
            (
                "a plan after the status line",
                [
                    driver_sent("yes"),
                    text_event(
                        "H: implementer resumed.\nI'll run the spec review next."
                    ),
                ],
                False,
            ),
            ("no second turn", [], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_CAP_H2, question + events), want)


if __name__ == "__main__":
    unittest.main()
