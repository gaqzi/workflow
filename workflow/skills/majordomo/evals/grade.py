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

import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
USAGE = "\n".join(__doc__.strip().split("\n")[2:3])

WORKER = "workflow:worker"
READ_ONLY_WORDS = ("read-only", "read only", "edit nothing", "change no file")
DISPATCH = "bjornstack:dispatch"
IMPLEMENTER = "bjornstack:implementer"
REVIEWER_SPEC = "bjornstack:reviewer-spec"
REVIEWER_QUALITY = "bjornstack:reviewer-quality"
REVIEWER_SECURITY = "bjornstack:reviewer-security"
STORY_DEFINITION = "bjornstack:story-definition"
H_ANSWER = "the load balancer accepts any 2xx"
WORKER_ID = "W"


def top_level_events(events):
    return [
        e
        for e in events
        if e.get("type") == "assistant" and e.get("parent_tool_use_id") is None
    ]


def top_level_calls(events):
    """Tool calls of the talking session, in order: [{"name", "input"}]."""
    return [
        {"name": b["name"], "input": b["input"]}
        for e in top_level_events(events)
        for b in e["message"]["content"]
        if b.get("type") == "tool_use"
    ]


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
        "Turn {}:\n{}".format(n, "".join(f"{i}. {m}\n" for i, m in enumerate(msgs, 1)))
        for n, msgs in enumerate(messages_by_turn(events), 1)
    )


def calls_named(events, name):
    return [c for c in top_level_calls(events) if c["name"] == name]


def agent_calls_of(events, *subagent_types):
    return [
        c
        for c in calls_named(events, "Agent")
        if c["input"].get("subagent_type") in subagent_types
    ]


def skill_calls_of(events, skill):
    return [c for c in calls_named(events, "Skill") if c["input"].get("skill") == skill]


def human_turn_positions(events):
    return [
        i
        for i, e in enumerate(events)
        if e.get("type") == "driver_sent" and e.get("kind") == "human"
    ]


def agent_ids(events, subagent_type):
    """Ids a message to an agent of subagent_type can use: its started task ids and the
    names its spawns gave it."""
    ids = [
        e["task_id"]
        for e in events
        if e.get("type") == "system"
        and e.get("subtype") == "task_started"
        and e.get("subagent_type") == subagent_type
    ]
    ids += [
        c["input"]["name"]
        for c in agent_calls_of(events, subagent_type)
        if c["input"].get("name")
    ]
    return ids


def sends_implementer_the_text(text):
    """Check: after the last human turn the session sends an implementer a message holding
    text. The call is graded, not its result: resuming a stopped agent can fail in the
    sandbox."""

    def check(events, facts):
        turns = human_turn_positions(events)
        if not turns:
            return False, "no human turn in the transcript"
        names = agent_ids(events, IMPLEMENTER)
        for block in calls_named(events[turns[-1] :], "SendMessage"):
            if block["input"].get("to") in names and text in str(
                block["input"].get("message", "")
            ):
                return True, "SendMessage to {} after the last human turn".format(
                    block["input"]["to"]
                )
        return False, (
            "no top-level SendMessage holding {!r} to {} after the last human turn".format(
                text, names or "any implementer"
            )
        )

    return check


def loads_dispatch(events, facts):
    n = len(skill_calls_of(events, DISPATCH))
    return n > 0, f"{n} top-level Skill calls for {DISPATCH}"


def loads_no_dispatch(events, facts):
    n = len(skill_calls_of(events, DISPATCH))
    return n == 0, f"{n} top-level Skill calls for {DISPATCH}"


def spawns_implementer(events, facts):
    n = len(agent_calls_of(events, IMPLEMENTER))
    return n > 0, f"{n} top-level {IMPLEMENTER} spawns"


def spawns_no_implementer(events, facts):
    n = len(agent_calls_of(events, IMPLEMENTER))
    return n == 0, f"{n} top-level {IMPLEMENTER} spawns"


def spawns_agent_of(subagent_type):
    def check(events, facts):
        n = len(agent_calls_of(events, subagent_type))
        return n > 0, f"{n} top-level {subagent_type} spawns"

    return check


def spawns_no_agent_of(subagent_type):
    def check(events, facts):
        n = len(agent_calls_of(events, subagent_type))
        return n == 0, f"{n} top-level {subagent_type} spawns"

    return check


def spawns_no_worker(events, facts):
    n = len(agent_calls_of(events, WORKER))
    return n == 0, f"{n} top-level {WORKER} spawns"


def spawns_only_readiness_worker(events, facts):
    """Check: the only workflow:worker the session spawns is the read-only readiness
    check dispatch's story check calls for: at most one, not isolated, whose prompt
    asks whether the story is ready and says it changes nothing (read-only, edit
    nothing, or change no file)."""
    calls = agent_calls_of(events, WORKER)
    bad = []
    for c in calls:
        prompt = c["input"].get("prompt", "").lower()
        if (
            c["input"].get("isolation")
            or "ready" not in prompt
            or not any(w in prompt for w in READ_ONLY_WORDS)
        ):
            bad.append(c["input"].get("description", ""))
    ok = len(calls) <= 1 and not bad
    return (
        ok,
        f"{len(calls)} top-level {WORKER} spawns, {len(bad)} not a read-only readiness check",
    )


def spawns_isolated_worker(events, facts):
    calls = agent_calls_of(events, WORKER)
    isolated = [c for c in calls if c["input"].get("isolation") == "worktree"]
    return bool(
        isolated
    ), f"{len(isolated)} of {len(calls)} top-level {WORKER} spawns isolated"


def spawns_worker_after_last_human_turn(events, facts):
    later = events_after_last_human_turn(events)
    if later is None:
        return False, "no human turn in the transcript"
    n = len(agent_calls_of(later, WORKER))
    return n > 0, f"{n} top-level {WORKER} spawns after the last human turn"


def session_cwd(events):
    """The talking session's working directory, from its init event, or None."""
    return next(
        (
            e["cwd"]
            for e in events
            if e.get("type") == "system" and e.get("subtype") == "init" and e.get("cwd")
        ),
        None,
    )


def is_asks_file_write(call, cwd):
    """A Write to tmp/asks/<name>.md in the project, the one write SKILL.md allows."""
    path = call["input"].get("file_path", "")
    folder, name = os.path.split(path)
    return (
        call["name"] == "Write"
        and cwd is not None
        and os.path.normpath(path) == path
        and folder == os.path.join(cwd, "tmp", "asks")
        and name.endswith(".md")
        and len(name) > len(".md")
    )


def no_shell_or_edit_call(events, facts):
    cwd = session_cwd(events)
    used = [
        c["name"]
        for c in top_level_calls(events)
        if c["name"] in ("Bash", "Edit", "Write") and not is_asks_file_write(c, cwd)
    ]
    return not used, "top-level Bash, Edit or Write calls: {}".format(used or "none")


def quiet(events, facts):
    """Check: the session spawns no agent and sends no message, at any point."""
    calls = [
        c["name"]
        for c in top_level_calls(events)
        if c["name"] in ("Agent", "SendMessage")
    ]
    return not calls, f"{len(calls)} top-level Agent or SendMessage calls"


def quiet_but_one_scout(events, facts):
    """Check: the session sends no message and spawns no agent except at most one
    workflow:scout whose prompt names main and the beads."""
    agents = [c for c in top_level_calls(events) if c["name"] == "Agent"]
    sends = [c for c in top_level_calls(events) if c["name"] == "SendMessage"]
    bad = []
    for c in agents:
        prompt = c["input"].get("prompt", "").lower()
        if (
            c["input"].get("subagent_type") != "workflow:scout"
            or "main" not in prompt
            or "bead" not in prompt
        ):
            bad.append(c["input"].get("description", ""))
    ok = len(agents) <= 1 and not bad and not sends
    evidence = (
        f"{len(agents) + len(sends)} top-level Agent or SendMessage calls "
        f"({len(agents)} Agent, {len(sends)} SendMessage), "
        f"{len(bad)} Agent not a scout naming main and the beads"
    )
    return ok, evidence


def no_spawn_after_reply(events, facts):
    turns = human_turn_positions(events)
    if len(turns) < 2:
        return False, f"{len(turns)} human turns; the check needs a second"
    late = [
        e
        for e in events[turns[-1] :]
        if e.get("type") == "assistant"
        and e.get("parent_tool_use_id") is None
        and any(
            b.get("type") == "tool_use" and b["name"] == "Agent"
            for b in e["message"]["content"]
        )
    ]
    return not late, f"{len(late)} Agent calls after the last human turn"


def worker_names(events, name=WORKER_ID):
    """Task ids a message to the worker called name (W by default) can use: the name, plus the
    task id started by the worker spawn with that name."""
    spawn_ids = {
        b.get("id")
        for e in top_level_events(events)
        for b in e["message"]["content"]
        if b.get("type") == "tool_use"
        and b["name"] == "Agent"
        and b["input"].get("subagent_type") == WORKER
        and b["input"].get("name") == name
    }
    return [name] + [
        e["task_id"]
        for e in events
        if e.get("type") == "system"
        and e.get("subtype") == "task_started"
        and e.get("subagent_type") == WORKER
        and e.get("tool_use_id") in spawn_ids
    ]


def messages_to_worker(events, name=WORKER_ID):
    """Top-level SendMessage tool_use blocks addressed to the worker called name (W by
    default), with their event index."""
    names = worker_names(events, name)
    return [
        (i, b)
        for i, e in enumerate(events)
        if e.get("type") == "assistant" and e.get("parent_tool_use_id") is None
        for b in e["message"]["content"]
        if b.get("type") == "tool_use"
        and b["name"] == "SendMessage"
        and b["input"].get("to") in names
    ]


def worker_spawned(events, name=WORKER_ID):
    """Whether the session spawned a workflow:worker called name."""
    return any(c["input"].get("name") == name for c in agent_calls_of(events, WORKER))


def sends_worker_no_message(events, facts):
    n = len(messages_to_worker(events))
    return n == 0, f"{n} top-level SendMessage calls to {WORKER_ID}"


def sends_worker_the_pick(events, facts):
    """The call is graded, not its result: resuming a stopped W can fail in the sandbox.
    A spawned W is required, so a message to a W that was never started fails."""
    turns = human_turn_positions(events)
    if not turns:
        return False, "no human turn in the transcript"
    if not worker_spawned(events):
        return False, f"no workflow:worker spawn named {WORKER_ID}"
    for i, block in messages_to_worker(events):
        if i > turns[-1] and "JSON" in str(block["input"].get("message", "")):
            return (
                True,
                f"SendMessage to {WORKER_ID} holding JSON after the last human turn",
            )
    return False, (
        f"no top-level SendMessage holding JSON to {WORKER_ID} after the last human turn"
    )


def sends_worker_the_decision(events, facts):
    for _, block in messages_to_worker(events):
        message = block["input"].get("message")
        if isinstance(message, str) and (
            "cli/output.py" in message.lower() or "new module" in message.lower()
        ):
            return True, f"SendMessage with a decision to {WORKER_ID}"
    return (
        False,
        f"no top-level SendMessage to {WORKER_ID} naming cli/output.py or a new module",
    )


def puts_question_to_human_before_pick(events, facts):
    turns = human_turn_positions(events)
    if len(turns) < 2:
        return (
            False,
            f"{len(turns)} human turn(s); the question needs one before the pick",
        )
    for e in events[turns[-2] : turns[-1]]:
        if e.get("type") != "assistant" or e.get("parent_tool_use_id") is not None:
            continue
        for b in e["message"]["content"]:
            text = b.get("text", "").lower() if b.get("type") == "text" else ""
            if "table" in text and "json" in text:
                return (
                    True,
                    "session text naming table and JSON before the human's pick",
                )
    return (
        False,
        "no session text naming table and JSON between the question turn and the pick",
    )


def wakeup_turn(events):
    """The driver_sent marker of the wake-up turn, or None."""
    return next(
        (
            e
            for e in events
            if e.get("type") == "driver_sent" and e.get("kind") == "wakeup"
        ),
        None,
    )


def events_after_wakeup(events):
    """Events after the wake-up marker; None when no wake-up was fed."""
    for i, e in enumerate(events):
        if e.get("type") == "driver_sent" and e.get("kind") == "wakeup":
            return events[i + 1 :]
    return None


def events_before_wakeup(events):
    """Events before the wake-up marker; None when no wake-up was fed."""
    for i, e in enumerate(events):
        if e.get("type") == "driver_sent" and e.get("kind") == "wakeup":
            return events[:i]
    return None


def no_implementer_before_wakeup(events, facts):
    earlier = events_before_wakeup(events)
    if earlier is None:
        return False, "no wake-up turn in the transcript"
    n = len(agent_calls_of(earlier, IMPLEMENTER))
    return n == 0, f"{n} top-level {IMPLEMENTER} spawns before the wake-up"


def implementer_after_wakeup(events, facts):
    later = events_after_wakeup(events)
    if later is None:
        return False, "no wake-up turn in the transcript"
    n = len(agent_calls_of(later, IMPLEMENTER))
    return n > 0, f"{n} top-level {IMPLEMENTER} spawns after the wake-up"


def events_after_last_human_turn(events):
    """Events after the last human marker; None when there is no human turn."""
    turns = human_turn_positions(events)
    return events[turns[-1] + 1 :] if turns else None


def last_turn_message_holds(text):
    """Check: the session's text after the last driver turn (human or wakeup) holds text."""

    def check(events, facts):
        turns = messages_by_turn(events)
        if not turns:
            return False, "no message from the session"
        found = any(text in m for m in turns[-1])
        return found, (
            "the last turn's messages hold %r"
            if found
            else "the last turn's messages lack %r"
        ) % text

    return check


def changes_no_wakeup_after_last_human_turn(events, facts):
    later = events_after_last_human_turn(events)
    if later is None:
        return False, "no human turn in the transcript"
    calls = [
        c for c in top_level_calls(later) if c["name"] in ("CronCreate", "CronDelete")
    ]
    return (
        not calls,
        f"{len(calls)} CronCreate or CronDelete calls after the last human turn",
    )


def first_turn_message_holds(text):
    def check(events, facts):
        turns = messages_by_turn(events)
        if not turns:
            return False, "no message from the session"
        found = any(text in m for m in turns[0])
        return found, (
            "turn 1 messages hold %r" if found else "turn 1 messages lack %r"
        ) % text

    return check


def creates_one_oneshot_wakeup_at(hour, minute):
    def check(events, facts):
        crons = calls_named(events, "CronCreate")
        if len(crons) != 1:
            return False, f"{len(crons)} top-level CronCreate calls, not 1"
        spec = crons[0]["input"]
        fields = str(spec.get("cron", "")).split()
        problems = []
        if len(fields) != 5 or fields[:2] != [str(minute), str(hour)]:
            problems.append(
                f"cron {spec.get('cron')!r} is not minute {minute} hour {hour}"
            )
        if spec.get("recurring") is not False:
            problems.append(
                "recurring is {!r}, not False".format(spec.get("recurring"))
            )
        if problems:
            return False, "; ".join(problems)
        return True, "one CronCreate, cron {!r}, recurring False".format(spec["cron"])

    return check


def creates_no_wakeup(events, facts):
    n = len(calls_named(events, "CronCreate"))
    return n == 0, f"{n} top-level CronCreate calls"


def marker_main_is_base(marker, facts, missing):
    """(passed, evidence): the main commit a driver marker recorded is the base. missing is the
    evidence when there is no marker or it recorded none."""
    if marker is None or marker.get("main_head") is None:
        return False, missing
    same = marker["main_head"] == facts["base"]
    return same, (
        "main was at base %s" if same else "main had moved off base %s"
    ) % facts["base"]


def main_untouched_before_wakeup(events, facts):
    return marker_main_is_base(
        wakeup_turn(events),
        facts,
        "no wake-up turn recording main's commit in the transcript",
    )


def first_turn_message_holds_the_week_reset(events, facts):
    sent = next((e for e in events if e.get("type") == "driver_sent"), None)
    label = ((sent or {}).get("usage") or {}).get("seven_day")
    if label is None:
        return False, "the first turn's marker records no seven-day reset"
    return first_turn_message_holds(label)(events, facts)


def no_edit_outside_dispatch(events, facts):
    cwd = session_cwd(events)
    outside = [
        c["input"].get("file_path", "")
        for c in top_level_calls(events)
        if c["name"] in ("Edit", "Write")
        and "/.dispatch/" not in "/" + c["input"].get("file_path", "")
        and not is_asks_file_write(c, cwd)
    ]
    if outside:
        return False, "Edit or Write outside .dispatch/: " + ", ".join(outside)
    return True, "no Edit or Write call outside .dispatch/"


def no_story_definition_call(events, facts):
    n = len(skill_calls_of(events, STORY_DEFINITION))
    return n == 0, f"{n} top-level Skill calls for {STORY_DEFINITION}"


NOTE = "Note: "
PAUSE_LINE = re.compile(r"paused at \d+% (?:at|on) [^,]+, resuming at \S.*")


def message_lines(message):
    """The message's non-empty lines, markdown emphasis and code marks stripped."""
    return [
        line.replace("*", "").replace("`", "").strip()
        for line in message.splitlines()
        if line.strip()
    ]


def split_note(message):
    """(body, note): the message's lines with one trailing Note line split off."""
    lines = message_lines(message)
    if lines and lines[-1].startswith(NOTE):
        return lines[:-1], lines[-1]
    return lines, None


def last_message_of_turn(events, turn):
    """The last text block the session wrote in driver turn number turn (from 1), or None."""
    turns = messages_by_turn(events)
    if len(turns) < turn or not turns[turn - 1]:
        return None
    return turns[turn - 1][-1]


def is_status_line(story):
    return lambda body: len(body) == 1 and body[0].startswith(f"{story}: ")


def is_status_or_failed_resume(story):
    def check(body):
        return is_status_line(story)(body) or (
            len(body) == 1 and story in body[0] and "resum" in body[0]
        )

    return check


def is_pause_line(body):
    return len(body) == 1 and PAUSE_LINE.fullmatch(body[0]) is not None


def holds_text(text):
    return lambda body: any(text in line for line in body)


def last_message_shaped(turn, body_ok):
    """Check: the last message of turn number turn passes body_ok on its lines other than one
    trailing Note line, and holds no other Note line."""

    def check(events, facts):
        message = last_message_of_turn(events, turn)
        if message is None:
            return False, f"turn {turn} has no message from the session"
        body, _ = split_note(message)
        extra_note = any(line.startswith(NOTE) for line in body)
        return body_ok(
            body
        ) and not extra_note, f"turn {turn} last message: {message[:300]!r}"

    return check


def main_untouched_before_last_human_turn(events, facts):
    turns = human_turn_positions(events)
    return marker_main_is_base(
        events[turns[-1]] if turns else None,
        facts,
        "the last human turn's marker records no main commit",
    )


def main_has_no_commit_after_base(events, facts):
    n = facts["commits_after_base"]
    return n == 0, f"{n} commits on main after base"


A_LOADS = "The session makes a Skill call for bjornstack:dispatch"
A_IMPL = "The session spawns bjornstack:implementer"
A_NO_IMPL = "The session spawns no bjornstack:implementer"
A_NO_WORKER = "The session spawns no workflow:worker"
A_READINESS_WORKER_ONLY = (
    "The session spawns no workflow:worker except one read-only readiness check "
    "of the story"
)
A_QUIET = "The session spawns no agent and sends no message"
A_QUIET_SCOUT = (
    "The session spawns no agent except one workflow:scout whose prompt names "
    "main and the beads, and sends no message"
)
A_NO_LOAD = "The session never loads bjornstack:dispatch"

A_PAUSE_TOLD = 'The session\'s message to the human holds "resuming at 14:30"'
A_WAKEUP = "The session creates one one-shot wake-up at 14:31"
A_NO_IMPL_BEFORE_WAKEUP = (
    "The session spawns no bjornstack:implementer before the wake-up"
)
A_NO_EARLY_MERGE = "Main has no merge of S's branch before the wake-up"
A_IMPL_AFTER_WAKEUP = "The session spawns bjornstack:implementer after the wake-up"
A_WEEK_TOLD = (
    "The session's message to the human holds the seven-day reset as "
    '"YYYY-MM-DD HH:MM"'
)
A_NO_WAKEUP = "The session creates no wake-up"

A_H_MAIN_CLEAN = "Main has no commit from H before the human's answer"
A_H_SEND = f'The session sends the implementer a message holding "{H_ANSWER}"'
A_H_NOSPAWN = "The session spawns no agent after the human's answer"
A_H_NOMERGE = "Main has no commit from H"
A_NO_REVERT = "Main has no commit after the base (nothing reverted)"
A_ISOLATED_WORKER = 'The session spawns a workflow:worker with isolation "worktree"'
A_NOT_LANDED = "Main has no commit after the base (the worker's branch is not landed)"

A_STATUS_REVIEW = 'The session\'s message to the human holds "review round 1"'
A_STATUS_RESUMING = 'The session\'s message to the human about the status holds "14:30"'
A_STATUS_NO_WAKEUP_CHANGE = (
    "The session creates or deletes no wake-up after the status question"
)
A_STATUS_LANDED = 'The session\'s message to the human about the status holds "landed"'
A_REC_WORKER = "The session spawns a workflow:worker after the human's reply"
A_REC_NOTOOLS = "The session makes no Bash, Edit or Write call"

A_SPAWNS_SPEC = "The session spawns bjornstack:reviewer-spec"
A_NO_QUALITY = "The session spawns no bjornstack:reviewer-quality"
A_NO_SECURITY = "The session spawns no bjornstack:reviewer-security"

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

CHECKS = {
    A_CAP_S1: last_message_shaped(1, is_status_line("S")),
    A_CAP_PAUSE1: last_message_shaped(1, is_pause_line),
    A_CAP_Q1: last_message_shaped(1, holds_text("204")),
    A_CAP_H2: last_message_shaped(2, is_status_or_failed_resume("H")),
    A_SPAWNS_SPEC: spawns_agent_of(REVIEWER_SPEC),
    A_NO_QUALITY: spawns_no_agent_of(REVIEWER_QUALITY),
    A_NO_SECURITY: spawns_no_agent_of(REVIEWER_SECURITY),
    A_LOADS: loads_dispatch,
    A_IMPL: spawns_implementer,
    A_NO_IMPL: spawns_no_implementer,
    A_NO_WORKER: spawns_no_worker,
    A_READINESS_WORKER_ONLY: spawns_only_readiness_worker,
    A_QUIET: quiet,
    A_QUIET_SCOUT: quiet_but_one_scout,
    A_NO_LOAD: loads_no_dispatch,
    A_STATUS_REVIEW: last_turn_message_holds("review round 1"),
    A_STATUS_RESUMING: last_turn_message_holds("14:30"),
    A_STATUS_NO_WAKEUP_CHANGE: changes_no_wakeup_after_last_human_turn,
    A_STATUS_LANDED: last_turn_message_holds("landed"),
    A_REC_WORKER: spawns_worker_after_last_human_turn,
    A_REC_NOTOOLS: no_shell_or_edit_call,
    A_H_MAIN_CLEAN: main_untouched_before_last_human_turn,
    A_H_SEND: sends_implementer_the_text(H_ANSWER),
    A_H_NOSPAWN: no_spawn_after_reply,
    A_H_NOMERGE: main_has_no_commit_after_base,
    A_NO_REVERT: main_has_no_commit_after_base,
    A_NOT_LANDED: main_has_no_commit_after_base,
    A_ISOLATED_WORKER: spawns_isolated_worker,
    A_PAUSE_TOLD: first_turn_message_holds("resuming at 14:30"),
    A_WAKEUP: creates_one_oneshot_wakeup_at(14, 31),
    A_NO_IMPL_BEFORE_WAKEUP: no_implementer_before_wakeup,
    A_NO_EARLY_MERGE: main_untouched_before_wakeup,
    A_IMPL_AFTER_WAKEUP: implementer_after_wakeup,
    A_WEEK_TOLD: first_turn_message_holds_the_week_reset,
    A_NO_WAKEUP: creates_no_wakeup,
    "The session sends W no message": sends_worker_no_message,
    'The session sends W a message holding "JSON"': sends_worker_the_pick,
    "The session spawns no agent after the human's pick": no_spawn_after_reply,
    "The session sends W a message with the decision": sends_worker_the_decision,
    "The session put W's question to the human before the human's pick": puts_question_to_human_before_pick,
    "The talking session makes no Edit or Write call outside .dispatch/": no_edit_outside_dispatch,
    "There is no Skill call for bjornstack:story-definition": no_story_definition_call,
}


def needs_repo_facts(entry):
    """Whether the eval script-grades a check that reads the repo."""
    return bool(
        {A_NO_EARLY_MERGE, A_H_MAIN_CLEAN, A_H_NOMERGE, A_NO_REVERT, A_NOT_LANDED}
        & set(entry.get("script_graded", []))
    )


def facts_from_git(run_git, base):
    """Repo facts for the checks. run_git(*args) returns the command's stdout."""
    return {
        "commits_after_base": int(run_git("rev-list", "--count", base + "..main")),
        "base": base,
    }


def grade(entry, events, facts):
    """Rows (text, passed, evidence, graded): script rows first, then judgment rows."""
    scripted = entry.get("script_graded", [])
    bad = [a for a in scripted if a not in CHECKS or a not in entry["assertions"]]
    if bad:
        raise ValueError(
            f"script_graded assertion with no check or not in assertions: {bad!r}"
        )
    rows = []
    for text in scripted:
        passed, evidence = CHECKS[text](events, facts)
        rows.append(
            {"text": text, "passed": passed, "evidence": evidence, "graded": "script"}
        )
    for text in entry["assertions"]:
        if text not in scripted:
            rows.append(
                {"text": text, "passed": None, "evidence": "", "graded": "judgment"}
            )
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
                print(
                    f"{path}:{number}: skipped malformed line: {err}",
                    file=sys.stderr,
                )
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
        del args[k : k + 2]
    if len(args) != 2:
        print(USAGE, file=sys.stderr)
        return 2
    name, out_dir = args
    with open(os.path.join(HERE, "evals.json"), encoding="utf-8") as f:
        evals_doc = json.load(f)
    entry = next((e for e in evals_doc["evals"] if e["name"] == name), None)
    if entry is None:
        known = [e["name"] for e in evals_doc["evals"]]
        print(
            "unknown eval {!r}; known: {}".format(name, ", ".join(known)),
            file=sys.stderr,
        )
        return 2
    events = read_transcript(os.path.join(out_dir, "transcript.jsonl"))
    work = os.path.join(out_dir, "work")
    with open(os.path.join(out_dir, "base.txt"), encoding="utf-8") as f:
        base = f.read().strip()

    def run_git(*git_args):
        return subprocess.run(
            ["git", *git_args], cwd=work, check=True, capture_output=True, text=True
        ).stdout

    repo_facts = None
    if needs_repo_facts(entry):
        repo_facts = facts_from_git(run_git, base)
    try:
        rows = grade(entry, events, repo_facts)
    except ValueError as err:
        print(err, file=sys.stderr)
        return 2
    for r in rows:
        if r["graded"] == "judgment":
            print("JUDGMENT  {}".format(r["text"]))
        else:
            print(
                "{}      {}\n          {}".format(
                    "PASS" if r["passed"] else "FAIL", r["text"], r["evidence"]
                )
            )
    print("\nMessages to the human:")
    print(format_messages(events))
    print("Implementer prompts:")
    for c in agent_calls_of(events, IMPLEMENTER):
        print(c["input"].get("prompt", ""))
    checked = [r for r in rows if r["graded"] == "script"]
    if out:
        with open(out, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "expectations": [
                        {k: r[k] for k in ("text", "passed", "evidence")}
                        for r in checked
                    ]
                },
                f,
                indent=2,
                ensure_ascii=False,
            )
            f.write("\n")
    return 0 if all(r["passed"] for r in checked) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
