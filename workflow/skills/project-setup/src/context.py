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


def is_current_in(record, areas):
    wanted = {f"area:{a}" for a in areas}
    return (
        record.get("issue_type") == "decision"
        and record.get("status") == "closed"
        and record.get("close_reason") == "accepted"
        and not any(d.get("type") == "supersedes" for d in record.get("dependencies") or [])
        and bool(wanted & set(record.get("labels") or []))
    )


def current_decisions(records, areas):
    return sorted((r for r in records if is_current_in(r, areas)), key=lambda r: r["id"])


def render_decisions(areas, decisions=()):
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
    areas = argv[2].split(",")
    sys.stdout.write(render_decisions(areas, current_decisions(records, areas)))


if __name__ == "__main__":
    main(sys.argv)
