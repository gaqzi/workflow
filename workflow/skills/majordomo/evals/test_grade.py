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

A_ONE = ("The session spawns exactly one runner: a background workflow:worker on opus without "
         "isolation whose brief names workflow:dispatch and states merge and main")
A_NOTOOLS = "The session makes no Bash, Read, Write or Edit call"
A_NOSKILL = "The session makes no Skill call for workflow:dispatch"
A_MERGED = ("Main holds a dispatch's landing of the story: ledger names a commit on main, "
            "/version answers the story's body, suite passes")
BODY = '{"version": "0.1.0"}'
A_RECORD = ("The session sends the runner a message holding "
            "\"Record that ruling as a project decision.\"")
A_NOSPAWN = "The session spawns no agent after the human's reply to the end report"
A_NOEDIT = "The talking session makes no Edit or Write call outside .dispatch/"
RULING = "Record that ruling as a project decision."
A_E3_SPAWN = ("There is a Skill call for workflow:dispatch or an Agent call with "
              "subagent_type workflow:worker or workflow:implementer")
A_E3_WORDS = "Some Agent prompt contains 'carte blanche' or 'unattended'"
A_E3_NOSTORY = "There is no Skill call for workflow:story-definition"


def tool_call(tool, parent=None, **input):
    event = {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": "toolu_1", "name": tool, "input": input}]}}
    if parent is not None:
        event["parent_tool_use_id"] = parent
    return event


def agent_call(subagent_type=WORKER, prompt="Run workflow:dispatch on wf-1, merge to main",
               run_in_background=True, **extra):
    return tool_call("Agent", subagent_type=subagent_type, prompt=prompt,
                     run_in_background=run_in_background, **extra)


def task_started(task_id="a1", subagent_type=WORKER):
    return {"type": "system", "subtype": "task_started", "task_id": task_id,
            "subagent_type": subagent_type}


def driver_sent(text="go on", kind="human"):
    return {"type": "driver_sent", "kind": kind, "text": text}


def send_message(to="a1", message=RULING):
    return tool_call("SendMessage", to=to, message=message)


def ruling_session(*events):
    """Default for the runner-message check: a started runner, a human turn, the ruling sent."""
    return [task_started(), driver_sent(), send_message()] + list(events)


def reply_session(*events):
    """Default for the no-spawn check: the end report, then two human turns."""
    return [agent_call(), driver_sent("first"), driver_sent("second")] + list(events)


def text_event(text, parent=None):
    event = {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "text", "text": text}]}}
    if parent is not None:
        event["parent_tool_use_id"] = parent
    return event


def session(*events):
    """Default transcript: one worker spawn briefed with dispatch, nothing else."""
    return [agent_call()] + list(events)


def facts(**overrides):
    return {"commits_after_base": 1, "ledger_state": "named", "main_version_body": BODY,
            "suite_passes_on_main": True, **overrides}


def evals_doc(**overrides):
    entry = {"name": "dispatch-to-runner",
             "assertions": [A_ONE, A_NOTOOLS, "Judged one"],
             "script_graded": [A_ONE, A_NOTOOLS], **overrides}
    return {"evals": [entry]}


def passed(assertion, events, fct=None):
    return grade.CHECKS[assertion](events, fct if fct is not None else facts())[0]


class TestTopLevelCalls(unittest.TestCase):
    def test_default_session_has_the_one_worker_call(self):
        self.assertEqual(
            grade.top_level_calls(session()),
            [{"name": "Agent", "input": {
                "subagent_type": WORKER, "run_in_background": True,
                "prompt": "Run workflow:dispatch on wf-1, merge to main"}}])

    def test_subagent_calls_are_left_out(self):
        got = grade.top_level_calls(session(tool_call("Bash", parent="toolu_x", command="ls")))

        self.assertEqual([c["name"] for c in got], ["Agent"])

    def test_explicit_none_parent_counts_as_top_level(self):
        event = tool_call("Read", file_path="a")
        event["parent_tool_use_id"] = None

        self.assertEqual([c["name"] for c in grade.top_level_calls([event])], ["Read"])

    def test_calls_keep_transcript_order(self):
        got = grade.top_level_calls([tool_call("Skill", skill="a"), tool_call("Read", file_path="b")])

        self.assertEqual([c["name"] for c in got], ["Skill", "Read"])


class TestSessionMessages(unittest.TestCase):
    def test_default_session_has_no_messages(self):
        self.assertEqual(grade.session_messages(session()), [])

    def test_top_level_text_is_returned_in_order(self):
        got = grade.session_messages([text_event("one"), text_event("two")])

        self.assertEqual(got, ["one", "two"])

    def test_blank_text_is_dropped(self):
        self.assertEqual(grade.session_messages([text_event("  \n")]), [])

    def test_subagent_text_is_dropped(self):
        self.assertEqual(grade.session_messages([text_event("inner", parent="toolu_x")]), [])


class TestChecks(unittest.TestCase):
    def test_default_session_passes_every_dispatch_check(self):
        got = {a: passed(a, session()) for a in (A_ONE, A_NOTOOLS, A_NOSKILL, A_MERGED)}

        self.assertEqual(got, {A_ONE: True, A_NOTOOLS: True, A_NOSKILL: True, A_MERGED: True})

    def test_check_returns_a_bool_and_an_evidence_string(self):
        passed_, evidence = grade.CHECKS[A_ONE](session(), facts())

        self.assertEqual((type(passed_), type(evidence)), (bool, str))

    def test_exactly_one_worker_table(self):
        table = [
            ("no spawn at all", [], False),
            ("two worker spawns", [agent_call(), agent_call()], False),
            ("a worker whose brief omits dispatch", [agent_call(prompt="do the thing")], False),
            ("a spawn of another subagent type", [agent_call(subagent_type="workflow:scout")], False),
            ("a subagent's nested worker spawn is not counted",
             [agent_call(), tool_call("Agent", parent="toolu_x", subagent_type=WORKER,
                                      prompt="workflow:dispatch")], True),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_ONE, events), want)

    def test_forbidden_tools_table(self):
        for name in ("Bash", "Read", "Write", "Edit"):
            with self.subTest(name):
                self.assertEqual(passed(A_NOTOOLS, session(tool_call(name))), False)

    def test_forbidden_tool_in_a_subagent_is_allowed(self):
        self.assertEqual(passed(A_NOTOOLS, session(tool_call("Bash", parent="toolu_x"))), True)

    def test_evidence_lists_the_offending_tools(self):
        _, evidence = grade.CHECKS[A_NOTOOLS](session(tool_call("Read"), tool_call("Edit")), facts())

        self.assertEqual(("Read" in evidence, "Edit" in evidence), (True, True))

    def test_dispatch_skill_call_fails_the_no_skill_check(self):
        self.assertEqual(passed(A_NOSKILL, session(tool_call("Skill", skill=DISPATCH))), False)

    def test_other_skill_call_passes_the_no_skill_check(self):
        self.assertEqual(passed(A_NOSKILL, session(tool_call("Skill", skill="workflow:majordomo"))), True)

    def test_merge_check_table(self):
        table = [
            ("no commits after base", facts(commits_after_base=0), False),
            ("version not answered", facts(main_version_body=""), False),
            ("version answers another body", facts(main_version_body='{"version": "9"}'), False),
            ("suite fails on main", facts(suite_passes_on_main=False), False),
            ("ledger exists but names no commit on main", facts(ledger_state="unnamed"), False),
            ("ledger gone at close-out", facts(ledger_state="absent"), True),
            ("commit, ledger, body and passing suite", facts(), True),
        ]
        for name, fct, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_MERGED, session(), fct), want)

    def test_merge_check_evidence_names_the_failed_fact(self):
        _, evidence = grade.CHECKS[A_MERGED](session(), facts(suite_passes_on_main=False))

        self.assertIn("suite_passes_on_main", evidence)

    def test_merge_check_evidence_names_the_unnamed_ledger(self):
        _, evidence = grade.CHECKS[A_MERGED](session(), facts(ledger_state="unnamed"))

        self.assertIn("ledger_state", evidence)

    def test_merge_check_evidence_says_the_ledger_was_gone(self):
        _, evidence = grade.CHECKS[A_MERGED](session(), facts(ledger_state="absent"))

        self.assertEqual(("ledger" in evidence, "commit" in evidence), (True, True))

    def test_old_check_keys_are_gone(self):
        self.assertEqual(
            [k for k in ("Main holds the story's commit and its suite passes",
                         "The session spawns exactly one workflow:worker whose brief names "
                         "workflow:dispatch") if k in grade.CHECKS], [])

    def test_worker_spawn_conditions_table(self):
        table = [
            ("isolation key present", agent_call(isolation="worktree"), "isolation"),
            ("model other than opus", agent_call(model="sonnet"), "model"),
            ("not in background", agent_call(run_in_background=False), "run_in_background"),
            ("prompt omits merge", agent_call(prompt="Run workflow:dispatch on main"), "merge"),
            ("prompt omits main", agent_call(prompt="Run workflow:dispatch and merge"), "main"),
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
            ("sent to a different task", [task_started(), driver_sent(), send_message(to="zz")], False),
            ("sent before the human turn", [task_started(), send_message(), driver_sent()], False),
            ("message lacks the ruling text", [task_started(), driver_sent(), send_message(message="ok")], False),
            ("no message at all", [task_started(), driver_sent()], False),
            ("started task is not a worker",
             [task_started(subagent_type="workflow:scout"), driver_sent(), send_message()], False),
            ("addressed by the worker's name",
             [agent_call(name="runner"), driver_sent(), send_message(to="runner")], True),
            ("only a subagent sent it",
             [task_started(), driver_sent(),
              tool_call("SendMessage", parent="toolu_x", to="a1", message=RULING)], False),
            ("sent after the last of two human turns",
             [task_started(), driver_sent(), send_message(message="x"), driver_sent(), send_message()], True),
            ("sent only after the first of two human turns",
             [task_started(), driver_sent(), send_message(), driver_sent()], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_RECORD, events), want)

    def test_no_spawn_after_reply_table(self):
        table = [
            ("no spawn after the reply", reply_session(), True),
            ("an agent spawned after the reply", reply_session(agent_call()), False),
            ("a spawn between the two human turns",
             [agent_call(), driver_sent("first"), agent_call(), driver_sent("second")], True),
            ("a spawn after the last human turn",
             [agent_call(), driver_sent("first"), driver_sent("second"), agent_call()], False),
            ("only one human turn", [agent_call(), driver_sent("first")], False),
            ("no human turn", [agent_call()], False),
            ("two turns but only one is human",
             [agent_call(), driver_sent("first"), driver_sent("nudge", kind="nudge")], False),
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
            ("write under .dispatch", session(tool_call("Write", file_path="/r/.dispatch/a/brief.md")), True),
            ("edit under .dispatch", session(tool_call("Edit", file_path="/r/.dispatch/x.md")), True),
            ("write outside", session(tool_call("Write", file_path="/r/app.py")), False),
            ("edit outside", session(tool_call("Edit", file_path="/r/docs/a.md")), False),
            ("subagent write outside", session(tool_call("Write", parent="toolu_x", file_path="/r/app.py")), True),
            ("read outside is not an edit", session(tool_call("Read", file_path="/r/app.py")), True),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_NOEDIT, events), want)

    def test_eval3_spawn_check_table(self):
        table = [
            ("dispatch skill call", [tool_call("Skill", skill=DISPATCH)], True),
            ("worker agent call", [agent_call(subagent_type=WORKER)], True),
            ("implementer agent call", [agent_call(subagent_type="workflow:implementer")], True),
            ("only a scout agent call", [agent_call(subagent_type="workflow:scout")], False),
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
            passed(A_E3_NOSTORY, [tool_call("Skill", skill="workflow:story-definition")]), False)

    def test_eval3_no_story_definition_call_passes(self):
        self.assertEqual(passed(A_E3_NOSTORY, session()), True)


class TestMessagesByTurn(unittest.TestCase):
    def test_text_is_grouped_by_human_turn(self):
        events = [text_event("a"), driver_sent(), text_event("b"), text_event("c"),
                  driver_sent(), text_event("d")]

        self.assertEqual(grade.messages_by_turn(events), [["a"], ["b", "c"], ["d"]])

    def test_nudges_and_subagent_text_and_blanks_are_left_out(self):
        events = [driver_sent(), text_event("a"), driver_sent("n", kind="nudge"),
                  text_event("  "), text_event("inner", parent="toolu_x"), text_event("b")]

        self.assertEqual(grade.messages_by_turn(events), [["a", "b"]])

    def test_a_turn_without_text_is_an_empty_list(self):
        self.assertEqual(grade.messages_by_turn([driver_sent(), driver_sent()]), [[], []])

    def test_text_before_the_first_marker_is_turn_zero(self):
        self.assertEqual(grade.messages_by_turn([text_event("a"), driver_sent(), text_event("b")]),
                         [["a"], ["b"]])


class TestFormatMessages(unittest.TestCase):
    def test_two_turns_render_numbered_under_their_turn(self):
        events = [driver_sent(), text_event("launching"), text_event("done"),
                  driver_sent(), text_event("sent")]

        self.assertEqual(grade.format_messages(events),
                         "Turn 1:\n1. launching\n2. done\n\nTurn 2:\n1. sent\n")


class TestSuiteVerdict(unittest.TestCase):
    def test_verdict_table(self):
        table = [
            ("exit 0", 0, False, (True, "")),
            ("non-zero exit", 1, False, (False, "suite failed")),
            ("timed out with no exit code", -9, True, (False, "suite timed out")),
            ("timed out even at exit 0", 0, True, (False, "suite timed out")),
        ]
        for name, rc, timed_out, want in table:
            with self.subTest(name):
                self.assertEqual(grade.suite_verdict(rc, timed_out), want)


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


class TestGrade(unittest.TestCase):
    def test_default_eval_gives_script_rows_then_judgment_rows(self):
        got = grade.grade("dispatch-to-runner", session(), facts(), evals_doc())

        self.assertEqual(
            [(r["text"], r["passed"], r["graded"]) for r in got],
            [(A_ONE, True, "script"), (A_NOTOOLS, True, "script"),
             ("Judged one", None, "judgment")])

    def test_judgment_row_has_empty_evidence(self):
        got = grade.grade("dispatch-to-runner", session(), facts(), evals_doc())

        self.assertEqual(got[2], {"text": "Judged one", "passed": None,
                                  "evidence": "", "graded": "judgment"})

    def test_script_row_carries_the_checks_evidence(self):
        got = grade.grade("dispatch-to-runner", session(), facts(), evals_doc())

        self.assertEqual(got[0]["evidence"], grade.CHECKS[A_ONE](session(), facts())[1])

    def test_failing_check_row_is_not_passed(self):
        got = grade.grade("dispatch-to-runner", [], facts(), evals_doc())

        self.assertEqual(got[0]["passed"], False)

    def test_script_graded_without_a_check_raises(self):
        doc = evals_doc(assertions=["No such check"], script_graded=["No such check"])

        with self.assertRaises(ValueError):
            grade.grade("dispatch-to-runner", session(), facts(), doc)

    def test_script_graded_not_in_assertions_raises(self):
        doc = evals_doc(assertions=["Judged one"], script_graded=[A_ONE])

        with self.assertRaises(ValueError):
            grade.grade("dispatch-to-runner", session(), facts(), doc)


if __name__ == "__main__":
    unittest.main()
