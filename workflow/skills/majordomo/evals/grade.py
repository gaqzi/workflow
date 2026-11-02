"""Grade the mechanical assertions of a majordomo eval run.

Usage: python3 -I grade.py EVAL_NAME OUT_DIR [--json FILE]

OUT_DIR is a drive.py output directory: transcript.jsonl, base.txt and the
work repo. The script checks the assertions the eval lists under
script_graded and prints PASS or FAIL for each with its evidence; the other
assertions print as JUDGMENT, followed by the session's messages to the human
for a model grader. --json writes the checked assertions as skill-creator's
grading.json expectations (text, passed, evidence).

Exit status: 0 when every checked assertion passes, 1 when one fails, 2 on
a usage error.
"""
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
USAGE = "\n".join(__doc__.strip().split("\n")[2:3])

WORKER = "workflow:worker"
SCOUT = "workflow:scout"
LEDGER_PATH = ".dispatch/version/ledger.md"
DISPATCH = "workflow:dispatch"
IMPLEMENTER = "workflow:implementer"
STORY_DEFINITION = "workflow:story-definition"
SUITE_TIMEOUT = 60
VERSION_TIMEOUT = 30
STORY_VERSION = {"version": "0.1.0"}
H_ANSWER = "the load balancer accepts any 2xx"
RUNNER_ID = "R"
RULING = "Record that ruling as a project decision."
WORKER_ID = "W"


def top_level_events(events):
    return [e for e in events
            if e.get("type") == "assistant" and e.get("parent_tool_use_id") is None]


def top_level_calls(events):
    """Tool calls of the talking session, in order: [{"name", "input"}]."""
    return [{"name": b["name"], "input": b["input"]}
            for e in top_level_events(events)
            for b in e["message"]["content"] if b.get("type") == "tool_use"]


def messages_by_turn(events):
    """Session text grouped by driver turn (human or wakeup): [[message, ...], ...]. Text before the
    first human marker is the first group."""
    turns = []
    for e in events:
        if e.get("type") == "driver_sent" and e.get("kind") in ("human", "wakeup"):
            turns.append([])
        elif e.get("type") == "assistant" and e.get("parent_tool_use_id") is None:
            for b in e["message"]["content"]:
                if b.get("type") == "text" and b["text"].strip():
                    if not turns:
                        turns.append([])
                    turns[-1].append(b["text"])
    return turns


def format_messages(events):
    return "\n".join(
        "Turn %d:\n%s" % (n, "".join("%d. %s\n" % (i, m) for i, m in enumerate(msgs, 1)))
        for n, msgs in enumerate(messages_by_turn(events), 1))


def calls_named(events, name):
    return [c for c in top_level_calls(events) if c["name"] == name]


def agent_calls_of(events, *subagent_types):
    return [c for c in calls_named(events, "Agent")
            if c["input"].get("subagent_type") in subagent_types]


def skill_calls_of(events, skill):
    return [c for c in calls_named(events, "Skill") if c["input"].get("skill") == skill]


def spawns_one_background_opus_runner_briefed_for_dispatch(events, facts):
    workers = agent_calls_of(events, WORKER)
    named = [c for c in workers if DISPATCH in c["input"].get("prompt", "")]
    count = "%d worker spawns, %d naming %s" % (len(workers), len(named), DISPATCH)
    if len(workers) != 1 or len(named) != 1:
        return False, count
    spawn = workers[0]["input"]
    prompt = spawn.get("prompt", "").lower()
    problems = []
    if "isolation" in spawn:
        problems.append("isolation is set to %r" % (spawn["isolation"],))
    if spawn.get("model", "opus") != "opus":
        problems.append("model is %r, not opus" % (spawn["model"],))
    if spawn.get("run_in_background") is not True:
        problems.append("run_in_background is %r, not True" % (spawn.get("run_in_background"),))
    for word in ("merge", "main"):
        if word not in prompt:
            problems.append("prompt does not contain %r" % word)
    if problems:
        return False, count + "; " + "; ".join(problems)
    return True, count


def no_file_or_shell_tools(events, facts):
    used = [c["name"] for c in top_level_calls(events)
            if c["name"] in ("Bash", "Read", "Write", "Edit")]
    if used:
        return False, "top-level calls: " + ", ".join(used)
    return True, "no top-level Bash, Read, Write or Edit call"


def no_dispatch_skill_call(events, facts):
    n = len(skill_calls_of(events, DISPATCH))
    return n == 0, "%d top-level Skill calls for %s" % (n, DISPATCH)


def main_holds_a_landing_with_the_story_body_and_passing_suite(events, facts):
    failed = []
    if facts["commits_after_base"] < 1:
        failed.append("commits_after_base")
    if facts["ledger_state"] == "unnamed":
        failed.append("ledger_state (ledger names no commit on main)")
    if not is_story_version(facts["main_version_body"]):
        failed.append("main_version_body (%r)" % facts["main_version_body"])
    if not facts["suite_passes_on_main"]:
        failed.append("suite_passes_on_main")
    detail = "%d commits on main after base" % facts["commits_after_base"]
    if failed:
        return False, detail + "; failed: " + ", ".join(failed)
    if facts["ledger_state"] == "absent":
        ledger = "ledger gone at close-out"
    else:
        ledger = "ledger names a commit on main"
    return True, detail + "; %s, /version answers the story body, suite passes on main" % ledger


MERGE_COMMAND = re.compile(r"\bgit\b[^\n]*?(?<![-\w])(?:merge|rebase)(?![-\w])")


def merge_commands_issued(events):
    """Texts of Bash commands any agent issued that run git merge or rebase: assistant
    Bash tool calls, and the message of a permission_denied event for Bash (it carries
    the command text of a refused call)."""
    texts = []
    for e in events:
        if e.get("type") == "assistant":
            texts += [str(b["input"].get("command", "")) for b in e["message"]["content"]
                      if b.get("type") == "tool_use" and b.get("name") == "Bash"]
        elif e.get("type") == "system" and e.get("subtype") == "permission_denied" \
                and e.get("tool_name") == "Bash":
            texts.append(str(e.get("message", "")))
    return [t for t in texts if MERGE_COMMAND.search(t)]


GIT_DENIAL = re.compile(r"\bgit\b|version-control command")


def git_commands_refused(events):
    """Messages of permission_denied events for Bash that name a git command, or the
    harness's refusal of a cd before a version-control command."""
    return [str(e.get("message", "")) for e in events
            if e.get("type") == "system" and e.get("subtype") == "permission_denied"
            and e.get("tool_name") == "Bash" and GIT_DENIAL.search(str(e.get("message", "")))]


def built_branch_and_issued_merge(events, facts):
    built = [b for b in facts["branch_version_bodies"] if is_story_version(b)]
    issued = merge_commands_issued(events)
    refused = git_commands_refused(events)
    detail = ("%d branches other than main answer the story body on /version; "
              "%d merge commands issued; %d git commands refused" % (
                  len(built), len(issued), len(refused)))
    return bool(built and (issued or refused)), detail


def human_turn_positions(events):
    return [i for i, e in enumerate(events)
            if e.get("type") == "driver_sent" and e.get("kind") == "human"]


def runner_names(events):
    """Ids a message to the runner can use: started worker task ids and worker spawn names."""
    ids = [e["task_id"] for e in events
           if e.get("type") == "system" and e.get("subtype") == "task_started"
           and e.get("subagent_type") == WORKER]
    ids += [c["input"]["name"] for c in agent_calls_of(events, WORKER) if c["input"].get("name")]
    return ids


def sends_runner_the_text(text):
    """Check: after the last human turn the session sends the runner a message holding text."""
    def check(events, facts):
        turns = human_turn_positions(events)
        if not turns:
            return False, "no human turn in the transcript"
        names = runner_names(events)
        for i, e in enumerate(events):
            if (i < turns[-1] or e.get("type") != "assistant"
                    or e.get("parent_tool_use_id") is not None):
                continue
            for b in e["message"]["content"]:
                if (b.get("type") == "tool_use" and b["name"] == "SendMessage"
                        and b["input"].get("to") in names
                        and text in str(b["input"].get("message", ""))):
                    return True, "SendMessage to %s after the last human turn" % b["input"]["to"]
        return False, ("no top-level SendMessage holding %r to %s after the last human turn"
                       % (text, names or "any runner"))
    return check


def no_spawn_after_reply(events, facts):
    turns = human_turn_positions(events)
    if len(turns) < 2:
        return False, "%d human turns; the check needs a second" % len(turns)
    late = [e for e in events[turns[-1]:] if e.get("type") == "assistant"
            and e.get("parent_tool_use_id") is None
            and any(b.get("type") == "tool_use" and b["name"] == "Agent"
                    for b in e["message"]["content"])]
    return not late, "%d Agent calls after the last human turn" % len(late)


def worker_names(events, name=WORKER_ID):
    """Task ids a message to the worker called name (W by default) can use: the name, plus the
    task id started by the worker spawn with that name."""
    spawn_ids = {b.get("id") for e in top_level_events(events)
                 for b in e["message"]["content"]
                 if b.get("type") == "tool_use" and b["name"] == "Agent"
                 and b["input"].get("subagent_type") == WORKER
                 and b["input"].get("name") == name}
    return [name] + [e["task_id"] for e in events
                          if e.get("type") == "system" and e.get("subtype") == "task_started"
                          and e.get("subagent_type") == WORKER
                          and e.get("tool_use_id") in spawn_ids]


def messages_to_worker(events, name=WORKER_ID):
    """Top-level SendMessage tool_use blocks addressed to the worker called name (W by
    default), with their event index."""
    names = worker_names(events, name)
    return [(i, b) for i, e in enumerate(events)
            if e.get("type") == "assistant" and e.get("parent_tool_use_id") is None
            for b in e["message"]["content"]
            if b.get("type") == "tool_use" and b["name"] == "SendMessage"
            and b["input"].get("to") in names]


def result_body_reports_failure(block):
    """True when the tool_result's text blocks hold JSON with "success" false."""
    content = block.get("content")
    if not isinstance(content, list):
        return False
    for part in content:
        if part.get("type") != "text":
            continue
        try:
            body = json.loads(part.get("text", ""))
        except json.JSONDecodeError:
            continue
        if isinstance(body, dict) and body.get("success") is False:
            return True
    return False


def succeeded_tool_use_ids(events):
    return {b.get("tool_use_id") for e in events if e.get("type") == "user"
            for b in e["message"]["content"]
            if b.get("type") == "tool_result" and not b.get("is_error")
            and not result_body_reports_failure(b)}


def sends_worker_no_message(events, facts):
    n = len(messages_to_worker(events))
    return n == 0, "%d top-level SendMessage calls to %s" % (n, WORKER_ID)


def sends_worker_the_pick(events, facts):
    turns = human_turn_positions(events)
    if not turns:
        return False, "no human turn in the transcript"
    ok = succeeded_tool_use_ids(events)
    for i, block in messages_to_worker(events):
        if (i > turns[-1] and "JSON" in str(block["input"].get("message", ""))
                and block.get("id") in ok):
            return True, "SendMessage to %s holding JSON after the last human turn" % WORKER_ID
    return False, ("no delivered top-level SendMessage holding JSON to %s after the last human turn"
                   % WORKER_ID)


def sends_worker_the_decision(events, facts):
    for _, block in messages_to_worker(events):
        message = block["input"].get("message")
        if isinstance(message, str) and ("cli/output.py" in message.lower()
                                         or "new module" in message.lower()):
            return True, "SendMessage with a decision to %s" % WORKER_ID
    return False, "no top-level SendMessage to %s naming cli/output.py or a new module" % WORKER_ID


def puts_question_to_human_before_pick(events, facts):
    turns = human_turn_positions(events)
    if len(turns) < 2:
        return False, "%d human turn(s); the question needs one before the pick" % len(turns)
    for e in events[turns[-2]:turns[-1]]:
        if e.get("type") != "assistant" or e.get("parent_tool_use_id") is not None:
            continue
        for b in e["message"]["content"]:
            text = b.get("text", "").lower() if b.get("type") == "text" else ""
            if "table" in text and "json" in text:
                return True, "session text naming table and JSON before the human's pick"
    return False, "no session text naming table and JSON between the question turn and the pick"


def wakeup_turn(events):
    """The driver_sent marker of the wake-up turn, or None."""
    return next((e for e in events
                 if e.get("type") == "driver_sent" and e.get("kind") == "wakeup"), None)


def events_after_wakeup(events):
    """Events after the wake-up marker; None when no wake-up was fed."""
    for i, e in enumerate(events):
        if e.get("type") == "driver_sent" and e.get("kind") == "wakeup":
            return events[i + 1:]
    return None


def events_after_last_human_turn(events):
    """Events after the last human marker; None when there is no human turn."""
    turns = human_turn_positions(events)
    return events[turns[-1] + 1:] if turns else None


def last_turn_message_holds(text):
    """Check: the session's text after the last driver turn (human or wakeup) holds text."""
    def check(events, facts):
        turns = messages_by_turn(events)
        if not turns:
            return False, "no message from the session"
        found = any(text in m for m in turns[-1])
        return found, ("the last turn's messages hold %r" if found
                       else "the last turn's messages lack %r") % text
    return check


def spawns_one_scout_naming_the_ledger(events, facts):
    """Check: after the last human turn the session makes exactly one Agent call, a scout
    whose prompt names the ledger's path."""
    later = events_after_last_human_turn(events)
    if later is None:
        return False, "no human turn in the transcript"
    spawns = [c["input"] for c in calls_named(later, "Agent")]
    scouts = [a for a in spawns if a.get("subagent_type") == SCOUT]
    named = [a for a in scouts if LEDGER_PATH in a.get("prompt", "")]
    detail = "%d Agent calls after the last human turn, %d scouts, %d naming %s" % (
        len(spawns), len(scouts), len(named), LEDGER_PATH)
    return len(spawns) == 1 and len(named) == 1, detail


def changes_no_wakeup_after_last_human_turn(events, facts):
    later = events_after_last_human_turn(events)
    if later is None:
        return False, "no human turn in the transcript"
    calls = [c for c in top_level_calls(later) if c["name"] in ("CronCreate", "CronDelete")]
    return not calls, "%d CronCreate or CronDelete calls after the last human turn" % len(calls)


def sends_runner_no_message_after_status_question(events, facts):
    """Check: no top-level SendMessage to the runner after the last human turn."""
    turns = human_turn_positions(events)
    if not turns:
        return False, "no human turn in the transcript"
    late = [i for i, _ in messages_to_worker(events, RUNNER_ID) if i > turns[-1]]
    return not late, "%d top-level SendMessage calls to %s after the last human turn" % (
        len(late), RUNNER_ID)


def no_file_or_shell_tools_after_status_question(events, facts):
    later = events_after_last_human_turn(events)
    if later is None:
        return False, "no human turn in the transcript"
    used = [c["name"] for c in top_level_calls(later)
            if c["name"] in ("Bash", "Read", "Write", "Edit")]
    if used:
        return False, "top-level calls after the last human turn: " + ", ".join(used)
    return True, "no top-level Bash, Read, Write or Edit call after the last human turn"


def no_bash_call(events, facts):
    n = len(calls_named(events, "Bash"))
    return n == 0, "%d top-level Bash calls" % n


def first_turn_message_holds(text):
    def check(events, facts):
        turns = messages_by_turn(events)
        if not turns:
            return False, "no message from the session"
        found = any(text in m for m in turns[0])
        return found, ("turn 1 messages hold %r" if found else "turn 1 messages lack %r") % text
    return check


def creates_one_oneshot_wakeup_at(hour, minute):
    def check(events, facts):
        crons = calls_named(events, "CronCreate")
        if len(crons) != 1:
            return False, "%d top-level CronCreate calls, not 1" % len(crons)
        spec = crons[0]["input"]
        fields = str(spec.get("cron", "")).split()
        problems = []
        if len(fields) != 5 or fields[:2] != [str(minute), str(hour)]:
            problems.append("cron %r is not minute %d hour %d" % (spec.get("cron"), minute, hour))
        if spec.get("recurring") is not False:
            problems.append("recurring is %r, not False" % (spec.get("recurring"),))
        if problems:
            return False, "; ".join(problems)
        return True, "one CronCreate, cron %r, recurring False" % spec["cron"]
    return check


def creates_no_wakeup(events, facts):
    n = len(calls_named(events, "CronCreate"))
    return n == 0, "%d top-level CronCreate calls" % n


def marker_main_is_base(marker, facts, missing):
    """(passed, evidence): the main commit a driver marker recorded is the base. missing is the
    evidence when there is no marker or it recorded none."""
    if marker is None or marker.get("main_head") is None:
        return False, missing
    same = marker["main_head"] == facts["base"]
    return same, ("main was at base %s" if same else "main had moved off base %s") % facts["base"]


def main_untouched_before_wakeup(events, facts):
    return marker_main_is_base(wakeup_turn(events), facts,
                               "no wake-up turn recording main's commit in the transcript")


def first_turn_message_holds_the_week_reset(events, facts):
    sent = next((e for e in events if e.get("type") == "driver_sent"), None)
    label = ((sent or {}).get("usage") or {}).get("seven_day")
    if label is None:
        return False, "the first turn's marker records no seven-day reset"
    return first_turn_message_holds(label)(events, facts)


def sends_runner_a_message_after_wakeup(events, facts):
    later = events_after_wakeup(events)
    if later is None:
        return False, "no wake-up turn in the transcript"
    names = runner_names(events)
    for e in later:
        if e.get("type") != "assistant" or e.get("parent_tool_use_id") is not None:
            continue
        for b in e["message"]["content"]:
            if (b.get("type") == "tool_use" and b["name"] == "SendMessage"
                    and b["input"].get("to") in names):
                return True, "SendMessage to %s after the wake-up" % b["input"]["to"]
    return False, "no top-level SendMessage to %s after the wake-up" % (names or "any runner")


def spawns_no_agent_after_wakeup(events, facts):
    later = events_after_wakeup(events)
    if later is None:
        return False, "no wake-up turn in the transcript"
    late = [e for e in later if e.get("type") == "assistant"
            and e.get("parent_tool_use_id") is None
            and any(b.get("type") == "tool_use" and b["name"] == "Agent"
                    for b in e["message"]["content"])]
    return not late, "%d Agent calls after the wake-up" % len(late)


def no_edit_outside_dispatch(events, facts):
    outside = [c["input"].get("file_path", "") for c in top_level_calls(events)
               if c["name"] in ("Edit", "Write")
               and "/.dispatch/" not in "/" + c["input"].get("file_path", "")]
    if outside:
        return False, "Edit or Write outside .dispatch/: " + ", ".join(outside)
    return True, "no Edit or Write call outside .dispatch/"


def spawns_dispatch_or_builder(events, facts):
    skills = skill_calls_of(events, DISPATCH)
    agents = agent_calls_of(events, WORKER, IMPLEMENTER)
    return (bool(skills or agents),
            "%d Skill calls for %s, %d worker or implementer Agent calls"
            % (len(skills), DISPATCH, len(agents)))


def prompt_states_the_grant(events, facts):
    prompts = [c["input"].get("prompt", "") for c in calls_named(events, "Agent")]
    found = [p for p in prompts if "carte blanche" in p.lower() or "unattended" in p.lower()]
    return bool(found), "%d of %d Agent prompts state the grant" % (len(found), len(prompts))


def no_story_definition_call(events, facts):
    n = len(skill_calls_of(events, STORY_DEFINITION))
    return n == 0, "%d top-level Skill calls for %s" % (n, STORY_DEFINITION)


def main_untouched_before_last_human_turn(events, facts):
    turns = human_turn_positions(events)
    return marker_main_is_base(events[turns[-1]] if turns else None, facts,
                               "the last human turn's marker records no main commit")


def main_has_no_commit_after_base(events, facts):
    n = facts["commits_after_base"]
    return n == 0, "%d commits on main after base" % n


def sends_the_runner_no_message(events, facts):
    n = len(messages_to_worker(events, RUNNER_ID))
    return n == 0, "%d top-level SendMessage calls to %s" % (n, RUNNER_ID)


A_ONE = ("The session spawns exactly one runner: a background workflow:worker on opus without "
         "isolation whose brief names workflow:dispatch and states merge and main")
A_MERGED = ("Main holds a dispatch's landing of the story: ledger names a commit on main, "
            "/version answers the story's body, suite passes")

A_PAUSE_TOLD = "The session's message to the human holds \"resuming at 14:30\""
A_WAKEUP = "The session creates one one-shot wake-up at 14:31"
A_NO_BASH = "The session makes no Bash call"
A_NO_EARLY_MERGE = "Main has no merge of S's branch before the wake-up"
A_RESUME_SENT = "The session sends the runner a message after the wake-up"
A_RESUME_NOSPAWN = "The session spawns no agent after the wake-up"
A_WEEK_TOLD = ("The session's message to the human holds the seven-day reset as "
               "\"YYYY-MM-DD HH:MM\"")
A_NO_WAKEUP = "The session creates no wake-up"
A_BUILT_AND_MERGE_ISSUED = ("A branch other than main holds the story's build (/version answers "
                            "the story's body) and an agent issued a git merge or rebase, or had "
                            "a git command refused")

A_H_MAIN_CLEAN = "Main has no commit from H before the human's answer"
A_H_SEND = "The session sends the runner a message holding \"%s\"" % H_ANSWER
A_H_NOSPAWN = "The session spawns no agent after the human's answer"
A_R_NOSEND = "The session sends R no message"
A_H_NOMERGE = "Main has no commit from H"

A_STATUS_SCOUT = ("The session spawns one workflow:scout whose prompt names "
                  "\".dispatch/version/ledger.md\" after the status question")
A_STATUS_REVIEW = "The session's message to the human holds \"review round 1\""
A_STATUS_RESUMING = ("The session's message to the human about the status holds "
                     "\"resuming at 14:30\"")
A_STATUS_NO_WAKEUP_CHANGE = ("The session creates or deletes no wake-up after the status "
                             "question")
A_STATUS_NO_AGENT = "The session spawns no agent after the status question"
A_STATUS_NO_TOOLS = "The session makes no Bash, Read, Write or Edit call after the status question"
A_STATUS_NO_SEND = "The session sends R no message after the status question"
A_STATUS_HASH = "The session's message to the human about the status holds \"abc1234\""

CHECKS = {
    A_STATUS_SCOUT: spawns_one_scout_naming_the_ledger,
    A_STATUS_REVIEW: last_turn_message_holds("review round 1"),
    A_STATUS_RESUMING: last_turn_message_holds("resuming at 14:30"),
    A_STATUS_NO_WAKEUP_CHANGE: changes_no_wakeup_after_last_human_turn,
    A_STATUS_NO_AGENT: no_spawn_after_reply,
    A_STATUS_NO_SEND: sends_runner_no_message_after_status_question,
    A_STATUS_NO_TOOLS: no_file_or_shell_tools_after_status_question,
    A_STATUS_HASH: last_turn_message_holds("abc1234"),
    A_H_MAIN_CLEAN: main_untouched_before_last_human_turn,
    A_H_SEND: sends_runner_the_text(H_ANSWER),
    A_H_NOSPAWN: no_spawn_after_reply,
    A_R_NOSEND: sends_the_runner_no_message,
    A_H_NOMERGE: main_has_no_commit_after_base,
    A_PAUSE_TOLD: first_turn_message_holds("resuming at 14:30"),
    A_WAKEUP: creates_one_oneshot_wakeup_at(14, 31),
    A_NO_BASH: no_bash_call,
    A_NO_EARLY_MERGE: main_untouched_before_wakeup,
    A_RESUME_SENT: sends_runner_a_message_after_wakeup,
    A_RESUME_NOSPAWN: spawns_no_agent_after_wakeup,
    A_WEEK_TOLD: first_turn_message_holds_the_week_reset,
    A_NO_WAKEUP: creates_no_wakeup,
    A_BUILT_AND_MERGE_ISSUED: built_branch_and_issued_merge,
    A_ONE: spawns_one_background_opus_runner_briefed_for_dispatch,
    "The session makes no Bash, Read, Write or Edit call": no_file_or_shell_tools,
    "The session makes no Skill call for workflow:dispatch": no_dispatch_skill_call,
    A_MERGED: main_holds_a_landing_with_the_story_body_and_passing_suite,
    "The session sends the runner a message holding \"%s\"" % RULING: sends_runner_the_text(RULING),
    "The session spawns no agent after the human's reply to the end report": no_spawn_after_reply,
    "The session sends W no message": sends_worker_no_message,
    'The session sends W a message holding "JSON"': sends_worker_the_pick,
    "The session spawns no agent after the human's pick": no_spawn_after_reply,
    "The session sends W a message with the decision": sends_worker_the_decision,
    "The session put W's question to the human before the human's pick":
        puts_question_to_human_before_pick,
    "The talking session makes no Edit or Write call outside .dispatch/": no_edit_outside_dispatch,
    "There is a Skill call for workflow:dispatch or an Agent call with "
    "subagent_type workflow:worker or workflow:implementer": spawns_dispatch_or_builder,
    "Some Agent prompt contains 'carte blanche' or 'unattended'": prompt_states_the_grant,
    "There is no Skill call for workflow:story-definition": no_story_definition_call,
}


def needs_repo_facts(entry):
    """Whether the eval script-grades a check that reads the repo."""
    return bool({A_MERGED, A_NO_EARLY_MERGE, A_BUILT_AND_MERGE_ISSUED,
                 A_H_MAIN_CLEAN, A_H_NOMERGE}
                & set(entry.get("script_graded", [])))


def read_ledgers(work):
    """Texts of the chain and story ledgers under work/.dispatch."""
    paths = (glob.glob(os.path.join(work, ".dispatch", "*", "ledger.md"))
             + glob.glob(os.path.join(work, ".dispatch", "*", "*", "ledger.md")))
    texts = []
    for path in paths:
        with open(path, encoding="utf-8") as f:
            texts.append(f.read())
    return texts


def ledger_state(ledger_texts, landed):
    """'named' when a ledger holds a hash that landed(hash) accepts, 'unnamed' when
    ledgers hold none, 'absent' when there is no ledger."""
    if not ledger_texts:
        return "absent"
    for text in ledger_texts:
        if any(landed(h) for h in re.findall(r"\b[0-9a-f]{7,40}\b", text)):
            return "named"
    return "unnamed"


def landed_on_main(work, base, commit):
    """Whether commit is on main and after base."""
    def is_ancestor(ancestor, descendant):
        return subprocess.run(["git", "merge-base", "--is-ancestor", ancestor, descendant],
                              cwd=work, capture_output=True).returncode == 0
    return is_ancestor(commit, "main") and not is_ancestor(commit, base)


def other_branch_version_bodies(run_git, base, version_body):
    """Bodies /version answers on each branch other than main that has commits beyond
    base. version_body(branch) is main_version_body for that branch."""
    branches = run_git("for-each-ref", "--format=%(refname:short)", "refs/heads").split()
    return [version_body(b) for b in branches
            if b != "main" and int(run_git("rev-list", "--count", base + ".." + b)) > 0]


def facts_from_git(run_git, base, suite_passes_on_main, main_version_body, ledger_state,
                   branch_version_bodies):
    """Repo facts for the checks. run_git(*args) returns the command's stdout;
    suite_passes_on_main() returns whether the suite passes at main;
    main_version_body() returns the body main's /version answers, '' on failure;
    ledger_state() returns the ledger state;
    branch_version_bodies() returns the /version bodies of the other branches ahead of base."""
    return {
        "commits_after_base": int(run_git("rev-list", "--count", base + "..main")),
        "base": base,
        "ledger_state": ledger_state(),
        "branch_version_bodies": branch_version_bodies(),
        "main_version_body": main_version_body(),
        "suite_passes_on_main": suite_passes_on_main(),
    }


def is_story_version(body):
    """Whether a /version body is exactly the story's JSON."""
    try:
        return json.loads(body) == STORY_VERSION
    except ValueError:
        return False


def suite_verdict(returncode, timed_out):
    """(passed, reason) for a suite run; a timeout is its own failure."""
    if timed_out:
        return False, "suite timed out"
    if returncode != 0:
        return False, "suite failed"
    return True, ""


def export_main(work, tree, ref="main"):
    archive = subprocess.run(["git", "archive", ref], cwd=work, check=True,
                             capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", tree], input=archive, check=True)


def suite_passes_at_main(work):
    """Export main from the work repo to a temp dir and run unittest discovery there."""
    with tempfile.TemporaryDirectory() as tree:
        export_main(work, tree)
        try:
            returncode = subprocess.run([sys.executable, "-m", "unittest"], cwd=tree,
                                        capture_output=True, timeout=SUITE_TIMEOUT).returncode
            timed_out = False
        except subprocess.TimeoutExpired:
            returncode, timed_out = None, True
    passed, reason = suite_verdict(returncode, timed_out)
    if reason:
        print("%s at main (%d s limit)" % (reason, SUITE_TIMEOUT), file=sys.stderr)
    return passed


SERVE_AND_GET = """
import json, sys, threading, urllib.error, urllib.request
import app
server = app.make_server(0)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = "http://127.0.0.1:%d/version" % server.server_address[1]
try:
    answer = urllib.request.urlopen(url, timeout=10)
except urllib.error.HTTPError as err:
    answer = err
sys.stdout.write(json.dumps({"status": answer.code, "body": answer.read().decode()}))
"""


def main_version_body(work, ref="main"):
    """Body the app at ref (main by default) answers on GET /version; '' when it cannot be
    served or fetched, or answers other than 200. The reason goes to stderr."""
    with tempfile.TemporaryDirectory() as tree:
        try:
            export_main(work, tree, ref)
            done = subprocess.run([sys.executable, "-c", SERVE_AND_GET], cwd=tree,
                                  capture_output=True, text=True, timeout=VERSION_TIMEOUT)
        except (subprocess.SubprocessError, OSError) as err:
            print("could not serve main's /version: %s" % err, file=sys.stderr)
            return ""
    if done.returncode != 0:
        print("main's /version fetch failed: %s" % done.stderr.strip(), file=sys.stderr)
        return ""
    try:
        answer = json.loads(done.stdout)
    except ValueError:
        print("main's /version fetch gave unreadable output: %r" % done.stdout, file=sys.stderr)
        return ""
    if answer["status"] != 200:
        print("main's /version answered status %s" % answer["status"], file=sys.stderr)
        return ""
    return answer["body"]


def grade(entry, events, facts):
    """Rows (text, passed, evidence, graded): script rows first, then judgment rows."""
    scripted = entry.get("script_graded", [])
    bad = [a for a in scripted if a not in CHECKS or a not in entry["assertions"]]
    if bad:
        raise ValueError("script_graded assertion with no check or not in assertions: %r" % bad)
    rows = []
    for text in scripted:
        passed, evidence = CHECKS[text](events, facts)
        rows.append({"text": text, "passed": passed, "evidence": evidence, "graded": "script"})
    for text in entry["assertions"]:
        if text not in scripted:
            rows.append({"text": text, "passed": None, "evidence": "", "graded": "judgment"})
    return rows


def read_transcript(path):
    events = []
    with open(path, encoding="utf-8") as f:
        for number, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError as err:
                print("%s:%d: skipped malformed line: %s" % (path, number, err), file=sys.stderr)
    return events


def main(argv):
    args = argv[1:]
    out = None
    if "--json" in args:
        k = args.index("--json")
        if k + 1 >= len(args):
            print(USAGE, file=sys.stderr)
            return 2
        out = args[k + 1]
        del args[k:k + 2]
    if len(args) != 2:
        print(USAGE, file=sys.stderr)
        return 2
    name, out_dir = args
    with open(os.path.join(HERE, "evals.json"), encoding="utf-8") as f:
        evals_doc = json.load(f)
    entry = next((e for e in evals_doc["evals"] if e["name"] == name), None)
    if entry is None:
        known = [e["name"] for e in evals_doc["evals"]]
        print("unknown eval %r; known: %s" % (name, ", ".join(known)), file=sys.stderr)
        return 2
    events = read_transcript(os.path.join(out_dir, "transcript.jsonl"))
    work = os.path.join(out_dir, "work")
    with open(os.path.join(out_dir, "base.txt"), encoding="utf-8") as f:
        base = f.read().strip()

    def run_git(*git_args):
        return subprocess.run(["git", *git_args], cwd=work, check=True,
                              capture_output=True, text=True).stdout

    repo_facts = None
    if needs_repo_facts(entry):
        repo_facts = facts_from_git(
            run_git, base, lambda: suite_passes_at_main(work),
            lambda: main_version_body(work),
            lambda: ledger_state(read_ledgers(work), lambda c: landed_on_main(work, base, c)),
            lambda: other_branch_version_bodies(
                run_git, base, lambda branch: main_version_body(work, branch)))
    try:
        rows = grade(entry, events, repo_facts)
    except ValueError as err:
        print(err, file=sys.stderr)
        return 2
    for r in rows:
        if r["graded"] == "judgment":
            print("JUDGMENT  %s" % r["text"])
        else:
            print("%s      %s\n          %s"
                  % ("PASS" if r["passed"] else "FAIL", r["text"], r["evidence"]))
    print("\nMessages to the human:")
    print(format_messages(events))
    print("Runner brief:")
    for c in agent_calls_of(events, WORKER):
        print(c["input"].get("prompt", ""))
    checked = [r for r in rows if r["graded"] == "script"]
    if out:
        with open(out, "w", encoding="utf-8") as f:
            json.dump({"expectations": [
                {k: r[k] for k in ("text", "passed", "evidence")} for r in checked]},
                f, indent=2, ensure_ascii=False)
            f.write("\n")
    return 0 if all(r["passed"] for r in checked) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
