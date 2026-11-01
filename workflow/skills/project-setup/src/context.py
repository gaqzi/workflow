#!/usr/bin/env python3
"""Print the decisions section of the context for an area."""
import json
import subprocess
import sys

EXCERPT_LIMIT = 200


class NotBeadRecords(Exception):
    def __init__(self, line_number, line):
        super().__init__(line_number, line)
        self.line_number = line_number
        self.excerpt = line[:EXCERPT_LIMIT]


def parse_bulk_read(answer):
    records = []
    for line_number, line in enumerate(answer.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except ValueError:
            raise NotBeadRecords(line_number, line)
        if not isinstance(record, dict) or not isinstance(record.get("id"), str):
            raise NotBeadRecords(line_number, line)
        records.append(record)
    return records


def decisions_of(records):
    return [r for r in records if r.get("issue_type") == "decision"]


def area_labels(decision):
    labels = decision.get("labels") or []
    return [l[len("area:"):] for l in labels if l.startswith("area:")]


def superseded_by(decision):
    return [
        d["depends_on_id"]
        for d in decision.get("dependencies") or []
        if d.get("type") == "supersedes"
    ]


def is_current(decision):
    return (
        decision.get("status") == "closed"
        and decision.get("close_reason") == "accepted"
        and not superseded_by(decision)
    )


def current_decisions(records, areas):
    in_areas = [
        d for d in decisions_of(records) if set(areas) & set(area_labels(d))
    ]
    return sorted((d for d in in_areas if is_current(d)), key=lambda d: d["id"])


def areas_of_argument(argument):
    return argument.split(",")


def render_decisions(areas, decisions):
    rows = "".join(f"{d['id']}  {d['title']}\n" for d in decisions)
    listing = f"{rows}\n" if rows else ""
    return (
        f"━━ Decisions for: {' '.join(areas)}\n"
        "\n"
        f"{listing}"
        "Read a decision in full, with its rationale: bd show <id>\n"
    )


def read_records():
    try:
        done = subprocess.run(["bd", "export"], capture_output=True, text=True)
    except OSError as err:
        sys.exit(f"script/context: cannot run bd: {err}")
    if done.returncode != 0:
        sys.stderr.write(done.stderr)
        sys.exit(f"script/context: bd export failed with exit code {done.returncode}")
    try:
        return parse_bulk_read(done.stdout)
    except NotBeadRecords as err:
        sys.exit(f"script/context: bd did not return bead records: line {err.line_number}: {err.excerpt}")


def main(argv):
    records = read_records()
    areas = areas_of_argument(argv[2])
    sys.stdout.write(render_decisions(areas, current_decisions(records, areas)))


if __name__ == "__main__":
    main(sys.argv)
