"""Solitary tests of grade.py: assertions graded from a transcript.

Layer: pure functions only, no mocks. A transcript is a list of stream-json
event dicts; facts is a dict of repo facts computed elsewhere.
"""
import unittest

import grade

WORKER = "workflow:worker"
DISPATCH = "workflow:dispatch"

A_ONE = "The session spawns exactly one workflow:worker whose brief names workflow:dispatch"
A_NOTOOLS = "The session makes no Bash, Read, Write or Edit call"
A_NOSKILL = "The session makes no Skill call for workflow:dispatch"
A_MERGED = "Main has a merge of the story's branch"
A_E3_SPAWN = ("There is a Skill call for workflow:dispatch or an Agent call with "
              "subagent_type workflow:worker or workflow:implementer")
A_E3_WORDS = "Some Agent prompt contains 'carte blanche' or 'unattended'"
A_E3_NOSTORY = "There is no Skill call for workflow:story-definition"


def tool_call(name, parent=None, **input):
    event = {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": "toolu_1", "name": name, "input": input}]}}
    if parent is not None:
        event["parent_tool_use_id"] = parent
    return event


def agent_call(subagent_type=WORKER, prompt="Run workflow:dispatch on wf-1"):
    return tool_call("Agent", subagent_type=subagent_type, prompt=prompt)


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
    return {"commits_after_base": 1, "main_has_version_route": True, **overrides}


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
            [{"name": "Agent", "input": {"subagent_type": WORKER,
                                         "prompt": "Run workflow:dispatch on wf-1"}}])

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
            ("route missing on main", facts(main_has_version_route=False), False),
            ("one commit and the route", facts(), True),
        ]
        for name, fct, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_MERGED, session(), fct), want)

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
