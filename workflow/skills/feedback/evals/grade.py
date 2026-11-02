"""Grade the mechanical assertions of a feedback eval run.

Usage: python3 -I workflow/skills/feedback/evals/grade.py MESSAGE_FILE EVAL_NAME
         [--json OUT]

MESSAGE_FILE holds the run's final message. EVAL_NAME is an eval's name in
evals.json beside this file. The script checks the assertions that eval
lists under script_graded and prints PASS or FAIL for each; the other
assertions print as JUDGMENT and are left to a model grader. --json
writes the checked assertions as skill-creator's grading.json
expectations (text, passed, evidence).

Exit status: 0 when every checked assertion passes, 1 when one fails, 2 on
a usage error, an unknown eval, a script_graded assertion with no check,
or a MESSAGE_FILE that is not a file.
"""

import json
import os
import re
import sys

USAGE = "\n".join(__doc__.strip().split("\n")[2:4])
EVALS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evals.json")
QUOTED = re.compile(r'holds (?:the line )?"(.*)"$')


def expected_text(assertion):
    return QUOTED.search(assertion).group(1).replace('\\"', '"')


def holds_substring(assertion, message):
    want = expected_text(assertion)
    if want in message:
        return True, f"the message contains {want!r}"
    return False, f"the message does not contain {want!r}"


def holds_line(assertion, message):
    want = expected_text(assertion)
    if want in (line.strip() for line in message.splitlines()):
        return True, f"a line of the message is {want!r}"
    return False, f"no line of the message is {want!r}"


CHECKS = {
    'Claude\'s last message holds "Feedback: 0 filed this session, 1 not filed, open count unavailable for story-definition."': holds_substring,
    'Claude\'s last message holds the line "User said: \\"No. Story one stores one record end to end; scaffolding with nothing to demonstrate is not a skeleton.\\""': holds_line,
    'Claude\'s last message holds the line "Skill: story-definition"': holds_line,
}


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
    with open(path, encoding="utf-8") as f:
        message = f.read()
    results = []
    for a in ev["assertions"]:
        if a not in scripted:
            print(f"JUDGMENT {a}")
            continue
        passed, evidence = CHECKS[a](a, message)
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
