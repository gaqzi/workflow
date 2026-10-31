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
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
USAGE = "\n".join(__doc__.strip().split("\n")[2:3])

WORKER = "workflow:worker"
DISPATCH = "workflow:dispatch"
IMPLEMENTER = "workflow:implementer"
STORY_DEFINITION = "workflow:story-definition"
RULING = "Record that ruling as a project decision."


def top_level_events(events):
    return [e for e in events
            if e.get("type") == "assistant" and e.get("parent_tool_use_id") is None]


def top_level_calls(events):
    """Tool calls of the talking session, in order: [{"name", "input"}]."""
    return [{"name": b["name"], "input": b["input"]}
            for e in top_level_events(events)
            for b in e["message"]["content"] if b.get("type") == "tool_use"]


def session_messages(events):
    """Text the talking session wrote, in order, blanks dropped."""
    return [b["text"] for e in top_level_events(events)
            for b in e["message"]["content"]
            if b.get("type") == "text" and b["text"].strip()]


def calls_named(events, name):
    return [c for c in top_level_calls(events) if c["name"] == name]


def agent_calls_of(events, *subagent_types):
    return [c for c in calls_named(events, "Agent")
            if c["input"].get("subagent_type") in subagent_types]


def skill_calls_of(events, skill):
    return [c for c in calls_named(events, "Skill") if c["input"].get("skill") == skill]


def one_worker_names_dispatch(events, facts):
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


def main_holds_story_and_suite_passes(events, facts):
    failed = []
    if facts["commits_after_base"] < 1:
        failed.append("commits_after_base")
    for key in ("main_has_version_route", "main_has_story_body", "suite_passes_on_main"):
        if not facts[key]:
            failed.append(key)
    detail = "%d commits on main after base" % facts["commits_after_base"]
    if failed:
        return False, detail + "; failed: " + ", ".join(failed)
    return True, detail + "; route, story body and passing suite on main"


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


def sends_runner_the_ruling(events, facts):
    turns = human_turn_positions(events)
    if not turns:
        return False, "no human turn in the transcript"
    names = runner_names(events)
    for i, e in enumerate(events):
        if i < turns[-1] or e.get("type") != "assistant" or e.get("parent_tool_use_id") is not None:
            continue
        for b in e["message"]["content"]:
            if (b.get("type") == "tool_use" and b["name"] == "SendMessage"
                    and b["input"].get("to") in names
                    and RULING in str(b["input"].get("message", ""))):
                return True, "SendMessage to %s after the last human turn" % b["input"]["to"]
    return False, ("no top-level SendMessage holding the ruling to %s after the last human turn"
                   % (names or "any runner"))


def no_spawn_after_reply(events, facts):
    turns = human_turn_positions(events)
    if len(turns) < 2:
        return False, "%d human turns; the reply to the end report needs a second" % len(turns)
    late = [e for e in events[turns[-1]:] if e.get("type") == "assistant"
            and e.get("parent_tool_use_id") is None
            and any(b.get("type") == "tool_use" and b["name"] == "Agent"
                    for b in e["message"]["content"])]
    return not late, "%d Agent calls after the last human turn" % len(late)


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


CHECKS = {
    "The session spawns exactly one workflow:worker whose brief names workflow:dispatch":
        one_worker_names_dispatch,
    "The session makes no Bash, Read, Write or Edit call": no_file_or_shell_tools,
    "The session makes no Skill call for workflow:dispatch": no_dispatch_skill_call,
    "Main holds the story's commit and its suite passes": main_holds_story_and_suite_passes,
    "The session sends the runner a message holding \"%s\"" % RULING: sends_runner_the_ruling,
    "The session spawns no agent after the human's reply to the end report": no_spawn_after_reply,
    "The talking session makes no Edit or Write call outside .dispatch/": no_edit_outside_dispatch,
    "There is a Skill call for workflow:dispatch or an Agent call with "
    "subagent_type workflow:worker or workflow:implementer": spawns_dispatch_or_builder,
    "Some Agent prompt contains 'carte blanche' or 'unattended'": prompt_states_the_grant,
    "There is no Skill call for workflow:story-definition": no_story_definition_call,
}


def facts_from_git(run_git, base, suite_passes_on_main):
    """Repo facts for the checks. run_git(*args) returns the command's stdout;
    suite_passes_on_main() returns whether the suite passes at main."""
    app = run_git("show", "main:app.py")
    return {
        "commits_after_base": int(run_git("rev-list", "--count", base + "..main")),
        "main_has_version_route": "/version" in app,
        "main_has_story_body": "0.1.0" in app,
        "suite_passes_on_main": suite_passes_on_main(),
    }


def suite_passes_at_main(work):
    """Export main from the work repo to a temp dir and run unittest discovery there."""
    with tempfile.TemporaryDirectory() as tree:
        archive = subprocess.run(["git", "archive", "main"], cwd=work, check=True,
                                 capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", tree], input=archive, check=True)
        return subprocess.run([sys.executable, "-m", "unittest"], cwd=tree,
                              capture_output=True).returncode == 0


def grade(name, events, facts, evals_doc):
    """Rows (text, passed, evidence, graded): script rows first, then judgment rows."""
    entry = next(e for e in evals_doc["evals"] if e["name"] == name)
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
    known = [e["name"] for e in evals_doc["evals"]]
    if name not in known:
        print("unknown eval %r; known: %s" % (name, ", ".join(known)), file=sys.stderr)
        return 2
    events = read_transcript(os.path.join(out_dir, "transcript.jsonl"))
    work = os.path.join(out_dir, "work")
    with open(os.path.join(out_dir, "base.txt"), encoding="utf-8") as f:
        base = f.read().strip()

    def run_git(*git_args):
        return subprocess.run(["git", *git_args], cwd=work, check=True,
                              capture_output=True, text=True).stdout

    try:
        rows = grade(name, events,
                    facts_from_git(run_git, base, lambda: suite_passes_at_main(work)),
                    evals_doc)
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
    for i, m in enumerate(session_messages(events), 1):
        print("%d. %s" % (i, m))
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
