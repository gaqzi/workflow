"""Did the deciding agent have a workflow skill loaded when a changed answer was given. Pure."""

import re

from .asks import CHANGED_OUTCOMES, share_text

LABEL_PREFIX = re.compile(r"^-Users-[^-]+-workspace-")
PREFIX = "changed with no workflow skill loaded: "


def loads_skill(line):
    return "Launching skill: workflow:" in line or '"skill":"workflow:' in line.replace(
        " ", ""
    )


def project_label(project):
    if LABEL_PREFIX.match(project):
        return LABEL_PREFIX.sub("", project)
    return project.lstrip("-")


def changed_rows(rows):
    return [
        row
        for row in rows
        if row.get("rec") == "yes" and row.get("outcome") in CHANGED_OUTCOMES
    ]


def project_entry(label, rows, loads):
    unreadable = sum(1 for row in rows if loads[row["path"]] is None)
    readable = [row for row in rows if loads[row["path"]] is not None]
    none_loaded = sum(
        1 for row in readable if not any(n < row["line"] for n in loads[row["path"]])
    )
    tail = f", {unreadable} unreadable" if unreadable else ""
    share = share_text(none_loaded, len(readable))
    return f"{label} {share} ({none_loaded} of {len(readable)}{tail})"


def reach_line(rows, loads):
    by_label = {}
    for row in changed_rows(rows):
        by_label.setdefault(project_label(row["project"]), []).append(row)
    if not by_label:
        return PREFIX + "no changed answers"
    entries = [
        project_entry(label, by_label[label], loads) for label in sorted(by_label)
    ]
    return PREFIX + ", ".join(entries)
