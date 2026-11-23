"""Asks whose recommendation was accepted every time: pure, rows come in."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import NamedTuple

WINDOW_DAYS = 28
MIN_ASKS = 3
HEADING = "## Accepted every time"


class Group(NamedTuple):
    category: str
    mechanism: str
    count: int
    question: str
    section: str | None
    path: str
    line: int


def parse_ts(text):
    """An aware UTC datetime from an ISO ts, or None when it is not one."""
    if not isinstance(text, str):
        return None
    try:
        when = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return when if when.tzinfo else when.replace(tzinfo=timezone.utc)


def window_rows(rows, end):
    """Rows with a ts in [end - 28 days, end), each ask (path, line, sub) once."""
    start = end - timedelta(days=WINDOW_DAYS)
    seen, kept = set(), []
    for row in rows:
        when = parse_ts(row.get("ts"))
        if when is None or not start <= when < end:
            continue
        ask = (row["path"], row["line"], row.get("sub", 1))
        if ask not in seen:
            seen.add(ask)
            kept.append(row)
    return kept


def latest_of(rows):
    return max(rows, key=lambda r: (parse_ts(r["ts"]), r["path"], r["line"]))


def accepted_groups(rows, end):
    """The categories and mechanisms asked 3 or more times, all accepted."""
    asks = defaultdict(list)
    for row in window_rows(rows, end):
        if row.get("rec") == "yes" and row.get("outcome") is not None:
            asks[(row["asked"], row.get("mechanism") or "unknown")].append(row)
    groups = []
    for (category, mechanism), group in asks.items():
        if len(group) < MIN_ASKS or any(r["outcome"] != "accepted" for r in group):
            continue
        last = latest_of(group)
        groups.append(
            Group(
                category,
                mechanism,
                len(group),
                last["question"],
                last.get("section"),
                last["path"],
                last["line"],
            )
        )
    return sorted(groups, key=lambda g: (-g.count, g.category, g.mechanism))


def lead_line(earliest, end):
    days = (end - earliest).days
    return f"over {days} days of labels" if days < WINDOW_DAYS else None


def group_line(group):
    text = f"{group.category} via {group.mechanism}: {group.count} asks, all accepted"
    if group.question:
        text += f', e.g. "{group.question}"'
    if group.section:
        text += f' (asked from "{group.section}")'
    return text


def render_accepted(groups, skipped, lead):
    heading = f"{HEADING} ({lead})" if lead else HEADING
    lines = [group_line(g) for g in groups] or ["none"]
    lines += [f"skipped {name}: labels unreadable" for name in skipped]
    return "".join(f"{line}\n" for line in [heading, "", *lines])


def accepted_proposals(groups):
    return [
        {
            "line": (
                f"Stop asking {g.category} via {g.mechanism}?"
                f" {g.count} of {g.count} accepted in {WINDOW_DAYS} days"
            ),
            "evidence": f"{g.path}:{g.line}",
        }
        for g in groups
    ]
