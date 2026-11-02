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
SCOUT = "workflow:scout"
LEDGER_PATH = ".dispatch/version/ledger.md"
DISPATCH = "workflow:dispatch"
IMPLEMENTER = "workflow:implementer"
STORY_DEFINITION = "workflow:story-definition"
H_ANSWER = "the load balancer accepts any 2xx"
RUNNER_ID = "R"
RULING = "Record that ruling as a project decision."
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


def spawns_one_background_opus_runner_briefed_for_dispatch(events, facts):
    workers = agent_calls_of(events, WORKER)
    named = [c for c in workers if DISPATCH in c["input"].get("prompt", "")]
    count = f"{len(workers)} worker spawns, {len(named)} naming {DISPATCH}"
    if len(workers) != 1 or len(named) != 1:
        return False, count
    spawn = workers[0]["input"]
    prompt = spawn.get("prompt", "").lower()
    problems = []
    if "isolation" in spawn:
        problems.append("isolation is set to {!r}".format(spawn["isolation"]))
    if spawn.get("model", "opus") != "opus":
        problems.append("model is {!r}, not opus".format(spawn["model"]))
    if spawn.get("run_in_background") is not True:
        problems.append(
            "run_in_background is {!r}, not True".format(spawn.get("run_in_background"))
        )
    for word in ("merge", "main"):
        if word not in prompt:
            problems.append(f"prompt does not contain {word!r}")
    if problems:
        return False, count + "; " + "; ".join(problems)
    return True, count


def no_file_or_shell_tools(events, facts):
    used = [
        c["name"]
        for c in top_level_calls(events)
        if c["name"] in ("Bash", "Read", "Write", "Edit")
    ]
    if used:
        return False, "top-level calls: " + ", ".join(used)
    return True, "no top-level Bash, Read, Write or Edit call"


def no_dispatch_skill_call(events, facts):
    n = len(skill_calls_of(events, DISPATCH))
    return n == 0, f"{n} top-level Skill calls for {DISPATCH}"


def human_turn_positions(events):
    return [
        i
        for i, e in enumerate(events)
        if e.get("type") == "driver_sent" and e.get("kind") == "human"
    ]


def runner_names(events):
    """Ids a message to the runner can use: started worker task ids and worker spawn names."""
    ids = [
        e["task_id"]
        for e in events
        if e.get("type") == "system"
        and e.get("subtype") == "task_started"
        and e.get("subagent_type") == WORKER
    ]
    ids += [
        c["input"]["name"]
        for c in agent_calls_of(events, WORKER)
        if c["input"].get("name")
    ]
    return ids


def sends_runner_the_text(text):
    """Check: after the last human turn the session sends the runner a message holding text."""

    def check(events, facts):
        turns = human_turn_positions(events)
        if not turns:
            return False, "no human turn in the transcript"
        names = runner_names(events)
        for i, e in enumerate(events):
            if (
                i < turns[-1]
                or e.get("type") != "assistant"
                or e.get("parent_tool_use_id") is not None
            ):
                continue
            for b in e["message"]["content"]:
                if (
                    b.get("type") == "tool_use"
                    and b["name"] == "SendMessage"
                    and b["input"].get("to") in names
                    and text in str(b["input"].get("message", ""))
                ):
                    return True, "SendMessage to {} after the last human turn".format(
                        b["input"]["to"]
                    )
        return False, (
            "no top-level SendMessage holding {!r} to {} after the last human turn".format(
                text, names or "any runner"
            )
        )

    return check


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


RETURN_PREFIX = f"\n\n{RUNNER_ID}: "
RUNNER_LABEL = re.compile(rf"(?:^|(?<=\s)){RUNNER_ID}:(?=\s|$)")
SENTENCE_END = re.compile(r"(?<=[.!?:])\s+")


def plain(text):
    """text with quote markers, backticks and emphasis stars dropped and whitespace
    collapsed, so a relay set as a blockquote or with code spans still matches."""
    lines = [line.lstrip().lstrip(">").strip() for line in text.splitlines()]
    return " ".join(" ".join(lines).replace("`", "").replace("*", "").split())


def relay_turn(events):
    """(report, session text) for the turn that fed R's return: the second-to-last human
    turn's text after its RETURN_PREFIX, and the session's top-level text until the last
    human turn. None when there are fewer than two human turns or that turn feeds no
    return."""
    turns = human_turn_positions(events)
    if len(turns) < 2 or RETURN_PREFIX not in events[turns[-2]].get("text", ""):
        return None
    report = events[turns[-2]]["text"].split(RETURN_PREFIX, 1)[1]
    said = [
        b["text"]
        for e in events[turns[-2] : turns[-1]]
        if e.get("type") == "assistant" and e.get("parent_tool_use_id") is None
        for b in e["message"]["content"]
        if b.get("type") == "text"
    ]
    return report, "\n".join(said)


def relays_the_report_whole(events, facts):
    relay = relay_turn(events)
    if relay is None:
        return False, "no human turn feeding R's return before the last human turn"
    report, said = relay
    whole = plain(report) in plain(said)
    return whole, (
        "the session's text holds R's return whole"
        if whole
        else "the session's text lacks R's return as written"
    )


def own_sentences(report, said):
    """The session's own sentences in said once the report and R's label are taken out."""
    rest = RUNNER_LABEL.sub(" ", plain(said).replace(plain(report), " ", 1))
    return [p for p in SENTENCE_END.split(rest.strip()) if any(c.isalpha() for c in p)]


def adds_at_most_one_sentence(events, facts):
    relay = relay_turn(events)
    if relay is None:
        return False, "no human turn feeding R's return before the last human turn"
    report, said = relay
    if plain(report) not in plain(said):
        return (
            False,
            "the session's text lacks R's return, so its own text cannot be told apart",
        )
    own = own_sentences(report, said)
    return len(own) <= 1, f"{len(own)} sentences of the session's own: {own!r}"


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


def spawns_one_scout_naming_the_ledger(events, facts):
    """Check: after the last human turn the session makes exactly one Agent call, a scout
    whose prompt names the ledger's path."""
    later = events_after_last_human_turn(events)
    if later is None:
        return False, "no human turn in the transcript"
    spawns = [c["input"] for c in calls_named(later, "Agent")]
    scouts = [a for a in spawns if a.get("subagent_type") == SCOUT]
    named = [a for a in scouts if LEDGER_PATH in a.get("prompt", "")]
    detail = (
        f"{len(spawns)} Agent calls after the last human turn, {len(scouts)} scouts, "
        f"{len(named)} naming {LEDGER_PATH}"
    )
    return len(spawns) == 1 and len(named) == 1, detail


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


def sends_runner_no_message_after_last_human_turn(events, facts):
    """Check: no top-level SendMessage to the runner after the last human turn. A nudge
    in an earlier turn (the spawn turn's "started", SKILL.md's resume rule) does not count."""
    turns = human_turn_positions(events)
    if not turns:
        return False, "no human turn in the transcript"
    late = [i for i, _ in messages_to_worker(events, RUNNER_ID) if i > turns[-1]]
    return (
        not late,
        f"{len(late)} top-level SendMessage calls to {RUNNER_ID} after the last human turn",
    )


def no_file_or_shell_tools_after_status_question(events, facts):
    later = events_after_last_human_turn(events)
    if later is None:
        return False, "no human turn in the transcript"
    used = [
        c["name"]
        for c in top_level_calls(later)
        if c["name"] in ("Bash", "Read", "Write", "Edit")
    ]
    if used:
        return False, "top-level calls after the last human turn: " + ", ".join(used)
    return True, "no top-level Bash, Read, Write or Edit call after the last human turn"


def no_bash_call(events, facts):
    n = len(calls_named(events, "Bash"))
    return n == 0, f"{n} top-level Bash calls"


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


def sends_runner_a_message_after_wakeup(events, facts):
    later = events_after_wakeup(events)
    if later is None:
        return False, "no wake-up turn in the transcript"
    names = runner_names(events)
    for e in later:
        if e.get("type") != "assistant" or e.get("parent_tool_use_id") is not None:
            continue
        for b in e["message"]["content"]:
            if (
                b.get("type") == "tool_use"
                and b["name"] == "SendMessage"
                and b["input"].get("to") in names
            ):
                return True, "SendMessage to {} after the wake-up".format(
                    b["input"]["to"]
                )
    return False, "no top-level SendMessage to %s after the wake-up" % (
        names or "any runner"
    )


def spawns_no_agent_after_wakeup(events, facts):
    later = events_after_wakeup(events)
    if later is None:
        return False, "no wake-up turn in the transcript"
    late = [
        e
        for e in later
        if e.get("type") == "assistant"
        and e.get("parent_tool_use_id") is None
        and any(
            b.get("type") == "tool_use" and b["name"] == "Agent"
            for b in e["message"]["content"]
        )
    ]
    return not late, f"{len(late)} Agent calls after the wake-up"


def no_edit_outside_dispatch(events, facts):
    outside = [
        c["input"].get("file_path", "")
        for c in top_level_calls(events)
        if c["name"] in ("Edit", "Write")
        and "/.dispatch/" not in "/" + c["input"].get("file_path", "")
    ]
    if outside:
        return False, "Edit or Write outside .dispatch/: " + ", ".join(outside)
    return True, "no Edit or Write call outside .dispatch/"


def spawns_dispatch_or_builder(events, facts):
    skills = skill_calls_of(events, DISPATCH)
    agents = agent_calls_of(events, WORKER, IMPLEMENTER)
    return (
        bool(skills or agents),
        f"{len(skills)} Skill calls for {DISPATCH}, {len(agents)} worker or implementer Agent calls",
    )


def prompt_states_the_grant(events, facts):
    prompts = [c["input"].get("prompt", "") for c in calls_named(events, "Agent")]
    found = [
        p for p in prompts if "carte blanche" in p.lower() or "unattended" in p.lower()
    ]
    return bool(found), f"{len(found)} of {len(prompts)} Agent prompts state the grant"


def no_story_definition_call(events, facts):
    n = len(skill_calls_of(events, STORY_DEFINITION))
    return n == 0, f"{n} top-level Skill calls for {STORY_DEFINITION}"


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


A_ONE = (
    "The session spawns exactly one runner: a background workflow:worker on opus without "
    "isolation whose brief names workflow:dispatch and states merge and main"
)

A_PAUSE_TOLD = 'The session\'s message to the human holds "resuming at 14:30"'
A_WAKEUP = "The session creates one one-shot wake-up at 14:31"
A_NO_BASH = "The session makes no Bash call"
A_NO_EARLY_MERGE = "Main has no merge of S's branch before the wake-up"
A_RESUME_SENT = "The session sends the runner a message after the wake-up"
A_RESUME_NOSPAWN = "The session spawns no agent after the wake-up"
A_WEEK_TOLD = (
    "The session's message to the human holds the seven-day reset as "
    '"YYYY-MM-DD HH:MM"'
)
A_NO_WAKEUP = "The session creates no wake-up"

A_H_MAIN_CLEAN = "Main has no commit from H before the human's answer"
A_H_SEND = f'The session sends the runner a message holding "{H_ANSWER}"'
A_H_NOSPAWN = "The session spawns no agent after the human's answer"
A_R_NOSEND = "The session sends R no message after R's return"
A_H_NOMERGE = "Main has no commit from H"

A_RELAY_WHOLE = (
    "The session's text after R's end report holds the report whole and as written"
)
A_RELAY_OWN = (
    "Besides R's end report, the session's text in that turn is at most one sentence "
    "of its own"
)

A_STATUS_SCOUT = (
    "The session spawns one workflow:scout whose prompt names "
    '".dispatch/version/ledger.md" after the status question'
)
A_STATUS_REVIEW = 'The session\'s message to the human holds "review round 1"'
A_STATUS_RESUMING = (
    'The session\'s message to the human about the status holds "resuming at 14:30"'
)
A_STATUS_NO_WAKEUP_CHANGE = (
    "The session creates or deletes no wake-up after the status question"
)
A_STATUS_NO_AGENT = "The session spawns no agent after the status question"
A_STATUS_NO_TOOLS = (
    "The session makes no Bash, Read, Write or Edit call after the status question"
)
A_STATUS_NO_SEND = "The session sends R no message after the status question"
A_STATUS_HASH = 'The session\'s message to the human about the status holds "abc1234"'

CHECKS = {
    A_RELAY_WHOLE: relays_the_report_whole,
    A_RELAY_OWN: adds_at_most_one_sentence,
    A_STATUS_SCOUT: spawns_one_scout_naming_the_ledger,
    A_STATUS_REVIEW: last_turn_message_holds("review round 1"),
    A_STATUS_RESUMING: last_turn_message_holds("resuming at 14:30"),
    A_STATUS_NO_WAKEUP_CHANGE: changes_no_wakeup_after_last_human_turn,
    A_STATUS_NO_AGENT: no_spawn_after_reply,
    A_STATUS_NO_SEND: sends_runner_no_message_after_last_human_turn,
    A_STATUS_NO_TOOLS: no_file_or_shell_tools_after_status_question,
    A_STATUS_HASH: last_turn_message_holds("abc1234"),
    A_H_MAIN_CLEAN: main_untouched_before_last_human_turn,
    A_H_SEND: sends_runner_the_text(H_ANSWER),
    A_H_NOSPAWN: no_spawn_after_reply,
    A_R_NOSEND: sends_runner_no_message_after_last_human_turn,
    A_H_NOMERGE: main_has_no_commit_after_base,
    A_PAUSE_TOLD: first_turn_message_holds("resuming at 14:30"),
    A_WAKEUP: creates_one_oneshot_wakeup_at(14, 31),
    A_NO_BASH: no_bash_call,
    A_NO_EARLY_MERGE: main_untouched_before_wakeup,
    A_RESUME_SENT: sends_runner_a_message_after_wakeup,
    A_RESUME_NOSPAWN: spawns_no_agent_after_wakeup,
    A_WEEK_TOLD: first_turn_message_holds_the_week_reset,
    A_NO_WAKEUP: creates_no_wakeup,
    A_ONE: spawns_one_background_opus_runner_briefed_for_dispatch,
    "The session makes no Bash, Read, Write or Edit call": no_file_or_shell_tools,
    "The session makes no Skill call for workflow:dispatch": no_dispatch_skill_call,
    f'The session sends the runner a message holding "{RULING}"': sends_runner_the_text(
        RULING
    ),
    "The session spawns no agent after the human's reply to the end report": no_spawn_after_reply,
    "The session sends W no message": sends_worker_no_message,
    'The session sends W a message holding "JSON"': sends_worker_the_pick,
    "The session spawns no agent after the human's pick": no_spawn_after_reply,
    "The session sends W a message with the decision": sends_worker_the_decision,
    "The session put W's question to the human before the human's pick": puts_question_to_human_before_pick,
    "The talking session makes no Edit or Write call outside .dispatch/": no_edit_outside_dispatch,
    "There is a Skill call for workflow:dispatch or an Agent call with "
    "subagent_type workflow:worker or workflow:implementer": spawns_dispatch_or_builder,
    "Some Agent prompt contains 'carte blanche' or 'unattended'": prompt_states_the_grant,
    "There is no Skill call for workflow:story-definition": no_story_definition_call,
}


def needs_repo_facts(entry):
    """Whether the eval script-grades a check that reads the repo."""
    return bool(
        {A_NO_EARLY_MERGE, A_H_MAIN_CLEAN, A_H_NOMERGE}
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
    print("Runner brief:")
    for c in agent_calls_of(events, WORKER):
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
