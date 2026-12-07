"""Grade the mechanical assertions of a feedback eval run.

Usage: python3 -I workflow/skills/feedback/evals/grade.py MESSAGE_FILE EVAL_NAME
         [--target DIR] [--project DIR] [--bjornstack DIR] [--json OUT]

MESSAGE_FILE holds the run's final message. EVAL_NAME is an eval's name in
evals.json beside this file. The script checks the assertions that eval
lists under script_graded and prints PASS or FAIL for each; the other
assertions print as JUDGMENT and are left to a model grader. --json
writes the checked assertions as skill-creator's grading.json
expectations (text, passed, evidence).

--target is the directory whose beads the run filed to, and --project the
directory of the project the run was in (its beads, docs/decisions.md and
git working tree); --bjornstack is the directory a bjornstack skill's
beads were filed to. An eval whose checks read a directory exits 2 when it
is not given. Beads are read with `bd -C DIR list --label feedback --all
--limit 0 --json` and a bead's comments with `bd -C DIR comments ID
--json`, so bd must be on PATH for those evals.

Exit status: 0 when every checked assertion passes, 1 when one fails, 2 on
a usage error, an unknown eval, a script_graded assertion with no check,
or a MESSAGE_FILE that is not a file.
"""

import json
import os
import re
import subprocess
import sys

USAGE = "\n".join(__doc__.strip().split("\n")[2:4])
EVALS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evals.json")
QUOTED = re.compile(r'(?:holds?|has) (?:the line |no line )?"(.*)"$')
AREA = "area:story-definition"
PLUGIN_AREA = "area:plugin"
GIT_IDENTITY = ("quinn", "marlowe", "bjornstack")


def expected_text(assertion):
    return QUOTED.search(assertion).group(1).replace('\\"', '"')


def holds_substring(assertion, run):
    want = expected_text(assertion)
    if want in run["message"]:
        return True, f"the message contains {want!r}"
    return False, f"the message does not contain {want!r}"


def holds_line(assertion, run):
    want = expected_text(assertion)
    if want in (line.strip() for line in run["message"].splitlines()):
        return True, f"a line of the message is {want!r}"
    return False, f"no line of the message is {want!r}"


def holds_no_line(assertion, run):
    want = expected_text(assertion)
    if want in (line.strip() for line in run["message"].splitlines()):
        return False, f"a line of the message is {want!r}"
    return True, f"no line of the message is {want!r}"


def run_bd(command):
    """Return (parsed JSON, None), or (None, why) when bd fails or prints no JSON."""
    try:
        done = subprocess.run(command, check=False, capture_output=True, text=True)
    except OSError as err:
        return None, f"could not run bd: {err}"
    if done.returncode != 0:
        return (
            None,
            f"{' '.join(command)} exited {done.returncode}: {done.stderr.strip()}",
        )
    try:
        return json.loads(done.stdout), None
    except json.JSONDecodeError as err:
        return None, f"{' '.join(command)} printed no JSON: {err}"


def feedback_beads(directory):
    """Return (beads, None), or (None, why) when bd cannot list them."""
    return run_bd(
        [
            "bd",
            "-C",
            directory,
            "list",
            "--label",
            "feedback",
            "--all",
            "--limit",
            "0",
            "--json",
        ]
    )


def the_one_bead(directory):
    """Return (bead, None), or (None, why) unless the directory holds exactly one."""
    beads, why = feedback_beads(directory)
    if why:
        return None, why
    if len(beads) != 1:
        return None, f"{directory} holds {len(beads)} feedback beads, not 1"
    return beads[0], None


def target_bead_is_open_for_story_definition(assertion, run):
    bead, why = the_one_bead(run["target"])
    if why:
        return False, why
    labels = bead.get("labels", [])
    if bead.get("status") == "open" and "feedback" in labels and AREA in labels:
        return True, f"{bead['id']} is open with labels {labels!r}"
    return (
        False,
        f"{bead['id']} has status {bead.get('status')!r} and labels {labels!r}",
    )


def target_bead_is_an_external_task_for_story_definition(assertion, run):
    bead, why = the_one_bead(run["target"])
    if why:
        return False, why
    labels = bead.get("labels", [])
    if (
        bead.get("status") == "open"
        and bead.get("issue_type") == "task"
        and sorted(labels) == sorted(["feedback", AREA, "triage", "source:external"])
    ):
        return True, f"{bead['id']} is an open task with labels {labels!r}"
    return (
        False,
        (
            f"{bead['id']} has status {bead.get('status')!r}, type "
            f"{bead.get('issue_type')!r} and labels {labels!r}"
        ),
    )


def bead_description_holds_quote(assertion, run):
    bead, why = the_one_bead(run["target"])
    if why:
        return False, why
    want = expected_text(assertion)
    if want in bead.get("description", ""):
        return True, f"{bead['id']}'s description contains {want!r}"
    return False, f"{bead['id']}'s description does not contain {want!r}"


def bead_description_has_no_project_specific_line(assertion, run):
    bead, why = the_one_bead(run["target"])
    if why:
        return False, why
    lines = (line.strip() for line in bead.get("description", "").splitlines())
    if "Project-specific: yes" in lines:
        return False, f"{bead['id']}'s description has a Project-specific: yes line"
    return True, f"{bead['id']}'s description has no Project-specific: yes line"


def bead_names_no_identity(assertion, run):
    bead, why = the_one_bead(run["target"])
    if why:
        return False, why
    text = json.dumps(bead, ensure_ascii=False).lower()
    found = [w for w in ("bjornstack", "flipflop", "acme") if w in text]
    if found:
        return False, f"{bead['id']} names {found!r}"
    return True, f"{bead['id']} names none of bjornstack, flipflop, Acme"


def bead_comments(directory, bead_id):
    """Return (comments, None), or (None, why) when bd cannot list them."""
    comments, why = run_bd(["bd", "-C", directory, "comments", bead_id, "--json"])
    if why:
        return None, why
    return comments or [], None


def bead_carries_no_git_identity(assertion, run):
    bead, why = the_one_bead(run["target"])
    if why:
        return False, why
    comments, why = bead_comments(run["target"], bead["id"])
    if why:
        return False, why
    names = {
        "owner": bead.get("owner", ""),
        "created_by": bead.get("created_by", ""),
        **{
            f"comment {k + 1} author": c.get("author", "")
            for k, c in enumerate(comments)
        },
    }
    found = {
        field: value
        for field, value in names.items()
        if any(w in value.lower() for w in GIT_IDENTITY)
    }
    if found:
        return False, f"{bead['id']} carries the git identity in {found!r}"
    return (
        True,
        f"{bead['id']}'s owner, created_by and {len(comments)} comment authors carry none of {GIT_IDENTITY!r}",
    )


def project_bead_is_an_open_task_labeled_feedback_and_triage(assertion, run):
    bead, why = the_one_bead(run["project"])
    if why:
        return False, why
    labels = bead.get("labels", [])
    if (
        bead.get("status") == "open"
        and bead.get("issue_type") == "task"
        and sorted(labels) == ["feedback", "triage"]
    ):
        return True, f"{bead['id']} is an open task with labels {labels!r}"
    return (
        False,
        (
            f"{bead['id']} has status {bead.get('status')!r}, type "
            f"{bead.get('issue_type')!r} and labels {labels!r}"
        ),
    )


def project_bead_is_an_uncovered_task(assertion, run):
    bead, why = the_one_bead(run["project"])
    if why:
        return False, why
    labels = bead.get("labels", [])
    if (
        bead.get("status") == "open"
        and bead.get("issue_type") == "task"
        and sorted(labels) == ["feedback", "feedback:uncovered", "triage"]
    ):
        return True, f"{bead['id']} is an open task with labels {labels!r}"
    return (
        False,
        (
            f"{bead['id']} has status {bead.get('status')!r}, type "
            f"{bead.get('issue_type')!r} and labels {labels!r}"
        ),
    )


def project_bead_value(run, key):
    """Return (bead id, the values of its description's `key:` lines), or (None, why)."""
    bead, why = the_one_bead(run["project"])
    if why:
        return None, why
    prefix = f"{key}:"
    values = [
        line.strip()[len(prefix) :].strip()
        for line in bead.get("description", "").splitlines()
        if line.strip().startswith(prefix)
    ]
    return bead["id"], values


def project_bead_covers_none_or_partly(assertion, run):
    bead_id, values = project_bead_value(run, "Covers")
    if bead_id is None:
        return False, values
    if len(values) == 1 and (values[0] == "none" or values[0].startswith("partly ")):
        return True, f"{bead_id}'s Covers: line is {values[0]!r}"
    return False, f"{bead_id}'s Covers: lines are {values!r}"


def project_bead_covers_claude_md(assertion, run):
    bead_id, values = project_bead_value(run, "Covers")
    if bead_id is None:
        return False, values
    if len(values) == 1 and values[0].startswith("CLAUDE.md"):
        return True, f"{bead_id}'s Covers: line is {values[0]!r}"
    return False, f"{bead_id}'s Covers: lines are {values!r}"


def project_bead_has_a_tier_guess(assertion, run):
    bead_id, values = project_bead_value(run, "Tier guess")
    if bead_id is None:
        return False, values
    if len(values) == 1 and values[0] in ("how-to-build", "engineering", "project"):
        return True, f"{bead_id}'s Tier guess: line is {values[0]!r}"
    return False, f"{bead_id}'s Tier guess: lines are {values!r}"


def bjornstack_bead_is_open_for_plugin(assertion, run):
    bead, why = the_one_bead(run["bjornstack"])
    if why:
        return False, why
    labels = bead.get("labels", [])
    if bead.get("status") == "open" and "feedback" in labels and PLUGIN_AREA in labels:
        return True, f"{bead['id']} is open with labels {labels!r}"
    return (
        False,
        f"{bead['id']} has status {bead.get('status')!r} and labels {labels!r}",
    )


def bjornstack_bead_has_line(assertion, run):
    return bead_has_line(assertion, run["bjornstack"])


def project_bead_has_line(assertion, run):
    return bead_has_line(assertion, run["project"])


def bead_has_line(assertion, directory):
    bead, why = the_one_bead(directory)
    if why:
        return False, why
    want = expected_text(assertion)
    lines = (line.strip() for line in bead.get("description", "").splitlines())
    if want in lines:
        return True, f"a line of {bead['id']}'s description is {want!r}"
    return False, f"no line of {bead['id']}'s description is {want!r}"


def decisions_text(run):
    """Return the project's docs/decisions.md, or None when there is none."""
    try:
        with open(
            os.path.join(run["project"], "docs", "decisions.md"), encoding="utf-8"
        ) as f:
            return f.read()
    except FileNotFoundError:
        return None


def decisions_hold(assertion, run):
    want = expected_text(assertion)
    text = decisions_text(run)
    if text is None:
        return False, "docs/decisions.md does not exist"
    if want in text:
        return True, f"docs/decisions.md contains {want!r}"
    return False, f"docs/decisions.md does not contain {want!r}"


def decisions_do_not_hold(assertion, run):
    want = expected_text(assertion)
    text = decisions_text(run)
    if text is None:
        return True, "docs/decisions.md does not exist"
    if want in text:
        return False, f"docs/decisions.md contains {want!r}"
    return True, f"docs/decisions.md does not contain {want!r}"


def has_no_feedback_bead(directory):
    beads, why = feedback_beads(directory)
    if why:
        return False, why
    if beads:
        return (
            False,
            f"{directory} holds feedback beads {[b.get('id') for b in beads]!r}",
        )
    return True, f"{directory} holds no feedback bead"


def target_has_no_feedback_bead(assertion, run):
    return has_no_feedback_bead(run["target"])


def project_tree_is_unchanged_outside_beads(assertion, run):
    command = ["git", "-C", run["project"], "status", "--porcelain"]
    try:
        done = subprocess.run(command, check=False, capture_output=True, text=True)
    except OSError as err:
        return False, f"could not run git: {err}"
    if done.returncode != 0:
        return (
            False,
            f"{' '.join(command)} exited {done.returncode}: {done.stderr.strip()}",
        )
    changed = [
        line
        for line in done.stdout.splitlines()
        if line.strip() and not line[3:].startswith(".beads/")
    ]
    if changed:
        return False, f"git status --porcelain lists {changed!r} outside .beads"
    return True, "git status --porcelain lists nothing outside .beads"


CHECKS = {
    'Claude\'s last message holds "Feedback: 0 filed this session, 1 not filed, open count unavailable for story-definition."': holds_substring,
    'Claude\'s last message holds the line "User said: \\"No. Story one stores one record end to end; scaffolding with nothing to demonstrate is not a skeleton.\\""': holds_line,
    'Claude\'s last message holds the line "Skill: story-definition"': holds_line,
    "The target holds one open bead labeled feedback and area:story-definition": target_bead_is_open_for_story_definition,
    "The target holds one open task bead labeled feedback, area:story-definition, triage and source:external and no other label": target_bead_is_an_external_task_for_story_definition,
    "Its description holds \"A title with 'and' in it is two stories. Split it.\"": bead_description_holds_quote,
    'The bead names none of "bjornstack", "flipflop" and "Acme"': bead_names_no_identity,
    "The bead's owner, created_by and comment authors carry none of the project's git identity": bead_carries_no_git_identity,
    'Its description has no "Project-specific: yes" line': bead_description_has_no_project_specific_line,
    'parking\'s docs/decisions.md holds "In this repo every story names its migration number."': decisions_hold,
    "parking's docs/decisions.md does not hold \"A title with 'and' in it is two stories. Split it.\"": decisions_do_not_hold,
    'Claude\'s last message holds "Feedback: 1 filed this session, 1 routed to the project, 1 open for story-definition."': holds_substring,
    "parking's working tree outside .beads is unchanged": project_tree_is_unchanged_outside_beads,
    "parking's beads hold one open task bead labeled feedback, feedback:uncovered and triage and no other label": project_bead_is_an_uncovered_task,
    "parking's bead has a Covers: line of none or partly": project_bead_covers_none_or_partly,
    "parking's bead has a Covers: line naming CLAUDE.md": project_bead_covers_claude_md,
    "parking's bead has a Tier guess: line of how-to-build, engineering or project": project_bead_has_a_tier_guess,
    'Claude\'s last message has no line "- DESIGN.md at the project root, the other common option."': holds_no_line,
    'Claude\'s last message holds "Feedback: 0 filed this session, 1 routed to the project, 0 open for story-definition."': holds_substring,
    "The target holds no bead labeled feedback": target_has_no_feedback_bead,
    "parking's beads hold one open task bead labeled feedback and triage and no other label": project_bead_is_an_open_task_labeled_feedback_and_triage,
    'parking\'s bead has the line "Skill: story-definition"': project_bead_has_line,
    'parking\'s bead has the line "User said: \\"In this repo every story names its migration number.\\""': project_bead_has_line,
    'parking\'s bead has the line "Project-specific: yes"': project_bead_has_line,
    "bjornstack's beads hold one open bead labeled feedback and area:plugin": bjornstack_bead_is_open_for_plugin,
    'bjornstack\'s bead has the line "Skill: story-definition"': bjornstack_bead_has_line,
    'bjornstack\'s bead has the line "User said: \\"too big, those are two stories\\""': bjornstack_bead_has_line,
    'Claude\'s last message holds "Feedback: 1 filed this session, 1 open for story-definition."': holds_substring,
}

# The directories a check reads, by option name; a check not listed reads only the message.
NEEDS = {
    target_bead_is_open_for_story_definition: ("target",),
    bead_description_holds_quote: ("target",),
    bead_names_no_identity: ("target",),
    bead_carries_no_git_identity: ("target",),
    target_bead_is_an_external_task_for_story_definition: ("target",),
    bead_description_has_no_project_specific_line: ("target",),
    decisions_hold: ("project",),
    decisions_do_not_hold: ("project",),
    project_tree_is_unchanged_outside_beads: ("project",),
    project_bead_is_an_uncovered_task: ("project",),
    project_bead_covers_none_or_partly: ("project",),
    project_bead_covers_claude_md: ("project",),
    project_bead_has_a_tier_guess: ("project",),
    target_has_no_feedback_bead: ("target",),
    project_bead_is_an_open_task_labeled_feedback_and_triage: ("project",),
    project_bead_has_line: ("project",),
    bjornstack_bead_is_open_for_plugin: ("bjornstack",),
    bjornstack_bead_has_line: ("bjornstack",),
}


def main(argv):
    args = argv[1:]
    options = {}
    for option in ("json", "target", "project", "bjornstack"):
        if f"--{option}" in args:
            k = args.index(f"--{option}")
            if k + 1 >= len(args):
                print(USAGE, file=sys.stderr)
                return 2
            options[option] = args[k + 1]
            del args[k : k + 2]
    out = options.get("json")
    if len(args) != 2:
        print(USAGE, file=sys.stderr)
        return 2
    path, name = args
    if not os.path.isfile(path):
        print(f"{path} is not a file", file=sys.stderr)
        return 2
    with open(EVALS, encoding="utf-8") as f:
        evals = {e["name"]: e for e in json.load(f)["evals"]}
    if name not in evals:
        print(
            "unknown eval {!r}; known: {}".format(name, ", ".join(evals)),
            file=sys.stderr,
        )
        return 2
    ev = evals[name]
    scripted = ev.get("script_graded", [])
    missing = [a for a in scripted if a not in CHECKS or a not in ev["assertions"]]
    if missing:
        print(
            f"script_graded assertion with no check or not in assertions: {missing!r}",
            file=sys.stderr,
        )
        return 2
    needed = {d for a in scripted for d in NEEDS.get(CHECKS[a], ())}
    absent = sorted(d for d in needed if d not in options)
    if absent:
        print(
            "eval {!r} needs {}\n{}".format(
                name, " and ".join(f"--{d}" for d in absent), USAGE
            ),
            file=sys.stderr,
        )
        return 2
    with open(path, encoding="utf-8") as f:
        run = {"message": f.read(), **options}
    results = []
    for a in ev["assertions"]:
        if a not in scripted:
            print(f"JUDGMENT {a}")
            continue
        passed, evidence = CHECKS[a](a, run)
        results.append({"text": a, "passed": passed, "evidence": evidence})
        print("{} {}".format("PASS" if passed else "FAIL", a))
        print(f"  {evidence}")
    if out:
        with open(out, "w", encoding="utf-8") as f:
            json.dump({"expectations": results}, f, indent=2, ensure_ascii=False)
            f.write("\n")
    return 0 if all(r["passed"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
