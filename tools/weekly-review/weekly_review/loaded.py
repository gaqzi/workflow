"""Which texts agents load, the rules inside them, and which rules a period changed. Pure."""

import re
from typing import NamedTuple

RELEASES = "workflow/skills/project-setup/releases"
SKILL_FILE = re.compile(r"^workflow/skills/[^/]+/SKILL\.md$")
SKILL_REFERENCE = re.compile(r"^workflow/skills/[^/]+/references/.+$")
AGENT_FILE = re.compile(r"^workflow/agents/[^/]+\.md$")
ROOT_TEXTS = ("CLAUDE.md", ".beads/PRIME.md")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s")


class Rule(NamedTuple):
    first: int
    last: int
    text: str


def is_loaded(path, release):
    if (
        SKILL_FILE.match(path)
        or SKILL_REFERENCE.match(path)
        or AGENT_FILE.match(path)
        or path in ROOT_TEXTS
    ):
        return True
    return release is not None and path.startswith(f"{RELEASES}/{release}/files/")


def release_id(text):
    return text.strip() or None


def rules_of(text):
    rules, current, fenced = [], [], False

    def close():
        if current:
            rules.append(
                Rule(current[0][0], current[-1][0], "\n".join(t for _, t in current))
            )
            current.clear()

    for number, line in enumerate(text.split("\n"), start=1):
        if fenced:
            current.append((number, line))
            if line.strip().startswith("```"):
                fenced = False
                close()
        elif line.strip().startswith("```"):
            close()
            current.append((number, line))
            fenced = True
        elif not line.strip() or line.startswith("#"):
            close()
        elif LIST_ITEM.match(line):
            close()
            current.append((number, line))
        else:
            current.append((number, line))
    close()
    return rules


def changed_rules(files, start, end):
    first, last = start.timestamp(), end.timestamp()
    changed = []
    for path in sorted(files):
        times = files[path]["times"]
        for rule in rules_of(files[path]["text"]):
            lines = times[rule.first - 1 : rule.last]
            if any(first <= time < last for time in lines):
                changed.append({"path": path, "line": rule.first, "text": rule.text})
    return changed
