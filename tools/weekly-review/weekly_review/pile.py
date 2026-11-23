"""The waiting pile: open feedback to triage by area, and awaiting-use beads."""

from datetime import datetime, timezone

from .shape import Refusal

NO_AREA = "no area"
AREA_PREFIX = "area:"
SECONDS_PER_DAY = 86400


def bead_time(bead, field):
    value = bead.get(field)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        parsed = None
    if parsed is None or parsed.tzinfo is None:
        raise Refusal(f"bead {bead.get('id')} has no usable {field}", 1)
    return parsed.astimezone(timezone.utc)


def areas_of(bead):
    areas = [
        label[len(AREA_PREFIX) :]
        for label in bead["labels"]
        if label.startswith(AREA_PREFIX)
    ]
    return areas or [NO_AREA]


def open_beads(records, *labels):
    return [
        r
        for r in records
        if r.get("status") == "open"
        and all(label in (r.get("labels") or []) for label in labels)
    ]


def area_row(area, beads):
    oldest = min(beads, key=lambda b: (bead_time(b, "created_at"), b["id"]))
    return {
        "area": area,
        "count": len(beads),
        "oldest_id": oldest["id"],
        "oldest_title": oldest["title"],
        "oldest_created": bead_time(oldest, "created_at").date().isoformat(),
    }


def feedback_rows(records):
    by_area = {}
    for bead in open_beads(records, "feedback", "triage"):
        for area in areas_of(bead):
            by_area.setdefault(area, []).append(bead)
    rows = [area_row(area, beads) for area, beads in by_area.items()]
    return sorted(rows, key=lambda row: (-row["count"], row["area"]))


def awaiting_rows(records, now):
    beads = sorted(
        open_beads(records, "awaiting-use"),
        key=lambda b: (bead_time(b, "updated_at"), b["id"]),
    )
    return [
        {
            "id": b["id"],
            "title": b["title"],
            "days": int((now - bead_time(b, "updated_at")).total_seconds())
            // SECONDS_PER_DAY,
        }
        for b in beads
    ]


def waiting_pile(records, now):
    return {
        "feedback": feedback_rows(records),
        "awaiting_use": awaiting_rows(records, now),
    }


def area_line(row):
    return (
        f"{row['area']}: {row['count']} (oldest {row['oldest_id']}"
        f' "{row["oldest_title"]}", {row["oldest_created"]})'
    )


def awaiting_line(row):
    unit = "day" if row["days"] == 1 else "days"
    return f'awaiting use: {row["id"]} "{row["title"]}", {row["days"]} {unit} since updated'


def block(heading, lines):
    return "\n".join([f"### {heading}", *(lines or ["none"])]) + "\n"


def render_pile(pile):
    return (
        block("Feedback to triage", [area_line(r) for r in pile["feedback"]])
        + "\n"
        + block("Awaiting use", [awaiting_line(r) for r in pile["awaiting_use"]])
    )
