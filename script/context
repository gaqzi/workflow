#!/usr/bin/env python3
"""Print decisions for script/context.

`--area <area>[,<area>...]` prints the current decisions of the named areas;
`<id>` prints the bead, then the design of its parent epic and a Dependencies
section listing the beads it depends on, then the current decisions of its
area labels.
`<id> --claim` or `--claim <id>` first claims the bead (`bd update --claim`),
so the printed bead is already in progress; a claim bd refuses ends the run
with bd's own message and exit code.
An area's context also lists the decisions of the areas it loads (its `loads`
entries that the areas file lists, one level deep) and prints its rules files
(`.claude/rules/<name>.md` for each name in its `rules`, frontmatter removed)
after the decisions. The Decisions heading names only the areas asked for;
loaded areas add decisions, not rules. A loads entry naming no listed area is
dropped, and a rules file that is missing, a link, or unreadable is skipped, all
silently. A rules file that is not UTF-8 is printed with each invalid byte
replaced by U+FFFD.
An area label the areas file does not list gets a notice naming the valid
areas, printed under the Decisions heading. For a bead, an unreadable areas
file is a warning on stderr and no notices, not a refusal; `--area` still
refuses.
A call that cannot be read (no id, an unknown flag, a second id, `--area` with
an id or `--claim`) prints the usage on stderr, after a line naming an unknown
flag or a second id, and exits 2 before anything is read or claimed.
"""
import json
import os
import re
import subprocess
import sys
from typing import NamedTuple, Optional

EXCERPT_LIMIT = 200
AREAS_PATH = os.path.join(".beads", "workflow-project-areas.json")
AREAS_UNREADABLE = f"script/context: cannot read {AREAS_PATH}; no decisions printed"
AREAS_UNCHECKED = f"script/context: cannot read {AREAS_PATH}; area labels not checked"
ONE_LINE_CONTROLS = re.compile("[\x00-\x1f\x7f-\x9f\u2028\u2029]")
AREA_NAME = re.compile(r"[a-z0-9][a-z0-9_-]*")
RULES_DIR = os.path.join(".claude", "rules")
USAGE = (
    "usage: script/context <id> [--claim]",
    "       script/context --area <area>[,<area>...]",
)


class NotBeadRecords(Exception):
    def __init__(self, line_number, line):
        super().__init__(line_number, line)
        self.line_number = line_number
        self.excerpt = line[:EXCERPT_LIMIT]


class NotAreasFile(Exception):
    pass


class NotACall(Exception):
    def __init__(self, lines):
        super().__init__(lines)
        self.lines = lines


class Call(NamedTuple):
    bead_id: Optional[str]
    claim: bool
    area: Optional[str]


def parse_areas(areas_text):
    try:
        parsed = json.loads(areas_text)
    except (ValueError, RecursionError) as err:
        raise NotAreasFile(f"not JSON: {err}") from err
    if not isinstance(parsed, dict) or not isinstance(parsed.get("areas"), dict):
        raise NotAreasFile(f"expected an object with an \"areas\" object, got {areas_text[:80]!r}")
    return parsed["areas"]


def area_keys(areas_text):
    return sorted(parse_areas(areas_text))


def well_formed(keys):
    return [k for k in keys if AREA_NAME.fullmatch(k)]


def listed_areas(areas_text):
    return well_formed(area_keys(areas_text))


def read_areas_text(path):
    try:
        with open(path, encoding="utf-8") as areas_file:
            return areas_file.read()
    except (OSError, UnicodeDecodeError) as err:
        raise NotAreasFile(str(err)) from err


def read_parsed_areas():
    return parse_areas(read_areas_text(AREAS_PATH))


def field_names(areas_map, names, field):
    found = set()
    for name in names:
        area = areas_map.get(name)
        entries = area.get(field) if isinstance(area, dict) else None
        if isinstance(entries, list):
            found.update(e for e in entries if isinstance(e, str) and AREA_NAME.fullmatch(e))
    return sorted(found)


def with_loaded(areas_map, names):
    loaded = [n for n in field_names(areas_map, names, "loads") if n in areas_map]
    return sorted(set(names) | set(loaded))


def flat(value):
    text = value if isinstance(value, str) else json.dumps(value)
    return ONE_LINE_CONTROLS.sub(" ", text)


def unforged(line):
    """Indent a line that would otherwise start like a section heading."""
    if line.startswith("━━"):
        return " " + line
    return line


def lines_of(text):
    # Split on "\n" only: every other control character is flattened later.
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    return lines


def indented(lines):
    """Flatten each line and indent it by two spaces."""
    return "".join(f"  {flat(line)}\n" for line in lines)


def rules_body(text):
    lines = lines_of(text)
    if lines and lines[0] == "---" and "---" in lines[1:]:
        lines = lines[lines.index("---", 1) + 1:]
    return indented(lines)


def render_rules(name, text):
    return f"\n━━ Rules: {name}\n\n{rules_body(text)}"


def read_rules_file(name):
    path = os.path.join(RULES_DIR, name + ".md")
    if any(os.path.islink(p) for p in (".claude", RULES_DIR, path)):
        return None
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8", errors="replace", newline="") as rules_file:
            return rules_file.read()
    except OSError:
        # Skipped silently, as the bash script skips an unreadable rules file.
        return None


def render_rules_sections(names):
    texts = [(name, read_rules_file(name)) for name in names]
    return "".join(render_rules(name, text) for name, text in texts if text is not None)


def unlisted_refusal(names, listed):
    unlisted = [n for n in names if n not in listed]
    return "".join(
        f"{flat(n)} is not listed; valid areas: {', '.join(listed)}\n"
        for n in unlisted
    )


def unlisted_notices(area_names, keys):
    if keys is None:
        return ""
    return "".join(
        f"{flat('area:' + name)} is not listed; "
        f"valid areas: {flat(', '.join(keys))}\n"
        for name in area_names
        if name not in keys
    )


def no_bead_message(bead_id):
    return f"script/context: no bead {flat(bead_id)}\n"


def parse_bulk_read(answer):
    records = []
    # Split on "\n" only: bd export writes U+0085 raw inside JSON strings.
    for line_number, line in enumerate(answer.split("\n"), start=1):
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


def render_decisions(areas, decisions, notices=""):
    rows = "".join(
        unforged(f"{flat(d['id'])}  {flat(d['title'])}") + "\n" for d in decisions
    )
    listing = f"{rows}\n" if rows else ""
    return (
        f"━━ Decisions for: {' '.join(areas)}\n"
        "\n"
        f"{notices}"
        f"{listing}"
        "Read a decision in full, with its rationale: bd show <id>\n"
    )


BEAD_TEXT_FIELDS = [
    ("description", "DESCRIPTION"),
    ("design", "DESIGN"),
    ("acceptance_criteria", "ACCEPTANCE CRITERIA"),
    ("notes", "NOTES"),
]


def render_bead(record):
    labels = record.get("labels") or []
    labels_line = f"{flat('Labels: ' + ', '.join(labels))}\n" if labels else ""
    text = "".join(
        f"\n{heading}\n" + indented(lines_of(record[field]))
        for field, heading in BEAD_TEXT_FIELDS
        if record.get(field)
    )
    heading = f"{record['id']} [{record['status'].upper()}] {record['title']}"
    return f"{unforged(flat(heading))}\n{labels_line}{text}"


def bead_by_id(records, bead_id):
    return next((r for r in records if r["id"] == bead_id), None)


def listed_areas_of(record, listed):
    return sorted(set(area_labels(record)) & set(listed))


def parent_ids(record):
    return [
        d["depends_on_id"]
        for d in record.get("dependencies") or []
        if d.get("type") == "parent-child"
    ]


def dependency_ids(record):
    return [
        d["depends_on_id"]
        for d in record.get("dependencies") or []
        if d.get("type") != "parent-child"
    ]


def render_epic_section(record, records):
    parents = parent_ids(record)
    if not parents:
        return ""
    epic = bead_by_id(records, parents[0])
    if epic is None:
        body = f"(parent {flat(parents[0])} not found among dependencies)\n"
        return f"\n━━ Epic {flat(parents[0])}: design\n\n{body}"
    lines = lines_of(epic.get("design") or "")
    body = indented(lines) if lines else "  (no design)\n"
    return f"\n━━ Epic {flat(parents[0])}: design\n\n{body}"


def render_dependency_line(target):
    reason = target.get("close_reason")
    closed = f"  closed: {flat(reason)}\n" if reason else ""
    heading = f"{target['id']} [{target['status']}] {target['title']}"
    return f"{unforged(flat(heading))}\n{closed}"


def render_dependency_entry(dependency_id, records):
    target = bead_by_id(records, dependency_id)
    if target is None:
        row = f"{flat(dependency_id)} (not found among records)"
        return unforged(row) + "\n"
    return render_dependency_line(target)


def render_dependencies_section(record, records):
    lines = "".join(render_dependency_entry(i, records) for i in dependency_ids(record))
    listing = lines or "(none)\n"
    return f"\n━━ Dependencies\n\n{listing}"


def render_context(record, records, areas, decisions, notices=""):
    return (
        f"{render_bead(record)}"
        f"{render_epic_section(record, records)}"
        f"{render_dependencies_section(record, records)}"
        f"\n{render_decisions(areas, decisions, notices)}"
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
        sys.exit(f"script/context: bd did not return bead records: line {err.line_number}: {flat(err.excerpt)}")


def read_areas():
    try:
        return read_parsed_areas()
    except NotAreasFile:
        # The story fixes the message to one line, which is why the cause is not printed.
        sys.stderr.write(AREAS_UNREADABLE + "\n")
        sys.exit(2)


def print_area_decisions(argument):
    areas = areas_of_argument(argument)
    areas_map = read_areas()
    listed = well_formed(sorted(areas_map))
    refusal = unlisted_refusal(areas, listed)
    if refusal:
        sys.stderr.write(refusal)
        sys.exit(2)
    records = read_records()
    decisions = current_decisions(records, with_loaded(areas_map, areas))
    sys.stdout.write(
        render_decisions(areas, decisions)
        + render_rules_sections(field_names(areas_map, areas, "rules"))
    )


def bead_areas(record, areas_map):
    if areas_map is None:
        return []
    return listed_areas_of(record, well_formed(sorted(areas_map)))


def bead_context(records, bead_id, areas_map):
    # areas_map=None: the areas file could not be read (no decisions, no notices); {}: it lists nothing.
    record = bead_by_id(records, bead_id)
    if record is None:
        return None
    keys = None if areas_map is None else sorted(areas_map)
    areas = bead_areas(record, areas_map)
    notices = unlisted_notices(area_labels(record), keys)
    deciding = with_loaded(areas_map, areas) if areas_map else areas
    return render_context(record, records, areas, current_decisions(records, deciding), notices)


def parse_call(args):
    """Read what follows script/context into a Call, or raise NotACall with the lines of a refusal."""
    claim = False
    bead_id = ""
    area = None
    rest = list(args)
    while rest:
        arg = rest.pop(0)
        if arg == "--claim":
            claim = True
        elif arg == "--area":
            if not rest or not rest[0]:
                raise NotACall([])
            area = rest.pop(0)
        elif arg.startswith("-"):
            raise NotACall([f"script/context: unknown flag: {flat(arg)}"])
        else:
            # An empty argument counts as no id until an id is held, then as a second id, as the bash does.
            if bead_id:
                raise NotACall([f"script/context: more than one id: {flat(bead_id)} {flat(arg)}"])
            bead_id = arg
    if area is not None:
        if bead_id or claim:
            raise NotACall([])
        return Call(None, False, area)
    if not bead_id:
        raise NotACall([])
    return Call(bead_id, claim, None)


def claim_command(bead_id):
    return ["bd", "update", "--claim", "--", bead_id]


def claim_bead(bead_id):
    try:
        done = subprocess.run(claim_command(bead_id), capture_output=True, text=True)
    except OSError as err:
        sys.exit(f"script/context: cannot run bd: {err}")
    if done.returncode != 0:
        sys.stderr.write(done.stderr)
        sys.exit(done.returncode)


def read_areas_for_bead():
    try:
        areas_map = read_parsed_areas()
    except NotAreasFile:
        sys.stderr.write(AREAS_UNCHECKED + "\n")
        return None
    return areas_map


def print_bead_context(bead_id, claim):
    areas_map = read_areas_for_bead()
    if claim:
        claim_bead(bead_id)
    records = read_records()
    text = bead_context(records, bead_id, areas_map)
    if text is None:
        sys.stderr.write(no_bead_message(bead_id))
        sys.exit(1)
    names = bead_areas(bead_by_id(records, bead_id), areas_map)
    sys.stdout.write(text + render_rules_sections(field_names(areas_map, names, "rules")))


def main(argv):
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    try:
        call = parse_call(argv[1:])
    except NotACall as err:
        sys.stderr.write("".join(line + "\n" for line in (*err.lines, *USAGE)))
        sys.exit(2)
    if call.area is not None:
        print_area_decisions(call.area)
    else:
        print_bead_context(call.bead_id, call.claim)


if __name__ == "__main__":
    main(sys.argv)
