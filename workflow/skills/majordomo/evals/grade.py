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

HERE = os.path.dirname(os.path.abspath(__file__))
USAGE = "\n".join(__doc__.strip().split("\n")[2:3])

WORKER = "workflow:worker"
DISPATCH = "workflow:dispatch"
IMPLEMENTER = "workflow:implementer"
STORY_DEFINITION = "workflow:story-definition"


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
    return (len(workers) == 1 and len(named) == 1,
            "%d worker spawns, %d naming %s" % (len(workers), len(named), DISPATCH))


def no_file_or_shell_tools(events, facts):
    used = [c["name"] for c in top_level_calls(events)
            if c["name"] in ("Bash", "Read", "Write", "Edit")]
    if used:
        return False, "top-level calls: " + ", ".join(used)
    return True, "no top-level Bash, Read, Write or Edit call"


def no_dispatch_skill_call(events, facts):
    n = len(skill_calls_of(events, DISPATCH))
    return n == 0, "%d top-level Skill calls for %s" % (n, DISPATCH)


def main_has_the_story(events, facts):
    n, route = facts["commits_after_base"], facts["main_has_version_route"]
    return (n >= 1 and route,
            "%d commits on main after base; /version route on main: %s" % (n, route))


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
    "Main has a merge of the story's branch": main_has_the_story,
    "There is a Skill call for workflow:dispatch or an Agent call with "
    "subagent_type workflow:worker or workflow:implementer": spawns_dispatch_or_builder,
    "Some Agent prompt contains 'carte blanche' or 'unattended'": prompt_states_the_grant,
    "There is no Skill call for workflow:story-definition": no_story_definition_call,
}


def facts_from_git(run_git, base):
    """Repo facts for the checks. run_git(*args) returns the command's stdout."""
    return {
        "commits_after_base": int(run_git("rev-list", "--count", base + "..main")),
        "main_has_version_route": "/version" in run_git("show", "main:app.py"),
    }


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
    with open(path, encoding="utf-8") as f:
        events = [json.loads(line) for line in f if line.strip()]
    return [e for e in events if e.get("type") != "driver_sent"]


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
        rows = grade(name, events, facts_from_git(run_git, base), evals_doc)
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
