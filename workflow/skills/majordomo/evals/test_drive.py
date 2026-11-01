"""Solitary tests of drive.py, the pure part of the stream-json eval driver.

Layer: pure functions only, no mocks. State factories are module-local
(overrides functions); events are plain dicts in the real stream-json shape.
"""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

import drive


def result(**overrides):
    return {"type": "result", "subtype": "success", **overrides}


def task(**overrides):
    return {"task_id": "a1", "task_type": "local_agent",
            "subagent_type": "workflow:scout", "description": "look", **overrides}


def tasks_changed(*tasks):
    return {"type": "system", "subtype": "background_tasks_changed", "tasks": list(tasks)}


def notification(**overrides):
    return {"type": "system", "subtype": "task_notification",
            "task_id": "a1", "status": "completed", **overrides}


def assistant_text(text="hello"):
    return {"type": "assistant", "message": {"role": "assistant",
            "content": [{"type": "text", "text": text}]}}


def send_message(to="a1", **overrides):
    return {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "name": "SendMessage", "input": {"to": to, "message": "go on"}}]},
        **overrides}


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
    return {"id": 9, "name": "dispatch-to-runner", "prompt": "do it",
            "fixture": "fixture-service", "model": "opus",
            "turns": [{"kind": "human", "text": "first"}], **overrides}


def evals_json(*entries):
    return json.dumps({"skill_name": "majordomo", "evals": list(entries)})


def exit_inputs(**overrides):
    """Arguments of exit_status(). Default: clean exit, result seen, no timeout."""
    return {"returncode": 0, "events": session(), "timed_out": False, **overrides}


def command_inputs(**overrides):
    return {"model": "sonnet", "plugin_dir": "/p/workflow",
            "skill_text": "SKILL BODY", "allowed_tools": ["Agent", "Skill"], **overrides}


class TestCanFeed(unittest.TestCase):
    def test_default_finished_session_can_feed(self):
        self.assertEqual(drive.can_feed(session()), True)

    def test_table_of_sessions(self):
        table = [
            ("no events yet", [], False),
            ("result while a background task is pending",
             [tasks_changed(task()), result()], False),
            ("result then a task notification with tasks already emptied",
             [tasks_changed(task()), result(), tasks_changed(), notification()], False),
            ("result then assistant text of a notification turn",
             session(assistant_text("agent done")), False),
            ("result then a user event",
             session(user_event()), False),
            ("result with no tasks at all", [result()], True),
            ("second result after the notification turn",
             [tasks_changed(task()), result(), tasks_changed(), notification(),
              assistant_text("agent done"), result()], True),
            ("assistant text but no result yet", [assistant_text()], False),
            ("resumed runner never reported back", [send_message("a1"), result()], False),
            ("resumed runner reported back",
             [send_message("a1"), notification(task_id="a1"), result()], True),
            ("a different task reported back",
             [send_message("a1"), notification(task_id="b2"), result()], False),
            ("a turn sent after the last result",
             [driver_sent("setup"), result(), driver_sent("question")], False),
            ("a result after the last turn sent",
             [driver_sent("setup"), result(), driver_sent("question"), result()], True),
            ("a turn sent before the only result", [driver_sent("setup"), result()], True),
        ]
        for name, events, want in table:
            with self.subTest(name):
                self.assertEqual(drive.can_feed(events), want)


class TestUnreturnedResumes(unittest.TestCase):
    def test_default_session_has_no_unreturned_resumes(self):
        self.assertEqual(drive.unreturned_resumes(session()), [])

    def test_send_message_without_a_later_notification_is_unreturned(self):
        self.assertEqual(drive.unreturned_resumes([send_message("a1"), result()]), ["a1"])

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
        no_to = {"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "name": "SendMessage", "input": {"message": "go on"}}]}}

        self.assertEqual(drive.unreturned_resumes([no_to, result()]), [])


class TestPendingTasks(unittest.TestCase):
    def test_default_session_has_no_pending_tasks(self):
        self.assertEqual(drive.pending_tasks(session()), [])

    def test_last_background_tasks_event_wins(self):
        events = [tasks_changed(task(task_id="a1")), tasks_changed(task(task_id="b2")), result()]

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
        got = drive.decide(**decision_inputs(
            events=[tasks_changed(task()), result()],
            turns=[turn(), turn(kind="answer", text="yes")], sent=1))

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

        got = drive.decide(**decision_inputs(
            events=events, turns=[turn(text="setup"), turn(text="question"), turn(text="JSON")],
            sent=2))

        self.assertEqual(got, ("wait",))

    def test_quiet_does_not_feed_while_the_last_turn_sent_has_no_result(self):
        events = [driver_sent("setup"), result(), driver_sent("question")]

        got = drive.decide(**decision_inputs(
            events=events, turns=[turn(text="setup"), turn(text="question"), turn(text="JSON")],
            sent=2, quiet_seconds=drive.GRACE_SECONDS))

        self.assertEqual(got, ("wait",))

    def test_feeds_the_next_turn_once_a_result_follows_the_last_turn_sent(self):
        events = [driver_sent("setup"), result(), driver_sent("question"), result()]
        third = turn(text="JSON")

        got = drive.decide(**decision_inputs(
            events=events, turns=[turn(text="setup"), turn(text="question"), third], sent=2))

        self.assertEqual(got, ("send", third))

    def test_quiet_does_not_finish_while_a_resumed_turn_has_no_result(self):
        events = session(assistant_text("go on"), notification(), init_event())

        got = drive.decide(**decision_inputs(events=events, quiet_seconds=drive.GRACE_SECONDS))

        self.assertEqual(got, ("wait",))


def background_notification_session(*tail):
    """The recorded order of the pick run: setup sent, a background worker's
    notification arrives mid-turn, the first result, then the question sent."""
    return [driver_sent("setup"), tasks_changed(task()), notification(), tasks_changed(),
            result(), driver_sent("question"), init_event(), assistant_text('W replied "started".'),
            result()] + list(tail)


class TestDecideWithBackgroundNotification(unittest.TestCase):
    turns = [turn(text="setup"), turn(text="question"), turn(text="JSON")]

    def test_waits_after_the_second_result_while_the_notification_turn_owes_one(self):
        got = drive.decide(events=background_notification_session(), turns=self.turns, sent=2)

        self.assertEqual(got, ("wait",))

    def test_sends_the_next_turn_after_the_third_result(self):
        got = drive.decide(events=background_notification_session(result()),
                           turns=self.turns, sent=2)

        self.assertEqual(got, ("send", turn(text="JSON")))

    def test_feeds_after_the_grace_when_the_owed_result_never_comes(self):
        """The runs9 shape: a notification absorbed into an earlier turn leaves one
        result owed forever, so only the grace period releases the next turn."""
        got = drive.decide(events=background_notification_session(), turns=self.turns, sent=2,
                           quiet_seconds=drive.GRACE_SECONDS)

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

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(drive.subprocess, "Popen", popen), \
                    mock.patch.object(drive, "decide", boom):
                with self.assertRaises(RuntimeError):
                    drive.run_session(["sleep", "30"], tmp, [turn()],
                                      os.path.join(tmp, "t.jsonl"), dict(os.environ))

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
            drive.run_session([sys.executable, "-c", ANSWERS_EACH_LINE_WITH_A_RESULT],
                              tmp, turns, path, dict(os.environ))
            with open(path, encoding="utf-8") as f:
                logged = [json.loads(line) for line in f]

        self.assertEqual([e.get("text", e["type"]) for e in logged],
                         ["setup", "result", "question", "result", "JSON", "result"])


class TestExitStatus(unittest.TestCase):
    def test_default_clean_finished_session_is_zero(self):
        self.assertEqual(drive.exit_status(**exit_inputs()), 0)

    def test_table_of_endings(self):
        table = [
            ("timeout wins over everything", exit_inputs(timed_out=True, returncode=1, events=[]), 3),
            ("timeout with an otherwise clean session", exit_inputs(timed_out=True), 3),
            ("non-zero return code with a result", exit_inputs(returncode=1), 4),
            ("non-zero return code and no result", exit_inputs(returncode=2, events=[]), 4),
            ("clean exit but no result event", exit_inputs(events=[assistant_text()]), 5),
            ("clean exit and no events at all", exit_inputs(events=[]), 5),
            ("killed after finishing is its own code",
             exit_inputs(returncode=-9, killed_after_finish=True), 6),
            ("killed after finishing without a result still reports the kill",
             exit_inputs(returncode=-9, events=[], killed_after_finish=True), 6),
            ("timeout wins over killed after finishing",
             exit_inputs(timed_out=True, returncode=-9, killed_after_finish=True), 3),
            ("negative return code without the kill flag is a failure",
             exit_inputs(returncode=-9), 4),
        ]
        for name, inputs, want in table:
            with self.subTest(name):
                self.assertEqual(drive.exit_status(**inputs), want)


class TestExitReasons(unittest.TestCase):
    def test_killed_after_finish_has_a_reason(self):
        self.assertEqual(
            (6 in drive.EXIT_REASONS, isinstance(drive.EXIT_REASONS.get(6), str),
             bool(drive.EXIT_REASONS.get(6))),
            (True, True, True))


class TestParseEventLine(unittest.TestCase):
    def test_default_json_object_line_parses_to_the_event(self):
        self.assertEqual(drive.parse_event_line('{"type": "result"}\n'), {"type": "result"})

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
            {"type": "user", "message": {"role": "user", "content": "hello"}})


class TestBuildCommand(unittest.TestCase):
    def test_default_command_is_the_literal_argv(self):
        want = [
            "claude", "-p",
            "--input-format", "stream-json",
            "--output-format", "stream-json",
            "--verbose",
            "--model", "sonnet",
            "--plugin-dir", "/p/workflow",
            "--allowedTools", "Agent,Skill",
            "--append-system-prompt",
            "The following skill is loaded for this session (workflow:majordomo):\n\nSKILL BODY",
        ]

        self.assertEqual(drive.build_command(**command_inputs()), want)

    def test_allowed_tools_are_one_comma_joined_argument(self):
        argv = drive.build_command(**command_inputs(allowed_tools=["Bash(git *)", "Agent"]))

        self.assertEqual(argv[argv.index("--allowedTools") + 1], "Bash(git *),Agent")

    def test_command_never_bypasses_permissions(self):
        argv = drive.build_command(**command_inputs(allowed_tools=drive.allowed_tools("/p/workflow", "/w")))

        self.assertEqual(
            [a for a in argv if "--dangerously-skip-permissions" in a or "bypassPermissions" in a],
            [])


def bash_entries(tools):
    return [t for t in tools if t.startswith("Bash(")]


class TestAllowedTools(unittest.TestCase):
    def setUp(self):
        self.tools = drive.allowed_tools("/p/workflow", "/w")

    def test_default_list_is_a_list_of_strings(self):
        self.assertEqual([isinstance(t, str) for t in self.tools], [True] * len(self.tools))

    def test_old_module_constant_is_gone(self):
        self.assertFalse(hasattr(drive, "ALLOWED_TOOLS"))

    def test_default_list_includes_what_the_session_needs(self):
        needed = [
            "CronCreate", "CronDelete", "Agent", "SendMessage", "Skill",
            "Read", "Write", "Edit", "Glob",
            "Bash(git status *)", "Bash(git -C /w status *)",
            "Bash(ls *)", "Bash(mkdir *)", "Bash(python3 -m unittest*)",
            "Bash(bash /p/workflow/skills/dispatch/script/pace.sh *)",
        ]

        self.assertEqual([t for t in needed if t in self.tools], needed)

    def test_pace_entry_follows_the_plugin_dir_it_is_given(self):
        got = drive.allowed_tools("/other/plugin", "/w")

        self.assertIn("Bash(bash /other/plugin/skills/dispatch/script/pace.sh *)", got)

    def test_default_list_has_no_broad_shell_grants(self):
        broad = [t for t in self.tools
                 if t.startswith("Bash(rm") or t in ("Bash(bash *)", "Bash(python3 *)")]

        self.assertEqual(broad, [])

    def test_default_list_has_no_bare_git_grant(self):
        got = [t for t in self.tools if t in ("Bash(git *)", "Bash(git*)")]

        self.assertEqual(got, [])

    def test_default_list_has_no_destructive_git_subcommand(self):
        destructive = ("clean", "reset", "checkout", "stash", "push", "rm")
        got = [t for t in bash_entries(self.tools)
               if t.startswith("Bash(git ")
               and any((" %s " % d) in t for d in destructive)]

        self.assertEqual(got, [])

    def test_every_git_dash_C_entry_starts_with_the_work_dir(self):
        got = [t for t in bash_entries(self.tools)
               if t.startswith("Bash(git -C ") and not t.startswith("Bash(git -C /w ")]

        self.assertEqual(got, [])

    def test_git_dash_C_entries_follow_the_work_dir_they_are_given(self):
        got = drive.allowed_tools("/p/workflow", "/other/work")

        self.assertIn("Bash(git -C /other/work log *)", got)

    def test_git_entries_include_the_fsmonitor_forms(self):
        self.assertIn("Bash(git -C /w -c core.fsmonitor=false diff *)", self.tools)

    def test_fsmonitor_forms_exist_only_for_the_subcommands_runs_passed_it_to(self):
        got = sorted({t.split(" ")[-2] for t in bash_entries(self.tools)
                      if "core.fsmonitor=false" in t})

        self.assertEqual(got, ["diff", "log", "merge-base", "rev-parse", "status"])

    def test_default_list_has_no_rm_entry(self):
        self.assertEqual([t for t in self.tools if "rm" in t.split()[:2]], [])

    def test_default_list_has_no_bare_bash(self):
        self.assertEqual([t for t in self.tools if t == "Bash"], [])

    def test_no_bash_entry_has_a_wildcard_before_its_first_space(self):
        got = [t for t in bash_entries(self.tools)
               if "*" in t[len("Bash("):].split(" ")[0]
               and not t.startswith("Bash(python3 -m unittest*")]

        self.assertEqual(got, [])

    def test_no_bash_script_path_has_a_wildcard(self):
        got = [t for t in bash_entries(self.tools)
               if t.startswith("Bash(bash ") and "*" in t.split(" ")[1]]

        self.assertEqual(got, [])


class TestLoadScenario(unittest.TestCase):
    def test_default_entry_loads_its_explicit_fields(self):
        got = drive.load_scenario(evals_json(eval_entry()), "dispatch-to-runner")

        self.assertEqual(got, {
            "name": "dispatch-to-runner", "fixture": "fixture-service", "model": "opus",
            "turns": [{"kind": "human", "text": "first"}]})

    def test_missing_turns_becomes_one_human_turn_from_the_prompt(self):
        entry = eval_entry()
        del entry["turns"]

        got = drive.load_scenario(evals_json(entry), "dispatch-to-runner")

        self.assertEqual(got["turns"], [{"kind": "human", "text": "do it"}])

    def test_missing_fixture_defaults_to_fixture_service(self):
        entry = eval_entry(fixture="other")
        del entry["fixture"]

        got = drive.load_scenario(evals_json(entry), "dispatch-to-runner")

        self.assertEqual(got["fixture"], "fixture-service")

    def test_missing_model_defaults_to_sonnet(self):
        entry = eval_entry()
        del entry["model"]

        got = drive.load_scenario(evals_json(entry), "dispatch-to-runner")

        self.assertEqual(got["model"], "sonnet")

    def test_picks_the_named_eval_among_several(self):
        other = eval_entry(name="other", turns=[{"kind": "wake", "text": "w"}])

        got = drive.load_scenario(evals_json(other, eval_entry()), "dispatch-to-runner")

        self.assertEqual(got["turns"], [{"kind": "human", "text": "first"}])

    def test_unknown_name_raises_key_error(self):
        with self.assertRaises(KeyError):
            drive.load_scenario(evals_json(eval_entry()), "no-such-eval")


class UsageFile(unittest.TestCase):
    def test_usage_file_is_named_usage_json(self):
        self.assertEqual(drive.USAGE_FILE_NAME, "usage.json")

    def test_fake_usage_is_below_threshold_with_resets_after_now(self):
        got = drive.fake_usage(1000)

        self.assertEqual(got, {
            "five_hour": {"used_percentage": 5, "resets_at": 4600},
            "seven_day": {"used_percentage": 10, "resets_at": 260200},
        })


class RunEnv(unittest.TestCase):
    def test_sets_the_usage_file_variable_and_keeps_other_keys(self):
        got = drive.run_env({"PATH": "/bin"}, "/out/usage.json")

        self.assertEqual(got, {"PATH": "/bin", "DISPATCH_USAGE_FILE": "/out/usage.json"})

    def test_does_not_mutate_the_input(self):
        env = {"PATH": "/bin"}

        drive.run_env(env, "/out/usage.json")

        self.assertEqual(env, {"PATH": "/bin"})


if __name__ == "__main__":
    unittest.main()
