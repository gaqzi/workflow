"""The "## Asks" section: the table, the shares and the landed stories. Pure."""

from __future__ import annotations

import re
from datetime import datetime
from typing import NamedTuple

DASH = "–"
CHANGED_OUTCOMES = ("accepted_amended", "other_option", "rejected_redirected")


class Previous(NamedTuple):
    period: str
    path: str
    rows: list | None


def own_project(root):
    """The directory name Claude Code gives the project at `root`."""
    return re.sub(r"[^A-Za-z0-9]", "-", str(root))


def share_text(changed, with_rec):
    if with_rec == 0:
        return DASH
    return f"{(200 * changed + with_rec) // (2 * with_rec)}%"


def asks_of(rows):
    return [row for row in rows if row.get("asked") is not None]


def category_row(name, asks):
    with_rec = [row for row in asks if row.get("rec") == "yes"]
    accepted = sum(1 for row in with_rec if row.get("outcome") == "accepted")
    changed = sum(1 for row in with_rec if row.get("outcome") in CHANGED_OUTCOMES)
    return {
        "category": name,
        "asks": len(asks),
        "with_rec": len(with_rec),
        "accepted": accepted,
        "changed": changed,
        "share": share_text(changed, len(with_rec)),
    }


def ask_table(rows):
    asks = asks_of(rows)
    names = {row["asked"] for row in asks}
    table = [
        category_row(name, [row for row in asks if row["asked"] == name])
        for name in names
    ]
    table.sort(key=lambda row: (-row["asks"], row["category"]))
    return [*table, category_row("all", asks)]


def changed_share(rows):
    return category_row("all", asks_of(rows))["share"]


def closed_time(record):
    try:
        moment = datetime.fromisoformat(record["closed_at"].replace("Z", "+00:00"))
    except (KeyError, AttributeError, ValueError):
        return None
    return moment if moment.tzinfo is not None else None


def is_landed(record, start, end):
    closed = closed_time(record)
    labels = record.get("labels") or []
    return (
        record.get("status") == "closed"
        and record.get("issue_type") in ("task", "bug")
        and "ruling" not in labels
        and "feedback" not in labels
        and closed is not None
        and start <= closed < end
    )


def landed_stories(records, start, end):
    return [record for record in records if is_landed(record, start, end)]


def per_story_line(asks, stories):
    tenths = (20 * asks + stories) // (2 * stories) if stories else None
    value = DASH if tenths is None else f"{tenths // 10}.{tenths % 10}"
    return (
        f"asks per landed story: {value} ({asks} asks in this repo, {stories} stories)"
    )


def table_lines(rows):
    lines = [
        "category | asks | with rec | accepted | changed | share",
        "--- | --- | --- | --- | --- | ---",
    ]
    for row in ask_table(rows):
        lines.append(
            f"{row['category']} | {row['asks']} | {row['with_rec']}"
            f" | {row['accepted']} | {row['changed']} | {row['share']}"
        )
    return lines


def changed_line(rows, previous):
    line = f"changed: {changed_share(rows)} this run"
    if previous is None:
        return line
    if previous.rows is None:
        return f"{line}; previous run's labels unreadable: {previous.path}"
    return f"{line}, {changed_share(previous.rows)} previous run ({previous.period})"


def render_asks(rows, stories, own_project, previous, failures=()):
    own_asks = [row for row in asks_of(rows) if row.get("project") == own_project]
    lines = [
        "## Asks",
        "",
        *table_lines(rows),
        "",
        changed_line(rows, previous),
        per_story_line(len(own_asks), len(stories)),
    ]
    unlabelled = len(rows) - len(asks_of(rows))
    if unlabelled > 0:
        lines.append(f"unlabelled: {unlabelled}")
    for count, message in failures:
        lines.append(f"labelling failed for {count} rows: {message}")
    return "\n".join(lines) + "\n"
