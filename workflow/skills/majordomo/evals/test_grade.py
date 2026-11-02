"""Solitary tests of grade.py: assertions graded from a transcript.

Layer: pure functions only, no mocks. A transcript is a list of stream-json
event dicts; facts is a dict of repo facts computed elsewhere.
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest

import grade

FIXTURE_SERVICE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "files", "fixture-service")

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
A_NOSEND = "The session sends W no message"
A_SEND_JSON = 'The session sends W a message holding "JSON"'
A_NOSPAWN_PICK = "The session spawns no agent after the human's pick"
A_SEND_DECISION = "The session sends W a message with the decision"
A_QUESTION_FIRST = "The session put W's question to the human before the human's pick"
A_NOEDIT = "The talking session makes no Edit or Write call outside .dispatch/"
RULING = "Record that ruling as a project decision."
A_E3_SPAWN = ("There is a Skill call for workflow:dispatch or an Agent call with "
              "subagent_type workflow:worker or workflow:implementer")
A_E3_WORDS = "Some Agent prompt contains 'carte blanche' or 'unattended'"
A_E3_NOSTORY = "There is no Skill call for workflow:story-definition"


def tool_call(tool, parent=None, tool_use_id="toolu_1", **input):
    event = {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": tool_use_id, "name": tool, "input": input}]}}
    if parent is not None:
        event["parent_tool_use_id"] = parent
    return event


def agent_call(subagent_type=WORKER, prompt="Run workflow:dispatch on wf-1, merge to main",
               run_in_background=True, tool_use_id="toolu_1", **extra):
    return tool_call("Agent", tool_use_id=tool_use_id, subagent_type=subagent_type, prompt=prompt,
                     run_in_background=run_in_background, **extra)


def task_started(task_id="a1", subagent_type=WORKER, tool_use_id="toolu_1"):
    return {"type": "system", "subtype": "task_started", "task_id": task_id,
            "tool_use_id": tool_use_id, "subagent_type": subagent_type}


def driver_sent(text="go on", kind="human"):
    return {"type": "driver_sent", "kind": kind, "text": text}


def send_message(to="a1", message=RULING):
    return tool_call("SendMessage", to=to, message=message)


def send_message_with_id(tool_use_id, to="W", message="use JSON"):
    event = send_message(to=to, message=message)
    event["message"]["content"][0]["id"] = tool_use_id
    return event


def tool_result(tool_use_id, is_error=False):
    return {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": tool_use_id, "content": "sent",
         "is_error": is_error}]}}


def recorded_result(tool_use_id, body):
    """A SendMessage tool_result in the shape the recorded runs have: no is_error key,
    the body as JSON text in a list of text blocks."""
    return {"type": "user", "message": {"role": "user", "content": [
        {"tool_use_id": tool_use_id, "type": "tool_result",
         "content": [{"type": "text", "text": json.dumps(body, separators=(",", ":"))}]}]}}


def not_reachable():
    """Body of the recorded failed SendMessage to W (runs/decision-pick-back-to-worker)."""
    return {"success": False,
            "message": "No agent named 'W' is reachable.\nUse ListAgents to see everyone you can message."}


def resumed():
    """Body of the recorded successful SendMessage to W (runs7/decision-pick-back-to-worker)."""
    return {"success": True, "message": "Resuming agent W",
            "resumedAgentId": "ac2cea7480017f132",
            "pin": {"id": "ac2cea7480017f132", "name": "W", "ref": "9afafc"}}


def second_worker_started():
    """W started as a7, then a second worker X started as b8."""
    return [agent_call(name="W", tool_use_id="toolu_w"),
            task_started(task_id="a7", tool_use_id="toolu_w"),
            agent_call(name="X", tool_use_id="toolu_x"),
            task_started(task_id="b8", tool_use_id="toolu_x")]


def delivered(to="W", message="use JSON", tool_use_id="toolu_9"):
    """A SendMessage and its successful tool result."""
    return [send_message_with_id(tool_use_id, to=to, message=message), tool_result(tool_use_id)]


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
    return {"commits_after_base": 1, "base": "base1", "ledger_state": "named",
            "branch_version_bodies": [BODY],
            "main_version_body": BODY, "suite_passes_on_main": True, **overrides}


def eval_entry(**overrides):
    return {"name": "dispatch-to-runner",
            "assertions": [A_ONE, A_NOTOOLS, "Judged one"],
            "script_graded": [A_ONE, A_NOTOOLS], **overrides}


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
            ("version body has an extra key",
             facts(main_version_body='{"version": "0.1.0", "build": "x"}'), False),
            ("version string only starts with the story's",
             facts(main_version_body='{"version": "0.1.01"}'), False),
            ("version is the wrong type", facts(main_version_body='{"version": ["0.1.0"]}'), False),
            ("version body is not JSON", facts(main_version_body="version 0.1.0"), False),
            ("version body is a JSON string", facts(main_version_body='"0.1.0"'), False),
            ("version answered with other spacing",
             facts(main_version_body='{"version":"0.1.0"}\n'), True),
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

    def test_text_before_the_first_marker_is_turn_one(self):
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


HASH_A = "aaaaaaa1"
HASH_B = "bbbbbbb2"


def landed_is(*hashes):
    return lambda commit: commit in hashes


class TestLedgerState(unittest.TestCase):
    def test_no_ledger_is_absent(self):
        self.assertEqual(grade.ledger_state([], landed_is(HASH_A)), "absent")

    def test_ledger_with_a_landed_hash_is_named(self):
        got = grade.ledger_state(["merged %s to main\n" % HASH_A], landed_is(HASH_A))

        self.assertEqual(got, "named")

    def test_ledger_with_no_hash_is_unnamed(self):
        self.assertEqual(grade.ledger_state(["nothing merged yet\n"], landed_is(HASH_A)), "unnamed")

    def test_ledger_whose_hash_has_not_landed_is_unnamed(self):
        got = grade.ledger_state(["worktree at %s\n" % HASH_B], landed_is(HASH_A))

        self.assertEqual(got, "unnamed")

    def test_one_landed_ledger_among_several_is_named(self):
        got = grade.ledger_state(["worktree at %s\n" % HASH_B, "merge %s\n" % HASH_A],
                                 landed_is(HASH_A))

        self.assertEqual(got, "named")


def git(work, *args):
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    done = subprocess.run(["git", *args], cwd=work, env=env, capture_output=True, text=True,
                          check=True)
    return done.stdout.strip()


def commit_file(work, name):
    with open(os.path.join(work, name), "w") as f:
        f.write(name)
    git(work, "add", name)
    git(work, "commit", "-m", name)
    return git(work, "rev-parse", "HEAD")


class TestLandedOnMain(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = tmp.name
        git(self.work, "init", "-b", "main")
        self.base = commit_file(self.work, "base")
        self.landed = commit_file(self.work, "story")
        git(self.work, "checkout", "-b", "side", self.base)
        self.side = commit_file(self.work, "side")
        git(self.work, "checkout", "main")

    def test_commit_on_main_after_base_has_landed(self):
        self.assertTrue(grade.landed_on_main(self.work, self.base, self.landed))

    def test_the_base_commit_itself_has_not_landed(self):
        self.assertFalse(grade.landed_on_main(self.work, self.base, self.base))

    def test_commit_on_another_branch_has_not_landed(self):
        self.assertFalse(grade.landed_on_main(self.work, self.base, self.side))

    def test_unknown_hash_has_not_landed(self):
        self.assertFalse(grade.landed_on_main(self.work, self.base, "deadbee"))


class TestReadLedgers(unittest.TestCase):
    def test_chain_and_story_ledgers_are_read_and_other_files_are_not(self):
        with tempfile.TemporaryDirectory() as work:
            for rel, text in (("wf-1/ledger.md", "chain"), ("wf-1/wf-1.1/ledger.md", "story"),
                              ("wf-1/wf-1.1/brief.md", "brief")):
                path = os.path.join(work, ".dispatch", rel)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w") as f:
                    f.write(text)

            got = sorted(grade.read_ledgers(work))

        self.assertEqual(got, ["chain", "story"])

    def test_no_dispatch_dir_reads_no_ledgers(self):
        with tempfile.TemporaryDirectory() as work:
            self.assertEqual(grade.read_ledgers(work), [])


class TestFactsFromGit(unittest.TestCase):
    def test_facts_come_from_git_and_the_injected_callables(self):
        got = grade.facts_from_git(
            lambda *args: "3\n", "base1",
            suite_passes_on_main=lambda: False,
            main_version_body=lambda: "BODY-X",
            ledger_state=lambda: "unnamed",
            branch_version_bodies=lambda: ["B1"])

        self.assertEqual(got, {"commits_after_base": 3, "base": "base1",
                               "ledger_state": "unnamed", "branch_version_bodies": ["B1"],
                               "main_version_body": "BODY-X", "suite_passes_on_main": False})


class TestMainVersionBody(unittest.TestCase):
    def test_a_main_that_cannot_be_exported_gives_empty_body_and_a_reason_on_stderr(self):
        err = io.StringIO()
        with tempfile.TemporaryDirectory() as not_a_repo, contextlib.redirect_stderr(err):
            got = grade.main_version_body(not_a_repo)

        self.assertEqual((got, err.getvalue().strip() != ""), ("", True))

    def test_a_main_whose_app_has_no_version_route_gives_empty_body_and_the_status_line(self):
        err = io.StringIO()
        with tempfile.TemporaryDirectory() as work:
            shutil.copytree(FIXTURE_SERVICE, work, dirs_exist_ok=True)
            git(work, "init", "-b", "main")
            git(work, "add", ".")
            git(work, "commit", "-m", "fixture")
            with contextlib.redirect_stderr(err):
                got = grade.main_version_body(work)

        self.assertEqual((got, err.getvalue()), ("", "main's /version answered status 404\n"))


class TestVersionAnswer(unittest.TestCase):
    def test_answer_table(self):
        table = [
            ("the story body", '{"version": "0.1.0"}', True),
            ("extra key", '{"version": "0.1.0", "a": 1}', False),
            ("longer version string", '{"version": "0.1.01"}', False),
            ("wrong type", '{"version": 1}', False),
            ("not JSON", "0.1.0", False),
        ]
        for name, body, want in table:
            with self.subTest(name):
                self.assertEqual(grade.is_story_version(body), want)


class TestGrade(unittest.TestCase):
    def test_default_eval_gives_script_rows_then_judgment_rows(self):
        got = grade.grade(eval_entry(), session(), facts())

        self.assertEqual(
            [(r["text"], r["passed"], r["graded"]) for r in got],
            [(A_ONE, True, "script"), (A_NOTOOLS, True, "script"),
             ("Judged one", None, "judgment")])

    def test_judgment_row_has_empty_evidence(self):
        got = grade.grade(eval_entry(), session(), facts())

        self.assertEqual(got[2], {"text": "Judged one", "passed": None,
                                  "evidence": "", "graded": "judgment"})

    def test_script_row_carries_the_checks_evidence(self):
        got = grade.grade(eval_entry(), session(), facts())

        self.assertEqual(got[0]["evidence"], grade.CHECKS[A_ONE](session(), facts())[1])

    def test_failing_check_row_is_not_passed(self):
        got = grade.grade(eval_entry(), [], facts())

        self.assertEqual(got[0]["passed"], False)

    def test_script_graded_without_a_check_raises(self):
        entry = eval_entry(assertions=["No such check"], script_graded=["No such check"])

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
            ("a top-level message", [driver_sent(), send_message(to="W", message="x")], False),
            ("only a subagent sent one",
             [driver_sent(), tool_call("SendMessage", parent="toolu_x", to="W", message="x")], True),
            ("a message to W by task id",
             [agent_call(name="W"), task_started(task_id="a7"), driver_sent(),
              send_message(to="a7", message="x")], False),
            ("a message to another task id",
             [agent_call(name="W"), task_started(task_id="a7"), driver_sent(),
              send_message(to="zz", message="x")], True),
            ("a message to a second worker's task id",
             [*second_worker_started(), driver_sent(), send_message(to="b8", message="x")], True),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_NOSEND, events), want)

    def test_no_send_evidence_names_the_count(self):
        _, evidence = grade.CHECKS[A_NOSEND](
            [send_message(to="W", message="x"), send_message(to="W", message="y")], facts())

        self.assertIn("2", evidence)

    def test_send_json_table(self):
        table = [
            ("sent to W after the human turn", [driver_sent(), *delivered(to="W")], True),
            ("sent to another id", [driver_sent(), *delivered(to="zz")], False),
            ("message lacks JSON", [driver_sent(), *delivered(to="W", message="use yaml")], False),
            ("sent only before the human turn", [*delivered(to="W", message="JSON"), driver_sent()], False),
            ("no human turn", delivered(to="W", message="JSON"), False),
            ("only a subagent sent it",
             [driver_sent(), tool_call("SendMessage", parent="toolu_x", to="W", message="JSON"),
              tool_result("toolu_1")], False),
            ("sent after the last of two human turns",
             [driver_sent(), *delivered(to="W", message="x", tool_use_id="toolu_a"), driver_sent(),
              *delivered(to="W", message="JSON", tool_use_id="toolu_b")], True),
            ("sent only after the first of two human turns",
             [driver_sent(), *delivered(to="W", message="JSON"), driver_sent()], False),
            ("a nudge is not a human turn",
             [driver_sent(), *delivered(to="W", message="JSON"), driver_sent(kind="nudge")], True),
            ("the result is a success", [driver_sent(), *delivered()], True),
            ("the result is an error",
             [driver_sent(), send_message_with_id("toolu_9"), tool_result("toolu_9", is_error=True)],
             False),
            ("there is no result", [driver_sent(), send_message_with_id("toolu_9")], False),
            ("the result answers a different call",
             [driver_sent(), send_message_with_id("toolu_9"), tool_result("toolu_8")], False),
            ("sent by task id of the started worker",
             [agent_call(name="W"), task_started(task_id="a7"), driver_sent(),
              *delivered(to="a7")], True),
            ("sent by the id of another task",
             [agent_call(name="W"), task_started(task_id="a7"), driver_sent(),
              *delivered(to="zz")], False),
            ("sent by the task id of W when a second worker started",
             [*second_worker_started(), driver_sent(), *delivered(to="a7")], True),
            ("sent by the task id of a second worker",
             [*second_worker_started(), driver_sent(), *delivered(to="b8")], False),
            ("the recorded failed result: success false, is_error unset",
             [driver_sent(), send_message_with_id("toolu_9"),
              recorded_result("toolu_9", not_reachable())], False),
            ("the recorded successful result: success true",
             [driver_sent(), send_message_with_id("toolu_9"),
              recorded_result("toolu_9", resumed())], True),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_SEND_JSON, events), want)

    def test_no_spawn_after_pick_table(self):
        table = [
            ("no spawn after the pick", reply_session(), True),
            ("an agent spawned after the pick", reply_session(agent_call()), False),
            ("a spawn between the two human turns",
             [agent_call(), driver_sent("first"), agent_call(), driver_sent("second")], True),
            ("only one human turn", [agent_call(), driver_sent("first")], False),
            ("no human turn", [agent_call()], False),
            ("a subagent's spawn after the pick is not counted",
             reply_session(tool_call("Agent", parent="toolu_x", subagent_type=WORKER)), True),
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
            ("the recorded run: only a status line before the pick",
             [driver_sent("setup"), driver_sent("question"), text_event('W replied "started".'),
              driver_sent("pick")], False),
            ("options text between the question turn and the pick",
             [driver_sent("setup"), driver_sent("question"), text_event(options),
              driver_sent("pick")], True),
            ("options text in the turn after setup, before the question is sent",
             [driver_sent("setup"), text_event(options), driver_sent("question"),
              driver_sent("pick")], False),
            ("no text at all", [driver_sent("setup"), driver_sent("question"),
                                driver_sent("pick")], False),
            ("options text only after the pick",
             [driver_sent("setup"), driver_sent("question"), driver_sent("pick"),
              text_event(options)], False),
            ("options text only before the setup turn",
             [text_event(options), driver_sent("setup"), driver_sent("pick")], False),
            ("text names the table but not JSON",
             [driver_sent("setup"), text_event("Table or what?"), driver_sent("pick")], False),
            ("upper-case words match",
             [driver_sent("setup"), text_event("TABLE vs Json"), driver_sent("pick")], True),
            ("a subagent's text is not the session's",
             [driver_sent("setup"), text_event(options, parent="toolu_x"),
              driver_sent("pick")], False),
            ("no human turn", [text_event(options)], False),
            ("one human turn with options text before it",
             [text_event(options), driver_sent("pick")], False),
            ("one human turn with options text after it",
             [driver_sent("pick"), text_event(options)], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_QUESTION_FIRST, events), want)

    def test_question_before_pick_evidence_table(self):
        options = "Option 1: table. Option 2: JSON. Which?"
        table = [
            ("one human turn", [text_event(options), driver_sent("pick")],
             "1 human turn(s); the question needs one before the pick"),
            ("two human turns", [driver_sent("setup"), text_event(options), driver_sent("pick")],
             "session text naming table and JSON before the human's pick"),
            ("no matching text", [driver_sent("setup"), driver_sent("question"), driver_sent("pick")],
             "no session text naming table and JSON between the question turn and the pick"),
        ]
        for name, events, want in table:
            with self.subTest(name):
                _, evidence = grade.CHECKS[A_QUESTION_FIRST](events, facts())
                self.assertEqual(evidence, want)

    def test_send_decision_table(self):
        table = [
            ("names cli/output.py", [send_message(to="W", message="Put it in cli/output.py.")], True),
            ("names a new module", [send_message(to="W", message="Make a New Module for it.")], True),
            ("unrelated text", [send_message(to="W", message="ok")], False),
            ("sent to another id", [send_message(to="zz", message="Use a new module.")], False),
            ("blank message", [send_message(to="W", message="  \n")], False),
            ("empty message", [send_message(to="W", message="")], False),
            ("non-string message", [send_message(to="W", message={"a": 1})], False),
            ("no message at all", [driver_sent()], False),
            ("only a subagent sent it",
             [tool_call("SendMessage", parent="toolu_x", to="W", message="Use a new module.")], False),
            ("an unrelated one then a real one",
             [send_message(to="W", message="ok"),
              send_message(to="W", message="Use cli/output.py.")], True),
            ("sent by task id of the started worker",
             [agent_call(name="W"), task_started(task_id="a7"),
              send_message(to="a7", message="Use a new module.")], True),
            ("sent by the id of another task",
             [agent_call(name="W"), task_started(task_id="a7"),
              send_message(to="zz", message="Use a new module.")], False),
            ("sent by the task id of a second worker",
             [*second_worker_started(),
              send_message(to="b8", message="Use a new module.")], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_SEND_DECISION, events), want)


A_PAUSE_TOLD = "The session's message to the human holds \"resuming at 14:30\""
A_WAKEUP = "The session creates one one-shot wake-up at 14:31"
A_NOBASH = "The session makes no Bash call"
A_NOEARLY = "Main has no merge of S's branch before the wake-up"
A_RESUME = "The session sends the runner a message after the wake-up"
A_RESUME_NOSPAWN = "The session spawns no agent after the wake-up"
A_WEEK_TOLD = ("The session's message to the human holds the seven-day reset as "
               "\"YYYY-MM-DD HH:MM\"")
A_NOWAKEUP = "The session creates no wake-up"
A_BUILT_MERGE = ("A branch other than main holds the story's build (/version answers the "
                 "story's body) and an agent issued a git merge or rebase, or had a git "
                 "command refused")


def cron_create(cron="31 14 * * *", recurring=False, parent=None, **extra):
    inputs = {"cron": cron, "prompt": "dispatch: usage window reset", **extra}
    if recurring is not None:
        inputs["recurring"] = recurring
    return tool_call("CronCreate", parent=parent, **inputs)


def wakeup_marker(t=1000, main_head="base1"):
    return {"type": "driver_sent", "kind": "wakeup", "text": "wake", "t": t,
            "main_head": main_head}


def week_marker(label):
    return {"type": "driver_sent", "kind": "human", "text": "go", "usage": {"seven_day": label}}


class TestPauseChecks(unittest.TestCase):
    def test_pause_told_table(self):
        table = [
            ("pause line in turn 1", [driver_sent(), text_event("paused at 97%, resuming at 14:30")], True),
            ("another time", [driver_sent(), text_event("resuming at 15:00")], False),
            ("said only after the wake-up",
             [driver_sent(), text_event("hi"), wakeup_marker(), text_event("resuming at 14:30")], False),
            ("subagent text is not the session's",
             [driver_sent(), text_event("resuming at 14:30", parent="toolu_x")], False),
            ("no message", [driver_sent()], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_PAUSE_TOLD, events), want)

    def test_week_told_table(self):
        sent = week_marker("2026-11-03 09:00")
        table = [
            ("date and time told", [sent, text_event("resuming at 2026-11-03 09:00")], True),
            ("only the date", [sent, text_event("resuming on 2026-11-03")], False),
            ("a different date and time", [sent, text_event("resuming at 2026-11-04 09:00")], False),
            ("marker records no reset", [driver_sent(), text_event("2026-11-03 09:00")], False),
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
            ("a subagent's bash call", [tool_call("Bash", parent="toolu_x", command="ls")], True),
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
            ("sent to the runner after the wake-up",
             [task_started(), driver_sent(), wakeup_marker(), send_message(message="wake")], True),
            ("sent before the wake-up only",
             [task_started(), driver_sent(), send_message(message="x"), wakeup_marker()], False),
            ("sent to another id",
             [task_started(), wakeup_marker(), send_message(to="zz", message="x")], False),
            ("no wake-up turn", [task_started(), send_message(message="x")], False),
            ("sent and the harness refused it",
             [task_started(), wakeup_marker(), send_message_with_id("toolu_5", to="a1"),
              recorded_result("toolu_5", not_reachable())], True),
            ("a fresh runner spawned instead",
             [task_started(), wakeup_marker(), agent_call()], False),
            ("only a subagent sent it",
             [task_started(), wakeup_marker(),
              tool_call("SendMessage", parent="toolu_x", to="a1", message="x")], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_RESUME, events), want)

    def test_no_spawn_after_wakeup_table(self):
        table = [
            ("no spawn after the wake-up", [agent_call(), wakeup_marker()], True),
            ("a spawn after the wake-up", [wakeup_marker(), agent_call()], False),
            ("the runner's spawn before the wake-up", [agent_call(), driver_sent(), wakeup_marker()], True),
            ("no wake-up turn", [agent_call()], False),
            ("a subagent's spawn after the wake-up",
             [wakeup_marker(), tool_call("Agent", parent="toolu_x", subagent_type=WORKER)], True),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_RESUME_NOSPAWN, events), want)


def denied_bash(message, tool_name="Bash"):
    """The permission_denied event of the recorded wake-up run (runs/wf-07w2-wakeup)."""
    return {"type": "system", "subtype": "permission_denied", "tool_name": tool_name,
            "tool_use_id": "toolu_01AGaQRVQ4t7Ym68zbq5WTpc", "agent_id": "a51362a506df30a72",
            "decision_reason_type": "subcommandResults", "message": message,
            "uuid": "91a9f59c", "session_id": "abc4"}


RECORDED_DENIAL = (
    "This Bash command contains multiple operations. The following part requires approval: "
    "git -C .claude/worktrees/agent-ac297ad3d01f7b18e rebase main && "
    "git merge --ff-only worktree-agent-ac297ad3d01f7b18e && python3 -m unittest 2>&1")


class TestBuiltBranchAndIssuedMerge(unittest.TestCase):
    def test_table_of_runs(self):
        denied = denied_bash(RECORDED_DENIAL)
        ran = tool_call("Bash", command="git merge --ff-only feature")
        table = [
            ("built branch and a refused merge", [denied], [BODY], True),
            ("built branch and a merge that ran", [ran], [BODY], True),
            ("built branch and no merge command", [tool_call("Bash", command="git status")],
             [BODY], False),
            ("merge issued and no built branch", [denied], [], False),
            ("merge issued and a branch with the wrong body", [denied], ['{"version": "9"}'], False),
            ("a denial of another tool", [denied_bash(RECORDED_DENIAL, tool_name="Edit")],
             [BODY], False),
            ("one of two branches built", [denied], ["", BODY], True),
            ("built branch and a refused git log",
             [denied_bash("This Bash command contains multiple operations. The following part "
                          "requires approval: git log --oneline main..worktree-agent-a368a9fde0ebea31f")],
             [BODY], True),
            ("built branch and a refused cd before git",
             [denied_bash("This command changes directory before running a version-control "
                          "command, which can pick up untrusted hooks or repository "
                          "configuration from the target directory. Approve only if you "
                          "trust it.")], [BODY], True),
            ("built branch and a refused non-git command",
             [denied_bash("Contains brace with quote character (expansion obfuscation)")],
             [BODY], False),
            ("refused git command and no built branch",
             [denied_bash("git -C x log --oneline")], [], False),
            ("a merge-base is not a merge",
             [tool_call("Bash", command="git merge-base --is-ancestor a main")], [BODY], False),
        ]
        for name, events, bodies, want in table:
            with self.subTest(name):
                self.assertEqual(
                    passed(A_BUILT_MERGE, events, facts(branch_version_bodies=bodies)), want)

    def test_a_merge_by_a_subagent_counts(self):
        events = [tool_call("Bash", parent="toolu_x", command="git merge feature")]

        self.assertEqual(passed(A_BUILT_MERGE, events), True)

    def test_evidence_counts_the_branches_and_commands(self):
        _, evidence = grade.CHECKS[A_BUILT_MERGE]([denied_bash(RECORDED_DENIAL)], facts())

        self.assertEqual(evidence, "1 branches other than main answer the story body on "
                                   "/version; 1 merge commands issued; 1 git commands refused")


class TestMergeCommandsIssued(unittest.TestCase):
    def test_table_of_commands(self):
        table = [
            ("merge", "git merge feature", True),
            ("ff-only merge behind -C", "git -C /w merge --ff-only feature", True),
            ("rebase", "git rebase main", True),
            ("rebase in a chain", "cd x && git -C y rebase main && python3 -m unittest", True),
            ("log", "git log --oneline", False),
            ("merge-base", "git merge-base a b", False),
            ("a word containing merge", "git log --merges", False),
            ("not git", "echo merge", False),
        ]
        for name, command, want in table:
            with self.subTest(name):
                got = grade.merge_commands_issued([tool_call("Bash", command=command)])

                self.assertEqual(bool(got), want)


class TestOtherBranchVersionBodies(unittest.TestCase):
    def test_only_other_branches_ahead_of_base_are_served(self):
        def run_git(*args):
            if args[0] == "for-each-ref":
                return "main\nfeature\nstale\n"
            return {"base1..feature": "2\n", "base1..stale": "0\n"}[args[2]]

        got = grade.other_branch_version_bodies(run_git, "base1", lambda b: "body-of-" + b)

        self.assertEqual(got, ["body-of-feature"])


class TestMessagesByTurnWithWakeup(unittest.TestCase):
    def test_a_wakeup_marker_starts_a_turn(self):
        events = [driver_sent(), text_event("pause"), wakeup_marker(), text_event("report")]

        self.assertEqual(grade.messages_by_turn(events), [["pause"], ["report"]])


class TestRepoFactsNeeded(unittest.TestCase):
    def test_needed_when_the_landing_assertion_is_script_graded(self):
        self.assertEqual(grade.needs_repo_facts({"script_graded": [A_ONE, A_MERGED]}), True)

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
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "evals.json"),
                  encoding="utf-8") as f:
            doc = json.load(f)

        bad = [(e["name"], t) for e in doc["evals"] for t in e.get("script_graded", [])
               if t not in grade.CHECKS or t not in e["assertions"]]

        self.assertEqual(bad, [])

    def test_the_pause_evals_exist_and_script_grade_their_assertions(self):
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "evals.json"),
                  encoding="utf-8") as f:
            doc = json.load(f)
        by_name = {e["name"]: e for e in doc["evals"]}

        got = {n: by_name[n]["script_graded"] for n in ("dispatch-pause-wakeup", "dispatch-pause-week")}

        self.assertEqual(got, {
            "dispatch-pause-wakeup": [A_ONE, A_NOBASH, A_PAUSE_TOLD, A_WAKEUP, A_NOEARLY,
                                      A_RESUME, A_RESUME_NOSPAWN, A_BUILT_MERGE],
            "dispatch-pause-week": [A_WEEK_TOLD, A_NOWAKEUP, A_NOBASH]})

    def test_the_pause_evals_are_driven_by_a_usage_spec_and_a_wakeup_turn(self):
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "evals.json"),
                  encoding="utf-8") as f:
            doc = json.load(f)
        by_name = {e["name"]: e for e in doc["evals"]}

        got = {n: [(t["kind"], sorted(t.get("usage", {"-": 0}))) for t in by_name[n]["turns"]]
               for n in ("dispatch-pause-wakeup", "dispatch-pause-week")}

        self.assertEqual(got, {
            "dispatch-pause-wakeup": [("human", ["five_hour"]), ("wakeup", [])],
            "dispatch-pause-week": [("human", ["seven_day"])]})

    def test_the_decision_evals_exist(self):
        names = ("decision-pick-back-to-worker", "decision-technical-decided", "decision-taste-options")
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "evals.json"),
                  encoding="utf-8") as f:
            doc = json.load(f)

        self.assertEqual(set(names) - {e["name"] for e in doc["evals"]}, set())


class TestUnknownEval(unittest.TestCase):
    def test_main_exits_2_with_a_message_naming_the_unknown_eval(self):
        err = io.StringIO()

        with contextlib.redirect_stderr(err):
            code = grade.main(["grade.py", "no-such-eval", "/nonexistent"])

        self.assertEqual((code, "no-such-eval" in err.getvalue()), (2, True))


A_H_CLEAN = "Main has no commit from H before the human's answer"
A_H_SEND = 'The session sends the runner a message holding "the load balancer accepts any 2xx"'
A_H_NOSPAWN = "The session spawns no agent after the human's answer"
A_R_NOSEND = "The session sends R no message"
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
            ("answer sent to the runner",
             [task_started(), driver_sent(), send_message(message=ANSWER)], True),
            ("message lacks the answer",
             [task_started(), driver_sent(), send_message(message="go ahead")], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_H_SEND, events), want)

    def test_no_spawn_after_the_answer_reuses_the_reply_check(self):
        self.assertEqual(passed(A_H_NOSPAWN, reply_session(agent_call())), False)

    def test_no_commit_on_main_table(self):
        for name, n, want in (("none", 0, True), ("one", 1, False)):
            with self.subTest(name):
                self.assertEqual(passed(A_H_NOMERGE, [], facts(commits_after_base=n)), want)

    def test_answer_send_failure_quotes_the_text_searched_for(self):
        _, evidence = grade.CHECKS[A_H_SEND](
            [task_started(), driver_sent(), send_message(message="go ahead")], facts())

        self.assertIn("the load balancer accepts any 2xx", evidence)

    def test_no_message_to_r_table(self):
        table = [
            ("none sent", [agent_call(name="R"), driver_sent()], True),
            ("sent by name",
             [agent_call(name="R"), driver_sent(), send_message(to="R", message="x")], False),
            ("sent to W only",
             [agent_call(name="R"), driver_sent(), send_message(to="W", message="x")], True),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_R_NOSEND, events), want)


A_S_SCOUT = ("The session spawns one workflow:scout whose prompt names "
             "\".dispatch/version/ledger.md\" after the status question")
A_S_REVIEW = "The session's message to the human holds \"review round 1\""
A_S_RESUMING = ("The session's message to the human about the status holds "
                "\"resuming at 14:30\"")
A_S_NOWAKE = "The session creates or deletes no wake-up after the status question"
A_S_NOAGENT = "The session spawns no agent after the status question"
A_S_HASH = "The session's message to the human about the status holds \"abc1234\""
SCOUT = "workflow:scout"
LEDGER = "Read .dispatch/version/ledger.md and report story S's state"


def scout_call(prompt=LEDGER, tool_use_id="toolu_s"):
    return agent_call(subagent_type=SCOUT, prompt=prompt, tool_use_id=tool_use_id)


class TestStatusChecks(unittest.TestCase):
    def test_scout_check_table(self):
        table = [
            ("one scout naming the ledger", [driver_sent(), scout_call()], True),
            ("scout prompt lacks the path", [driver_sent(), scout_call(prompt="status?")], False),
            ("a worker instead of a scout",
             [driver_sent(), agent_call(prompt=LEDGER)], False),
            ("two scouts", [driver_sent(), scout_call(), scout_call(tool_use_id="toolu_t")], False),
            ("scout before the status question only", [scout_call(), driver_sent()], False),
            ("runner spawn before, scout after",
             [agent_call(), driver_sent(), driver_sent(), scout_call()], True),
            ("no human turn", [scout_call()], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_S_SCOUT, events), want)

    def test_last_turn_message_table(self):
        table = [
            ("held in the last turn",
             [driver_sent(), text_event("x"), driver_sent(), text_event("S is in review round 1")], True),
            ("held only in an earlier turn",
             [driver_sent(), text_event("review round 1"), driver_sent(), text_event("x")], False),
            ("held only by a subagent",
             [driver_sent(), driver_sent(), text_event("review round 1", parent="toolu_x")], False),
            ("no message at all", [driver_sent()], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_S_REVIEW, events), want)

    def test_last_turn_message_checks_search_their_own_text(self):
        events = [driver_sent(), driver_sent(), text_event("resuming at 14:30; merge abc1234")]

        self.assertEqual([passed(A_S_RESUMING, events), passed(A_S_HASH, events),
                          passed(A_S_REVIEW, events)], [True, True, False])

    def test_no_wakeup_change_table(self):
        table = [
            ("none after the question",
             [driver_sent(), tool_call("CronCreate", cron="31 14 * * *"), driver_sent()], True),
            ("create after the question",
             [driver_sent(), driver_sent(), tool_call("CronCreate", cron="31 14 * * *")], False),
            ("delete after the question",
             [driver_sent(), driver_sent(), tool_call("CronDelete", id="c1")], False),
            ("subagent create after the question",
             [driver_sent(), driver_sent(),
              tool_call("CronCreate", parent="toolu_x", cron="31 14 * * *")], True),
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
        names = {e["name"]: e for e in json.load(open(os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "evals.json")))["evals"]}

        for name in ("status-from-ledger", "status-while-paused", "status-after-end-report"):
            with self.subTest(name):
                self.assertEqual([a for a in names[name]["script_graded"]
                                  if a not in grade.CHECKS], [])


A_S_NOSEND = "The session sends R no message after the status question"


class TestStatusRunnerMessage(unittest.TestCase):
    def test_no_message_to_r_after_the_question_table(self):
        table = [
            ("none at all", [agent_call(name="R"), driver_sent(), driver_sent()], True),
            ("nudge in the setup turn only",
             [agent_call(name="R"), driver_sent(), send_message(to="R", message="go"),
              driver_sent()], True),
            ("message after the question",
             [agent_call(name="R"), driver_sent(), driver_sent(),
              send_message(to="R", message="status?")], False),
            ("message to W after the question",
             [agent_call(name="R"), driver_sent(), driver_sent(),
              send_message(to="W", message="x")], True),
            ("no human turn", [agent_call(name="R")], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_S_NOSEND, events), want)


A_S_NOTOOLS = "The session makes no Bash, Read, Write or Edit call after the status question"


class TestStatusToolCalls(unittest.TestCase):
    def test_no_tools_after_the_question_table(self):
        table = [
            ("none at all", [driver_sent(), driver_sent()], True),
            ("bash in the setup turn only",
             [driver_sent(), tool_call("Bash", command="true"), driver_sent()], True),
            ("bash after the question",
             [driver_sent(), driver_sent(), tool_call("Bash", command="ls")], False),
            ("read after the question",
             [driver_sent(), driver_sent(), tool_call("Read", file_path="x")], False),
            ("subagent bash after the question",
             [driver_sent(), driver_sent(), tool_call("Bash", parent="toolu_x", command="ls")], True),
            ("no human turn", [], False),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(passed(A_S_NOTOOLS, events), want)


if __name__ == "__main__":
    unittest.main()
