"""Solitary tests of drive.py, the pure part of the stream-json eval driver.

Layer: pure functions only, no mocks. State factories are module-local
(overrides functions); events are plain dicts in the real stream-json shape.
"""

import contextlib
import inspect
import io
import json
import os
import sys
import tempfile
import time
import unittest
from typing import ClassVar
from unittest import mock

import drive


def result(**overrides):
    return {"type": "result", "subtype": "success", **overrides}


def task(**overrides):
    return {
        "task_id": "a1",
        "task_type": "local_agent",
        "subagent_type": "workflow:scout",
        "description": "look",
        **overrides,
    }


def tasks_changed(*tasks):
    return {
        "type": "system",
        "subtype": "background_tasks_changed",
        "tasks": list(tasks),
    }


def notification(**overrides):
    return {
        "type": "system",
        "subtype": "task_notification",
        "task_id": "a1",
        "status": "completed",
        **overrides,
    }


def assistant_text(text="hello"):
    return {
        "type": "assistant",
        "message": {"role": "assistant", "content": [{"type": "text", "text": text}]},
    }


def send_message(to="a1", **overrides):
    return {
        "type": "assistant",
        "message": {
            "role": "assistant",
            "content": [
                {
                    "type": "tool_use",
                    "name": "SendMessage",
                    "input": {"to": to, "message": "go on"},
                }
            ],
        },
        **overrides,
    }


def init_event():
    return {"type": "system", "subtype": "init"}


def user_event(text="hi"):
    return {"type": "user", "message": {"role": "user", "content": text}}


def driver_sent(text="build it", kind="human"):
    """The marker run_session keeps in events for each turn the driver sent."""
    return {"type": "driver_sent", "kind": kind, "text": text}


def session(*tail):
    """The default session: one finished turn, nothing pending."""
    return [assistant_text(), result()] + list(tail)


def turn(**overrides):
    return {"kind": "human", "text": "build it", **overrides}


def decision_inputs(**overrides):
    """Arguments of decide(). Default: one turn sent, session finished."""
    return {"events": session(), "turns": [turn()], "sent": 1, **overrides}


def eval_entry(**overrides):
    return {
        "id": 9,
        "name": "dispatch-from-session",
        "prompt": "do it",
        "fixture": "fixture-service",
        "model": "opus",
        "end_at_last_result": True,
        "turns": [{"kind": "human", "text": "first"}],
        **overrides,
    }


def evals_json(*entries):
    return json.dumps({"skill_name": "majordomo", "evals": list(entries)})


def exit_inputs(**overrides):
    """Arguments of exit_status(). Default: clean exit, result seen, no timeout."""
    return {"returncode": 0, "events": session(), "timed_out": False, **overrides}


def command_inputs(**overrides):
    return {
        "model": "sonnet",
        "plugin_dir": "/p/workflow",
        "bjornstack_plugin_dir": "/b/plugin",
        "skill_dir": "/s/majordomo",
        "skill_text": "SKILL BODY",
        "allowed_tools": ["Agent", "Skill"],
        **overrides,
    }


class TestCanFeed(unittest.TestCase):
    def test_default_finished_session_can_feed(self):
        self.assertEqual(drive.can_feed(session()), True)

    def test_table_of_sessions(self):
        table = [
            ("no events yet", [], False),
            (
                "result while a background task is pending",
                [tasks_changed(task()), result()],
                False,
            ),
            (
                "result then a task notification with tasks already emptied",
                [tasks_changed(task()), result(), tasks_changed(), notification()],
                False,
            ),
            (
                "result then assistant text of a notification turn",
                session(assistant_text("agent done")),
                False,
            ),
            ("result then a user event", session(user_event()), False),
            ("result with no tasks at all", [result()], True),
            (
                "second result after the notification turn",
                [
                    tasks_changed(task()),
                    result(),
                    tasks_changed(),
                    notification(),
                    assistant_text("agent done"),
                    result(),
                ],
                True,
            ),
            ("assistant text but no result yet", [assistant_text()], False),
            (
                "resumed agent never reported back",
                [send_message("a1"), result()],
                False,
            ),
            (
                "resumed agent reported back",
                [send_message("a1"), notification(task_id="a1"), result()],
                True,
            ),
            (
                "a different task reported back",
                [send_message("a1"), notification(task_id="b2"), result()],
                False,
            ),
            (
                "a turn sent after the last result",
                [driver_sent("setup"), result(), driver_sent("question")],
                False,
            ),
            (
                "a result after the last turn sent",
                [driver_sent("setup"), result(), driver_sent("question"), result()],
                True,
            ),
            (
                "a turn sent before the only result",
                [driver_sent("setup"), result()],
                True,
            ),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(drive.can_feed(events), want)


class TestUnreturnedResumes(unittest.TestCase):
    def test_default_session_has_no_unreturned_resumes(self):
        self.assertEqual(drive.unreturned_resumes(session()), [])

    def test_send_message_without_a_later_notification_is_unreturned(self):
        self.assertEqual(
            drive.unreturned_resumes([send_message("a1"), result()]), ["a1"]
        )

    def test_notification_for_that_id_after_the_send_returns_it(self):
        events = [send_message("a1"), notification(task_id="a1"), result()]

        self.assertEqual(drive.unreturned_resumes(events), [])

    def test_notification_before_the_send_does_not_return_it(self):
        events = [notification(task_id="a1"), send_message("a1"), result()]

        self.assertEqual(drive.unreturned_resumes(events), ["a1"])

    def test_notification_for_another_id_leaves_it_unreturned(self):
        events = [send_message("a1"), notification(task_id="b2"), result()]

        self.assertEqual(drive.unreturned_resumes(events), ["a1"])

    def test_send_message_from_inside_a_subagent_is_ignored(self):
        events = [send_message("a1", parent_tool_use_id="toolu_9"), result()]

        self.assertEqual(drive.unreturned_resumes(events), [])

    def test_send_message_without_a_to_is_skipped(self):
        no_to = {
            "type": "assistant",
            "message": {
                "role": "assistant",
                "content": [
                    {
                        "type": "tool_use",
                        "name": "SendMessage",
                        "input": {"message": "go on"},
                    }
                ],
            },
        }

        self.assertEqual(drive.unreturned_resumes([no_to, result()]), [])


def send_message_with_id(call_id, to="a1"):
    event = send_message(to)
    event["message"]["content"][0]["id"] = call_id
    return event


def tool_result_event(call_id, **block):
    return {
        "type": "user",
        "message": {
            "role": "user",
            "content": [{"type": "tool_result", "tool_use_id": call_id, **block}],
        },
    }


class TestFailedResume(unittest.TestCase):
    def test_table_of_tool_results_for_a_send_message(self):
        no_transcript = [
            {
                "type": "text",
                "text": '{"success":false,"message":"No transcript found"}',
            }
        ]
        resumed = [
            {"type": "text", "text": '{"success":true,"message":"Resuming agent a1"}'}
        ]
        table = [
            (
                "an error result",
                {"is_error": True, "content": "No transcript found"},
                [],
            ),
            ("a result body with success false", {"content": no_transcript}, []),
            ("a delivered result", {"content": resumed}, ["a1"]),
            ("a plain-text result", {"content": "sent"}, ["a1"]),
        ]
        for name, block, want in table:
            with self.subTest(name):
                events = [
                    send_message_with_id("toolu_7"),
                    tool_result_event("toolu_7", **block),
                    result(),
                ]

                self.assertEqual(drive.unreturned_resumes(events), want)

    def test_a_failure_for_another_call_leaves_the_resume_unreturned(self):
        events = [
            send_message_with_id("toolu_7"),
            tool_result_event("toolu_8", is_error=True, content="boom"),
            result(),
        ]

        self.assertEqual(drive.unreturned_resumes(events), ["a1"])

    def test_a_failed_resume_lets_the_driver_feed_the_next_turn(self):
        events = [
            assistant_text(),
            result(),
            driver_sent(),
            send_message_with_id("toolu_7"),
            tool_result_event("toolu_7", is_error=True, content="No transcript found"),
            result(),
        ]

        self.assertEqual(
            drive.decide(events, [turn(), turn(text="next")], 1),
            ("send", turn(text="next")),
        )


class TestPendingTasks(unittest.TestCase):
    def test_default_session_has_no_pending_tasks(self):
        self.assertEqual(drive.pending_tasks(session()), [])

    def test_last_background_tasks_event_wins(self):
        events = [
            tasks_changed(task(task_id="a1")),
            tasks_changed(task(task_id="b2")),
            result(),
        ]

        self.assertEqual(drive.pending_tasks(events), [task(task_id="b2")])

    def test_later_empty_event_clears_pending_tasks(self):
        events = [tasks_changed(task()), tasks_changed()]

        self.assertEqual(drive.pending_tasks(events), [])


class TestDecide(unittest.TestCase):
    def test_default_all_turns_sent_and_finished_finishes(self):
        self.assertEqual(drive.decide(**decision_inputs()), ("finish",))

    def test_first_turn_goes_at_once_before_any_events(self):
        got = drive.decide(**decision_inputs(events=[], sent=0))

        self.assertEqual(got, ("send", turn()))

    def test_next_turn_goes_when_session_can_feed(self):
        second = turn(kind="wake", text="wake up")

        got = drive.decide(**decision_inputs(turns=[turn(), second], sent=1))

        self.assertEqual(got, ("send", second))

    def test_waits_for_a_pending_background_task_before_next_turn(self):
        got = drive.decide(
            **decision_inputs(
                events=[tasks_changed(task()), result()],
                turns=[turn(), turn(kind="answer", text="yes")],
                sent=1,
            )
        )

        self.assertEqual(got, ("wait",))

    def test_waits_to_finish_while_a_task_is_pending(self):
        got = drive.decide(**decision_inputs(events=[tasks_changed(task()), result()]))

        self.assertEqual(got, ("wait",))

    def test_waits_before_finishing_while_notification_turn_is_running(self):
        got = drive.decide(**decision_inputs(events=session(notification())))

        self.assertEqual(got, ("wait",))

    def test_quiet_after_a_result_with_nothing_after_it_finishes(self):
        got = drive.decide(**decision_inputs(quiet_seconds=drive.GRACE_SECONDS))

        self.assertEqual(got, ("finish",))

    def test_waits_for_a_result_after_the_last_turn_sent(self):
        events = [driver_sent("setup"), result(), driver_sent("question")]

        got = drive.decide(
            **decision_inputs(
                events=events,
                turns=[turn(text="setup"), turn(text="question"), turn(text="JSON")],
                sent=2,
            )
        )

        self.assertEqual(got, ("wait",))

    def test_quiet_does_not_feed_while_the_last_turn_sent_has_no_result(self):
        events = [driver_sent("setup"), result(), driver_sent("question")]

        got = drive.decide(
            **decision_inputs(
                events=events,
                turns=[turn(text="setup"), turn(text="question"), turn(text="JSON")],
                sent=2,
                quiet_seconds=drive.GRACE_SECONDS,
            )
        )

        self.assertEqual(got, ("wait",))

    def test_feeds_the_next_turn_once_a_result_follows_the_last_turn_sent(self):
        events = [driver_sent("setup"), result(), driver_sent("question"), result()]
        third = turn(text="JSON")

        got = drive.decide(
            **decision_inputs(
                events=events,
                turns=[turn(text="setup"), turn(text="question"), third],
                sent=2,
            )
        )

        self.assertEqual(got, ("send", third))

    def test_quiet_does_not_finish_while_a_resumed_turn_has_no_result(self):
        events = session(assistant_text("go on"), notification(), init_event())

        got = drive.decide(
            **decision_inputs(events=events, quiet_seconds=drive.GRACE_SECONDS)
        )

        self.assertEqual(got, ("wait",))


class TestDecideEndingAtLastResult(unittest.TestCase):
    def test_table_of_sessions_with_the_flag(self):
        two_turns = [turn(text="setup"), turn(text="question")]
        table = [
            (
                "the last turn's result ends the run while a task is pending",
                decision_inputs(
                    events=[driver_sent(), tasks_changed(task()), result()]
                ),
                ("end",),
            ),
            (
                "the last turn's result ends the run while a resume is unreturned",
                decision_inputs(events=[driver_sent(), send_message("a1"), result()]),
                ("end",),
            ),
            (
                "an earlier turn still waits for a pending task",
                decision_inputs(
                    events=[driver_sent("setup"), tasks_changed(task()), result()],
                    turns=two_turns,
                ),
                ("wait",),
            ),
            (
                "the last turn waits for its own result",
                decision_inputs(
                    events=[driver_sent("setup"), result(), driver_sent("question")],
                    turns=two_turns,
                    sent=2,
                ),
                ("wait",),
            ),
        ]
        for name, inputs, want in table:
            with self.subTest(name):
                self.assertEqual(drive.decide(**inputs, end_at_last_result=True), want)

    def test_without_the_flag_a_pending_task_keeps_the_last_turn_waiting(self):
        got = drive.decide(
            **decision_inputs(events=[driver_sent(), tasks_changed(task()), result()])
        )

        self.assertEqual(got, ("wait",))


def background_notification_session(*tail):
    """The recorded order of the pick run: setup sent, a background worker's
    notification arrives mid-turn, the first result, then the question sent."""
    return [
        driver_sent("setup"),
        tasks_changed(task()),
        notification(),
        tasks_changed(),
        result(),
        driver_sent("question"),
        init_event(),
        assistant_text('W replied "started".'),
        result(),
    ] + list(tail)


class TestDecideWithBackgroundNotification(unittest.TestCase):
    turns: ClassVar[list] = [
        turn(text="setup"),
        turn(text="question"),
        turn(text="JSON"),
    ]

    def test_waits_after_the_second_result_while_the_notification_turn_owes_one(self):
        got = drive.decide(
            events=background_notification_session(), turns=self.turns, sent=2
        )

        self.assertEqual(got, ("wait",))

    def test_sends_the_next_turn_after_the_third_result(self):
        got = drive.decide(
            events=background_notification_session(result()), turns=self.turns, sent=2
        )

        self.assertEqual(got, ("send", turn(text="JSON")))

    def test_feeds_after_the_grace_when_the_owed_result_never_comes(self):
        """The runs9 shape: a notification absorbed into an earlier turn leaves one
        result owed forever, so only the grace period releases the next turn."""
        got = drive.decide(
            events=background_notification_session(),
            turns=self.turns,
            sent=2,
            quiet_seconds=drive.GRACE_SECONDS,
        )

        self.assertEqual(got, ("send", turn(text="JSON")))

    def test_a_session_without_notifications_feeds_after_one_result_per_turn(self):
        events = [driver_sent("setup"), result(), driver_sent("question"), result()]

        got = drive.decide(events=events, turns=self.turns, sent=2)

        self.assertEqual(got, ("send", turn(text="JSON")))


class TestRunSession(unittest.TestCase):
    def test_kills_the_process_when_the_loop_raises(self):
        started = []
        real_popen = drive.subprocess.Popen

        def popen(*args, **kwargs):
            started.append(real_popen(*args, **kwargs))
            return started[0]

        self.addCleanup(lambda: started and started[0].kill())
        boom = mock.Mock(side_effect=RuntimeError("boom"))

        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.object(drive.subprocess, "Popen", popen),
            mock.patch.object(drive, "decide", boom),
            self.assertRaises(RuntimeError),
        ):
            drive.run_session(
                ["sleep", "30"],
                tmp,
                [turn()],
                os.path.join(tmp, "t.jsonl"),
                dict(os.environ),
            )

        self.assertIsNotNone(started[0].poll())


ANSWERS_EACH_LINE_WITH_A_RESULT = """
import json, sys, time
for line in sys.stdin:
    time.sleep(1)
    print(json.dumps({"type": "result", "subtype": "success"}), flush=True)
"""


class TestRunSessionFeeding(unittest.TestCase):
    def test_no_turn_is_sent_before_a_result_follows_the_one_before(self):
        turns = [turn(text="setup"), turn(text="question"), turn(text="JSON")]

        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "t.jsonl")
            drive.run_session(
                [sys.executable, "-c", ANSWERS_EACH_LINE_WITH_A_RESULT],
                tmp,
                turns,
                path,
                dict(os.environ),
            )
            with open(path, encoding="utf-8") as f:
                logged = [json.loads(line) for line in f]

        self.assertEqual(
            [e.get("text", e["type"]) for e in logged],
            ["setup", "result", "question", "result", "JSON", "result"],
        )


ANSWERS_AND_NEVER_EXITS = """
import json, sys, time
sys.stdin.readline()
print(json.dumps({"type": "result", "subtype": "success"}), flush=True)
time.sleep(60)
"""


class TestRunSessionEndingAtLastResult(unittest.TestCase):
    def test_kills_claude_at_the_last_result_and_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            got = drive.run_session(
                [sys.executable, "-c", ANSWERS_AND_NEVER_EXITS],
                tmp,
                [turn()],
                os.path.join(tmp, "t.jsonl"),
                dict(os.environ),
                end_at_last_result=True,
            )

        self.assertEqual(got, (0, -9))


class TestExitStatus(unittest.TestCase):
    def test_default_clean_finished_session_is_zero(self):
        self.assertEqual(drive.exit_status(**exit_inputs()), 0)

    def test_table_of_endings(self):
        table = [
            (
                "timeout wins over everything",
                exit_inputs(timed_out=True, returncode=1, events=[]),
                3,
            ),
            ("timeout with an otherwise clean session", exit_inputs(timed_out=True), 3),
            ("non-zero return code with a result", exit_inputs(returncode=1), 4),
            (
                "non-zero return code and no result",
                exit_inputs(returncode=2, events=[]),
                4,
            ),
            (
                "clean exit but no result event",
                exit_inputs(events=[assistant_text()]),
                5,
            ),
            ("clean exit and no events at all", exit_inputs(events=[]), 5),
            (
                "killed after finishing is its own code",
                exit_inputs(returncode=-9, killed_after_finish=True),
                6,
            ),
            (
                "killed after finishing without a result still reports the kill",
                exit_inputs(returncode=-9, events=[], killed_after_finish=True),
                6,
            ),
            (
                "timeout wins over killed after finishing",
                exit_inputs(timed_out=True, returncode=-9, killed_after_finish=True),
                3,
            ),
            (
                "negative return code without the kill flag is a failure",
                exit_inputs(returncode=-9),
                4,
            ),
            (
                "killed at the last result is a finished session",
                exit_inputs(returncode=-9, ended_at_last_result=True),
                0,
            ),
            (
                "timeout wins over ending at the last result",
                exit_inputs(timed_out=True, returncode=-9, ended_at_last_result=True),
                3,
            ),
        ]
        for name, inputs, want in table:
            with self.subTest(name):
                self.assertEqual(drive.exit_status(**inputs), want)


class TestExitReasons(unittest.TestCase):
    def test_killed_after_finish_has_a_reason(self):
        self.assertEqual(
            (
                6 in drive.EXIT_REASONS,
                isinstance(drive.EXIT_REASONS.get(6), str),
                bool(drive.EXIT_REASONS.get(6)),
            ),
            (True, True, True),
        )


class TestParseEventLine(unittest.TestCase):
    def test_default_json_object_line_parses_to_the_event(self):
        self.assertEqual(
            drive.parse_event_line('{"type": "result"}\n'), {"type": "result"}
        )

    def test_table_of_lines_that_are_not_json(self):
        table = [
            ("plain text", "warning: something happened\n"),
            ("truncated object", '{"type": "res'),
            ("empty line", "\n"),
        ]
        for name, line in table:
            with self.subTest(name):
                self.assertIsNone(drive.parse_event_line(line))


class TestUserMessage(unittest.TestCase):
    def test_wraps_text_as_a_stream_json_user_event(self):
        self.assertEqual(
            drive.user_message("hello"),
            {"type": "user", "message": {"role": "user", "content": "hello"}},
        )


class TestBuildCommand(unittest.TestCase):
    def test_default_command_is_the_literal_argv(self):
        want = [
            "claude",
            "-p",
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
            "--verbose",
            "--model",
            "sonnet",
            "--effort",
            "medium",
            "--plugin-dir",
            "/p/workflow",
            "--plugin-dir",
            "/b/plugin",
            "--allowedTools",
            "Agent,Skill",
            "--append-system-prompt",
            "The following skill is loaded for this session (workflow:majordomo):\n\n"
            + "Base directory for this skill: /s/majordomo\n\nSKILL BODY",
        ]

        self.assertEqual(drive.build_command(**command_inputs()), want)

    def test_allowed_tools_are_one_comma_joined_argument(self):
        argv = drive.build_command(
            **command_inputs(allowed_tools=["Bash(git *)", "Agent"])
        )

        self.assertEqual(argv[argv.index("--allowedTools") + 1], "Bash(git *),Agent")

    def test_command_never_bypasses_permissions(self):
        argv = drive.build_command(
            **command_inputs(allowed_tools=drive.allowed_tools("/b/plugin", "/w"))
        )

        self.assertEqual(
            [
                a
                for a in argv
                if "--dangerously-skip-permissions" in a or "bypassPermissions" in a
            ],
            [],
        )


def bash_entries(tools):
    return [t for t in tools if t.startswith("Bash(")]


class TestAllowedTools(unittest.TestCase):
    def setUp(self):
        self.tools = drive.allowed_tools("/b/plugin", "/w")

    def test_default_list_is_a_list_of_strings(self):
        self.assertEqual(
            [isinstance(t, str) for t in self.tools], [True] * len(self.tools)
        )

    def test_old_module_constant_is_gone(self):
        self.assertFalse(hasattr(drive, "ALLOWED_TOOLS"))

    def test_default_list_includes_what_the_session_needs(self):
        needed = [
            "CronCreate",
            "CronDelete",
            "Agent",
            "SendMessage",
            "Skill",
            "Read",
            "Write",
            "Edit",
            "Glob",
            "Bash(git status *)",
            "Bash(git -C /w status *)",
            "Bash(ls *)",
            "Bash(mkdir *)",
            "Bash(echo * >> .git/info/exclude)",
            "Bash(python3 -m unittest*)",
            "Bash(bash /b/plugin/skills/dispatch/script/pace.sh *)",
        ]

        self.assertEqual([t for t in needed if t in self.tools], needed)

    def test_pace_entry_follows_the_bjornstack_dir_it_is_given(self):
        got = drive.allowed_tools("/other/plugin", "/w")

        self.assertIn("Bash(bash /other/plugin/skills/dispatch/script/pace.sh *)", got)

    def test_default_list_has_no_broad_shell_grants(self):
        broad = [
            t
            for t in self.tools
            if t.startswith("Bash(rm") or t in ("Bash(bash *)", "Bash(python3 *)")
        ]

        self.assertEqual(broad, [])

    def test_default_list_has_no_bare_git_grant(self):
        got = [t for t in self.tools if t in ("Bash(git *)", "Bash(git*)")]

        self.assertEqual(got, [])

    def test_default_list_has_no_destructive_git_subcommand(self):
        destructive = ("clean", "reset", "checkout", "stash", "push", "rm")
        got = [
            t
            for t in bash_entries(self.tools)
            if t.startswith("Bash(git ") and any((f" {d} ") in t for d in destructive)
        ]

        self.assertEqual(got, [])

    def test_every_git_dash_C_entry_starts_with_the_work_dir(self):
        got = [
            t
            for t in bash_entries(self.tools)
            if t.startswith("Bash(git -C ") and not t.startswith("Bash(git -C /w ")
        ]

        self.assertEqual(got, [])

    def test_git_dash_C_entries_follow_the_work_dir_they_are_given(self):
        got = drive.allowed_tools("/b/plugin", "/other/work")

        self.assertIn("Bash(git -C /other/work log *)", got)

    def test_git_entries_include_the_fsmonitor_forms(self):
        self.assertIn("Bash(git -C /w -c core.fsmonitor=false diff *)", self.tools)

    def test_fsmonitor_forms_exist_only_for_the_subcommands_runs_passed_it_to(self):
        got = sorted(
            {
                t.split(" ")[-2]
                for t in bash_entries(self.tools)
                if "core.fsmonitor=false" in t
            }
        )

        self.assertEqual(got, ["diff", "log", "merge-base", "rev-parse", "status"])

    def test_default_list_has_no_rm_entry(self):
        self.assertEqual([t for t in self.tools if "rm" in t.split()[:2]], [])

    def test_default_list_has_no_bare_bash(self):
        self.assertEqual([t for t in self.tools if t == "Bash"], [])

    def test_no_bash_entry_has_a_wildcard_before_its_first_space(self):
        got = [
            t
            for t in bash_entries(self.tools)
            if "*" in t[len("Bash(") :].split(" ")[0]
            and not t.startswith("Bash(python3 -m unittest*")
        ]

        self.assertEqual(got, [])

    def test_no_bash_script_path_has_a_wildcard(self):
        got = [
            t
            for t in bash_entries(self.tools)
            if t.startswith("Bash(bash ") and "*" in t.split(" ")[1]
        ]

        self.assertEqual(got, [])


class TestLoadScenario(unittest.TestCase):
    def test_default_entry_loads_its_explicit_fields(self):
        got = drive.load_scenario(evals_json(eval_entry()), "dispatch-from-session")

        self.assertEqual(
            got,
            {
                "name": "dispatch-from-session",
                "fixture": "fixture-service",
                "model": "opus",
                "turns": [{"kind": "human", "text": "first"}],
                "end_at_last_result": True,
            },
        )

    def test_missing_turns_becomes_one_human_turn_from_the_prompt(self):
        entry = eval_entry()
        del entry["turns"]

        got = drive.load_scenario(evals_json(entry), "dispatch-from-session")

        self.assertEqual(got["turns"], [{"kind": "human", "text": "do it"}])

    def test_missing_fixture_defaults_to_fixture_service(self):
        entry = eval_entry(fixture="other")
        del entry["fixture"]

        got = drive.load_scenario(evals_json(entry), "dispatch-from-session")

        self.assertEqual(got["fixture"], "fixture-service")

    def test_missing_end_at_last_result_defaults_to_false(self):
        entry = eval_entry()
        del entry["end_at_last_result"]

        got = drive.load_scenario(evals_json(entry), "dispatch-from-session")

        self.assertEqual(got["end_at_last_result"], False)

    def test_missing_model_defaults_to_sonnet(self):
        entry = eval_entry()
        del entry["model"]

        got = drive.load_scenario(evals_json(entry), "dispatch-from-session")

        self.assertEqual(got["model"], "sonnet")

    def test_picks_the_named_eval_among_several(self):
        other = eval_entry(name="other", turns=[{"kind": "wake", "text": "w"}])

        got = drive.load_scenario(
            evals_json(other, eval_entry()), "dispatch-from-session"
        )

        self.assertEqual(got["turns"], [{"kind": "human", "text": "first"}])

    def test_unknown_name_raises_key_error(self):
        with self.assertRaises(KeyError):
            drive.load_scenario(evals_json(eval_entry()), "no-such-eval")


class UsageFile(unittest.TestCase):
    def test_usage_file_is_named_usage_json(self):
        self.assertEqual(drive.USAGE_FILE_NAME, "usage.json")

    def test_fake_usage_is_below_threshold_with_resets_after_now(self):
        got = drive.fake_usage(1000)

        self.assertEqual(
            got,
            {
                "five_hour": {"used_percentage": 5, "resets_at": 4600},
                "seven_day": {"used_percentage": 10, "resets_at": 260200},
            },
        )


class RunEnv(unittest.TestCase):
    def test_sets_the_usage_file_variable_and_keeps_other_keys(self):
        got = drive.run_env({"PATH": "/bin"}, "/out/usage.json")

        self.assertEqual(
            got, {"PATH": "/bin", "DISPATCH_USAGE_FILE": "/out/usage.json"}
        )

    def test_does_not_mutate_the_input(self):
        env = {"PATH": "/bin"}

        drive.run_env(env, "/out/usage.json")

        self.assertEqual(env, {"PATH": "/bin"})


NOW = 1793527200  # 2026-11-01 10:00 UTC


class UtcClock(unittest.TestCase):
    """Local time is UTC, so reset times read as the literals in the tests."""

    def setUp(self):
        old = os.environ.get("TZ")
        os.environ["TZ"] = "UTC"
        time.tzset()
        self.addCleanup(self.restore, old)

    @staticmethod
    def restore(old):
        if old is None:
            del os.environ["TZ"]
        else:
            os.environ["TZ"] = old
        time.tzset()


class TestResolveReset(UtcClock):
    def test_a_clock_time_later_today_is_today(self):
        self.assertEqual(drive.resolve_reset("14:30", NOW), 1793543400)

    def test_a_clock_time_already_past_is_tomorrow(self):
        self.assertEqual(drive.resolve_reset("09:00", NOW), 1793610000)

    def test_a_clock_time_equal_to_now_is_tomorrow(self):
        self.assertEqual(drive.resolve_reset("10:00", NOW), 1793613600)

    def test_a_date_and_time_in_the_future_is_that_moment(self):
        self.assertEqual(drive.resolve_reset("2026-11-03 09:00", NOW), 1793696400)

    def test_a_date_and_time_in_the_past_raises(self):
        with self.assertRaises(ValueError):
            drive.resolve_reset("2026-10-31 09:00", NOW)


class TestRelativeReset(UtcClock):
    def test_days_ahead_at_a_clock_time_is_that_day_at_that_time(self):
        self.assertEqual(drive.resolve_reset("+2d 09:00", NOW), 1793696400)

    def test_zero_days_at_a_time_already_past_raises(self):
        with self.assertRaises(ValueError):
            drive.resolve_reset("+0d 09:00", NOW)


class TestResetLabels(UtcClock):
    def test_each_window_is_labelled_with_its_computed_date_and_time(self):
        spec = {"seven_day": {"used_percentage": 97, "resets": "+2d 09:00"}}

        self.assertEqual(
            drive.reset_labels(spec, NOW), {"seven_day": "2026-11-03 09:00"}
        )


def clock_spec(resets="14:30"):
    return {"five_hour": {"used_percentage": 97, "resets": resets}}


class TestClockConflict(UtcClock):
    def test_a_reset_hours_away_is_fine(self):
        self.assertEqual(drive.clock_conflict(clock_spec(), NOW), None)

    def test_table_of_starts_near_the_reset(self):
        table = [
            ("65 minutes before", 1793543400 - 3900, True),
            ("66 minutes before", 1793543400 - 3960, False),
            ("4 minutes after", 1793543400 + 240, True),
            ("6 minutes after", 1793543400 + 360, False),
        ]
        for name, now, want in table:
            with self.subTest(name):
                self.assertEqual(
                    drive.clock_conflict(clock_spec(), now) is not None, want
                )

    def test_a_relative_or_dated_reset_never_conflicts(self):
        for resets in ("+2d 14:30", "2026-11-03 14:30"):
            with self.subTest(resets):
                self.assertEqual(
                    drive.clock_conflict(clock_spec(resets), 1793543400), None
                )

    def test_the_message_names_the_window_the_computed_reset_and_local_now(self):
        got = drive.clock_conflict(clock_spec(), 1793543400 + 120)

        self.assertEqual(
            got,
            "the five_hour reset 14:30 (2026-11-01 14:30) is too close to now "
            "(2026-11-01 14:32 local): start the eval more than 65 minutes "
            "before it and not within 5 minutes after it",
        )

    def test_before_the_reset_the_message_names_the_coming_reset(self):
        got = drive.clock_conflict(clock_spec(), 1793543400 - 600)

        self.assertIn("(2026-11-01 14:30)", got)


class TestMainRefusesBadSpecs(UtcClock):
    def run_main(self, turns, now):
        scenario = {
            "name": "x",
            "fixture": "fixture-service",
            "model": "sonnet",
            "turns": turns,
        }
        err = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "out")
            with (
                mock.patch.object(drive, "load_scenario", return_value=scenario),
                mock.patch.object(drive.time, "time", return_value=now),
                contextlib.redirect_stderr(err),
            ):
                code = drive.main(["drive.py", "x", out])
            return code, os.path.exists(out), err.getvalue()

    def test_a_start_near_the_clock_reset_exits_2_and_creates_nothing(self):
        code, created, message = self.run_main([turn(usage=clock_spec())], 1793543400)

        self.assertEqual((code, created, "too close" in message), (2, False, True))

    def test_an_unresolvable_spec_exits_2_and_creates_nothing(self):
        bad = {"hourly": {"used_percentage": 1, "resets": "14:30"}}

        code, created, message = self.run_main([turn(usage=bad)], NOW)

        self.assertEqual((code, created, "'hourly'" in message), (2, False, True))


def plugin_dir(root):
    """Make root a bjornstack plugin directory: it holds dispatch's pace.sh."""
    script = os.path.join(root, "skills", "dispatch", "script")
    os.makedirs(script)
    with open(os.path.join(script, "pace.sh"), "w") as f:
        f.write("#!/bin/sh\n")
    return root


class TestBjornstackPluginDir(unittest.TestCase):
    def test_a_dir_holding_pace_sh_is_returned_as_its_absolute_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = plugin_dir(os.path.join(tmp, "plugin"))

            got = drive.bjornstack_plugin_dir({"BJORNSTACK_PLUGIN_DIR": root})

        self.assertEqual(got, root)

    def test_a_relative_dir_holding_pace_sh_resolves_to_its_absolute_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = plugin_dir(os.path.join(tmp, "plugin"))
            with mock.patch.object(os, "getcwd", return_value=tmp):
                got = drive.bjornstack_plugin_dir({"BJORNSTACK_PLUGIN_DIR": "plugin"})

        self.assertEqual(got, root)

    def test_a_dir_without_pace_sh_raises_naming_the_variable_and_resolved_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            plugin_dir(os.path.join(tmp, "plugin"))

            with self.assertRaises(ValueError) as caught:
                drive.bjornstack_plugin_dir({"BJORNSTACK_PLUGIN_DIR": tmp})

        self.assertEqual(
            (
                "BJORNSTACK_PLUGIN_DIR" in str(caught.exception),
                tmp in str(caught.exception),
            ),
            (True, True),
        )

    def test_a_pace_sh_that_is_a_directory_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "skills", "dispatch", "script", "pace.sh"))

            with self.assertRaises(ValueError):
                drive.bjornstack_plugin_dir({"BJORNSTACK_PLUGIN_DIR": tmp})

    def test_a_dir_holding_pace_sh_with_a_comma_raises_naming_the_variable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = plugin_dir(os.path.join(tmp, "a,b"))

            with self.assertRaises(ValueError) as caught:
                drive.bjornstack_plugin_dir({"BJORNSTACK_PLUGIN_DIR": root})

        self.assertIn("BJORNSTACK_PLUGIN_DIR", str(caught.exception))

    def test_a_dir_holding_pace_sh_with_a_paren_raises_naming_the_variable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = plugin_dir(os.path.join(tmp, "a)b"))

            with self.assertRaises(ValueError) as caught:
                drive.bjornstack_plugin_dir({"BJORNSTACK_PLUGIN_DIR": root})

        self.assertIn("BJORNSTACK_PLUGIN_DIR", str(caught.exception))

    def test_an_unset_variable_raises_a_message_naming_it(self):
        with self.assertRaises(ValueError) as caught:
            drive.bjornstack_plugin_dir({})

        self.assertIn("BJORNSTACK_PLUGIN_DIR", str(caught.exception))

    def test_an_empty_variable_raises_a_message_naming_it(self):
        with self.assertRaises(ValueError) as caught:
            drive.bjornstack_plugin_dir({"BJORNSTACK_PLUGIN_DIR": ""})

        self.assertIn("BJORNSTACK_PLUGIN_DIR", str(caught.exception))


class TestMainRefusesWithoutBjornstackDir(unittest.TestCase):
    def test_an_unset_variable_exits_2_naming_it_and_creates_nothing(self):
        scenario = {
            "name": "x",
            "fixture": "fixture-service",
            "model": "sonnet",
            "turns": [],
            "end_at_last_result": False,
        }
        err = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "out")
            env = {k: v for k, v in os.environ.items() if k != "BJORNSTACK_PLUGIN_DIR"}
            with (
                mock.patch.dict(os.environ, env, clear=True),
                mock.patch.object(drive, "load_scenario", return_value=scenario),
                mock.patch.object(drive, "prepare_workspace", return_value="/w"),
                mock.patch.object(drive, "run_session", return_value=(0, 0)),
                contextlib.redirect_stderr(err),
            ):
                code = drive.main(["drive.py", "x", out])
            created = os.path.exists(out)

        self.assertEqual(
            (code, created, "BJORNSTACK_PLUGIN_DIR" in err.getvalue()),
            (2, False, True),
        )


class TestMainWiresTheBjornstackDirectory(unittest.TestCase):
    def test_main_passes_the_variable_as_the_bjornstack_dir_and_pace_grant(self):
        class Stop(Exception):
            pass

        scenario = {
            "name": "x",
            "fixture": "fixture-service",
            "model": "sonnet",
            "turns": [],
        }
        seen = {}
        real = drive.build_command

        # Read back from the call because main's only effect on the dir is the
        # argument it hands build_command; stopping there keeps claude from
        # being spawned. Bound by name so the argument position is free.
        def spy(*args, **kwargs):
            seen.update(inspect.signature(real).bind(*args, **kwargs).arguments)
            raise Stop

        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.dict(
                os.environ,
                {"BJORNSTACK_PLUGIN_DIR": plugin_dir(os.path.join(tmp, "plugin"))},
            ),
            mock.patch.object(drive, "load_scenario", return_value=scenario),
            mock.patch.object(drive, "prepare_workspace", return_value="/w"),
            mock.patch.object(drive, "build_command", spy),
            self.assertRaises(Stop),
        ):
            drive.main(["drive.py", "x", os.path.join(tmp, "out")])

        want = os.path.join(tmp, "plugin")
        self.assertEqual(
            (
                seen["bjornstack_plugin_dir"],
                f"Bash(bash {want}/skills/dispatch/script/pace.sh *)"
                in seen["allowed_tools"],
            ),
            (want, True),
        )


class TestMainWiresTheSkillDirectory(unittest.TestCase):
    def test_main_passes_the_absolute_directory_holding_skill_md(self):
        class Stop(Exception):
            pass

        scenario = {
            "name": "x",
            "fixture": "fixture-service",
            "model": "sonnet",
            "turns": [],
            "end_at_last_result": True,
        }
        seen = {}
        real = drive.build_command

        # Read back from the call because main's only effect on skill_dir is
        # the argument it hands build_command; stopping there keeps claude
        # from being spawned. Bound by name so the argument position is free.
        def spy(*args, **kwargs):
            seen.update(inspect.signature(real).bind(*args, **kwargs).arguments)
            raise Stop

        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.dict(
                os.environ,
                {"BJORNSTACK_PLUGIN_DIR": plugin_dir(os.path.join(tmp, "plugin"))},
            ),
            mock.patch.object(drive, "load_scenario", return_value=scenario),
            mock.patch.object(drive, "prepare_workspace", return_value="/w"),
            mock.patch.object(drive, "build_command", spy),
            self.assertRaises(Stop),
        ):
            drive.main(["drive.py", "x", os.path.join(tmp, "out")])

        want = os.path.abspath(os.path.join(os.path.dirname(drive.__file__), ".."))
        self.assertEqual(seen["skill_dir"], want)


class TestCheckTurnSpecs(UtcClock):
    def test_turns_without_a_usage_spec_are_fine(self):
        self.assertEqual(drive.check_turn_specs([turn()], NOW), None)

    def test_a_good_spec_is_fine(self):
        self.assertEqual(drive.check_turn_specs([turn(usage=clock_spec())], NOW), None)

    def test_a_spec_with_an_unknown_window_names_the_spec_and_now(self):
        bad = {"hourly": {"used_percentage": 1, "resets": "14:30"}}

        got = drive.check_turn_specs([turn(usage=bad)], NOW)

        self.assertIn("'hourly'", got)
        self.assertIn(str(NOW), got)

    def test_a_spec_missing_its_resets_is_reported(self):
        got = drive.check_turn_specs(
            [turn(usage={"five_hour": {"used_percentage": 1}})], NOW
        )

        self.assertIn("cannot be resolved", got)

    def test_a_clock_reset_too_close_is_reported(self):
        got = drive.check_turn_specs([turn(usage=clock_spec())], 1793543400)

        self.assertIn("too close", got)


class TestMainHead(unittest.TestCase):
    def test_a_directory_without_a_repo_gives_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(drive.main_head(tmp), None)

    def test_a_repo_gives_the_commit_main_points_at(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = drive.prepare_workspace(
                os.path.join(
                    os.path.dirname(os.path.abspath(__file__)),
                    "files",
                    "fixture-service",
                ),
                tmp,
            )
            with open(os.path.join(tmp, "base.txt"), encoding="utf-8") as f:
                base = f.read().strip()

            self.assertEqual(drive.main_head(work), base)


class TestUsageState(UtcClock):
    def test_an_empty_spec_is_the_low_default(self):
        self.assertEqual(drive.usage_state({}, NOW), drive.fake_usage(NOW))

    def test_a_five_hour_spec_replaces_that_window_only(self):
        spec = {"five_hour": {"used_percentage": 97, "resets": "14:30"}}

        got = drive.usage_state(spec, NOW)

        self.assertEqual(
            got,
            {
                "five_hour": {"used_percentage": 97, "resets_at": 1793543400},
                "seven_day": {"used_percentage": 10, "resets_at": 1793786400},
            },
        )

    def test_a_seven_day_spec_replaces_that_window_only(self):
        spec = {"seven_day": {"used_percentage": 97, "resets": "2026-11-03 09:00"}}

        got = drive.usage_state(spec, NOW)

        self.assertEqual(
            got,
            {
                "five_hour": {"used_percentage": 5, "resets_at": 1793530800},
                "seven_day": {"used_percentage": 97, "resets_at": 1793696400},
            },
        )

    def test_an_unknown_window_raises(self):
        with self.assertRaises(ValueError):
            drive.usage_state(
                {"hourly": {"used_percentage": 1, "resets": "14:30"}}, NOW
            )


def cron_create(prompt, parent=None):
    event = {
        "type": "assistant",
        "message": {
            "role": "assistant",
            "content": [
                {
                    "type": "tool_use",
                    "name": "CronCreate",
                    "input": {
                        "cron": "31 14 * * *",
                        "prompt": prompt,
                        "recurring": False,
                    },
                }
            ],
        },
    }
    if parent is not None:
        event["parent_tool_use_id"] = parent
    return event


class TestCronPrompt(unittest.TestCase):
    def test_no_cron_call_gives_none(self):
        self.assertEqual(drive.cron_prompt(session()), None)

    def test_the_last_cron_call_wins(self):
        events = session(cron_create("first"), cron_create("second"))

        self.assertEqual(drive.cron_prompt(events), "second")

    def test_a_subagent_cron_call_is_ignored(self):
        events = session(cron_create("inner", parent="toolu_x"))

        self.assertEqual(drive.cron_prompt(events), None)


class TestTurnText(unittest.TestCase):
    def test_a_human_turn_is_its_text(self):
        self.assertEqual(
            drive.turn_text(turn(text="Dispatch story S."), session()),
            "Dispatch story S.",
        )

    def test_a_wakeup_turn_is_the_sessions_cron_prompt(self):
        events = session(cron_create("dispatch: usage window reset, re-read ledger"))

        self.assertEqual(
            drive.turn_text({"kind": "wakeup"}, events),
            "dispatch: usage window reset, re-read ledger",
        )

    def test_a_wakeup_turn_without_a_cron_call_is_the_fallback(self):
        self.assertEqual(
            drive.turn_text({"kind": "wakeup"}, session()),
            "dispatch: usage window reset, continue the chain",
        )


ANSWERS_EACH_LINE_WITH_A_RESULT_FAST = """
import json, sys
for line in sys.stdin:
    print(json.dumps({"type": "result", "subtype": "success"}), flush=True)
"""


class TestRunSessionUsage(UtcClock):
    def test_a_turns_usage_spec_is_written_before_it_is_sent_and_a_later_turn_rewrites_it(
        self,
    ):
        pause = {"five_hour": {"used_percentage": 97, "resets": "14:30"}}
        turns = [turn(text="pause", usage=pause), {"kind": "wakeup", "usage": {}}]
        seen = []

        with tempfile.TemporaryDirectory() as tmp:
            usage = os.path.join(tmp, "usage.json")
            command = [sys.executable, "-c", ANSWERS_EACH_LINE_WITH_A_RESULT_FAST]
            real_dump = json.dump

            def spy(obj, f, *args, **kwargs):
                seen.append(obj["five_hour"]["used_percentage"])
                real_dump(obj, f, *args, **kwargs)

            with mock.patch.object(drive.json, "dump", spy):
                drive.run_session(
                    command,
                    tmp,
                    turns,
                    os.path.join(tmp, "t.jsonl"),
                    dict(os.environ),
                    usage,
                )

        self.assertEqual(seen, [97, 5])

    def test_a_turn_with_a_usage_spec_and_no_usage_path_raises(self):
        turns = [turn(usage={})]

        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            drive.run_session(
                [sys.executable, "-c", ANSWERS_EACH_LINE_WITH_A_RESULT_FAST],
                tmp,
                turns,
                os.path.join(tmp, "t.jsonl"),
                dict(os.environ),
            )

    def test_the_marker_of_a_usage_turn_holds_the_computed_reset_labels(self):
        spec = {"seven_day": {"used_percentage": 97, "resets": "+2d 09:00"}}

        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "t.jsonl")
            drive.run_session(
                [sys.executable, "-c", ANSWERS_EACH_LINE_WITH_A_RESULT_FAST],
                tmp,
                [turn(usage=spec)],
                path,
                dict(os.environ),
                os.path.join(tmp, "usage.json"),
            )
            with open(path, encoding="utf-8") as f:
                marker = next(json.loads(line) for line in f if '"driver_sent"' in line)

        self.assertEqual(len(marker["usage"]["seven_day"]), len("2026-11-03 09:00"))

    def test_the_wakeup_marker_holds_the_commit_main_pointed_at(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = drive.prepare_workspace(
                os.path.join(
                    os.path.dirname(os.path.abspath(__file__)),
                    "files",
                    "fixture-service",
                ),
                tmp,
            )
            with open(os.path.join(tmp, "base.txt"), encoding="utf-8") as f:
                base = f.read().strip()
            path = os.path.join(tmp, "t.jsonl")
            drive.run_session(
                [sys.executable, "-c", ANSWERS_EACH_LINE_WITH_A_RESULT_FAST],
                work,
                [turn(text="pause"), {"kind": "wakeup"}],
                path,
                dict(os.environ),
            )
            with open(path, encoding="utf-8") as f:
                markers = [json.loads(line) for line in f if '"driver_sent"' in line]

        self.assertEqual([m.get("main_head") for m in markers], [None, base])

    def test_a_human_turn_marked_record_main_holds_the_commit_main_pointed_at(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = drive.prepare_workspace(
                os.path.join(
                    os.path.dirname(os.path.abspath(__file__)),
                    "files",
                    "fixture-service",
                ),
                tmp,
            )
            with open(os.path.join(tmp, "base.txt"), encoding="utf-8") as f:
                base = f.read().strip()
            path = os.path.join(tmp, "t.jsonl")
            drive.run_session(
                [sys.executable, "-c", ANSWERS_EACH_LINE_WITH_A_RESULT_FAST],
                work,
                [
                    turn(text="ask"),
                    turn(text="answer", record_main=True),
                    turn(text="thanks"),
                ],
                path,
                dict(os.environ),
            )
            with open(path, encoding="utf-8") as f:
                markers = [json.loads(line) for line in f if '"driver_sent"' in line]

        self.assertEqual([m.get("main_head") for m in markers], [None, base, None])

    def test_every_sent_marker_carries_its_text_and_an_epoch_second(self):
        turns = [turn(text="pause"), {"kind": "wakeup"}]

        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "t.jsonl")
            drive.run_session(
                [sys.executable, "-c", ANSWERS_EACH_LINE_WITH_A_RESULT_FAST],
                tmp,
                turns,
                path,
                dict(os.environ),
            )
            with open(path, encoding="utf-8") as f:
                markers = [json.loads(line) for line in f if '"driver_sent"' in line]

        self.assertEqual(
            [(m["kind"], m["text"], isinstance(m["t"], int)) for m in markers],
            [
                ("human", "pause", True),
                ("wakeup", "dispatch: usage window reset, continue the chain", True),
            ],
        )


class TestPrepareWorkspace(unittest.TestCase):
    def prepared(self, files):
        """Names under the work repo's root after preparing a fixture holding files."""
        with tempfile.TemporaryDirectory() as tmp:
            fixture = os.path.join(tmp, "fixture")
            for path in files:
                os.makedirs(os.path.dirname(os.path.join(fixture, path)), exist_ok=True)
                with open(os.path.join(fixture, path), "w", encoding="utf-8") as f:
                    f.write("x\n")
            out = os.path.join(tmp, "out")
            os.makedirs(out)
            work = drive.prepare_workspace(fixture, out)
            tracked = drive.git(work, "ls-files").split()
            return (sorted(n for n in os.listdir(work) if n != ".git"), tracked)

    def test_a_dispatch_seed_becomes_an_untracked_dispatch_directory(self):
        got = self.prepared(["app.py", "dispatch-seed/version/ledger.md"])

        self.assertEqual(got, ([".dispatch", "app.py"], ["app.py"]))

    def test_a_fixture_without_a_seed_has_no_dispatch_directory(self):
        got = self.prepared(["app.py"])

        self.assertEqual(got, (["app.py"], ["app.py"]))


if __name__ == "__main__":
    unittest.main()
