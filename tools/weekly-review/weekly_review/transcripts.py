"""Decision points: human turns and answered AskUserQuestion dialogs of Claude Code transcripts."""

import json
import re
from datetime import datetime

from .labels import section_of
from .reach import loads_skill
from .shape import Refusal

SKIPPED_PREFIXES = ("-private-tmp-", "-private-var-folders-", "-var-folders-")
NOISE = re.compile(r"<system-reminder>.*?</system-reminder>", re.DOTALL)
CANDIDATE = re.compile(
    r"\?|open for you|approve|your call|want me to|shall i|should i|land|merge"
    r"|options?:|\(a\)|\b1\.|recommend",
    re.IGNORECASE,
)
SENTENCE_END = re.compile(r"(?<=[.!?]) |\n")
QUESTION_LIMIT = 200
DIALOG = "\n[AskUserQuestion dialog] "


def skipped_project(project, own_project):
    return project != own_project and project.startswith(SKIPPED_PREFIXES)


def question_of(text):
    questions = [s.strip() for s in SENTENCE_END.split(text) if s.strip().endswith("?")]
    return questions[-1][:QUESTION_LIMIT] if questions else ""


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content if b.get("type") == "text")


def in_period(stamp, start, end):
    try:
        moment = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return False
    return moment.tzinfo is not None and start <= moment < end


def blocks_of(entry):
    content = entry.get("message", {}).get("content")
    return content if isinstance(content, list) else []


def is_human_turn(entry):
    """A turn the human typed: text content, not meta, origin kind "human"."""
    content = entry.get("message", {}).get("content")
    if isinstance(content, list) and not any(b.get("type") == "text" for b in content):
        return False
    origin = entry.get("origin")
    human = isinstance(origin, dict) and origin.get("kind") == "human"
    return human and not entry.get("isMeta")


def human_point(project, path, line, entry, context):
    prev = "\n\n".join(context)
    candidate = bool(CANDIDATE.search(prev[-1200:][-700:]))
    return {
        "kind": "H",
        "project": project,
        "path": path,
        "line": line,
        "ts": entry["timestamp"],
        "question": question_of(prev),
        "cand": candidate,
        "section": section_of(prev),
        "agent_before": prev[-1500:] if candidate else prev[-400:],
        "user": NOISE.sub("", text_of(entry["message"]["content"])).strip()[:1200],
    }


def dialog_point(project, path, asked, result_block, answered):
    line, stamp, questions, context, section = asked
    shown = json.dumps(
        [{key: q.get(key) for key in ("question", "options")} for q in questions]
    )
    answers = (answered.get("toolUseResult") or {}).get("answers")
    reply = result_block.get("content")
    if answers:
        user = json.dumps(answers)
    else:
        user = reply if isinstance(reply, str) else text_of(reply or [])
    asked_text = "\n".join(q.get("question") or "" for q in questions)
    return {
        "kind": "A",
        "project": project,
        "path": path,
        "line": line,
        "ts": stamp,
        "question": question_of(asked_text) or question_of(context),
        "cand": True,
        "section": section,
        "agent_before": context[-600:] + DIALOG + shown[:2000],
        "user": user[:1000],
    }


def extract(project, path, entries, start, end):
    """The points of one transcript's `(line_number, entry)` pairs, in file order."""
    points, context, pending = [], [], {}
    for line, entry in entries:
        if entry.get("isSidechain"):
            continue
        if entry.get("type") == "assistant":
            for block in blocks_of(entry):
                if block.get("type") == "text" and block.get("text", "").strip():
                    context.append(block["text"])
                if block.get("type") == "tool_use" and block.get("name") == (
                    "AskUserQuestion"
                ):
                    questions = block.get("input", {}).get("questions") or []
                    asked = (line, entry.get("timestamp"), questions)
                    full = "\n\n".join(context)
                    pending[block["id"]] = (*asked, full[-2500:], section_of(full))
            continue
        if entry.get("type") != "user":
            continue
        for block in blocks_of(entry):
            if (
                block.get("type") == "tool_result"
                and block.get("tool_use_id") in pending
            ):
                asked = pending.pop(block["tool_use_id"])
                if in_period(asked[1], start, end):
                    points.append(dialog_point(project, path, asked, block, entry))
        if not is_human_turn(entry):
            continue
        if in_period(entry.get("timestamp"), start, end):
            points.append(human_point(project, path, line, entry, context))
        context = []
    return sorted(points, key=lambda point: point["line"])


def number(points):
    counts = {"H": 0, "A": 0}
    numbered = []
    for point in points:
        counts[point["kind"]] += 1
        width = 4 if point["kind"] == "H" else 3
        numbered.append(
            {**point, "id": f"{point['kind']}{counts[point['kind']]:0{width}d}"}
        )
    return numbered


def parse_entries(path):
    entries = []
    with open(path, encoding="utf-8", errors="replace") as lines:
        for line_number, line in enumerate(lines, start=1):
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if isinstance(entry, dict):
                entries.append((line_number, entry))
    return entries


class Transcripts:
    def __init__(self, home):
        self._projects = home / ".claude" / "projects"

    def read(self, start, end, own_project):
        points = []
        for path in sorted(self._projects.glob("*/*.jsonl")):
            project = path.parent.name
            if skipped_project(project, own_project):
                continue
            try:
                if path.stat().st_mtime < start.timestamp():
                    continue
                entries = parse_entries(path)
            except OSError as err:
                raise Refusal(f"cannot read transcript {path}: {err}", 1) from err
            points += extract(project, str(path), entries, start, end)
        return number(points)

    def skill_loads(self, path):
        """The 1-based lines of a transcript that load a workflow skill; None when unreadable."""
        try:
            with open(path, encoding="utf-8", errors="replace") as lines:
                return [n for n, line in enumerate(lines, start=1) if loads_skill(line)]
        except OSError:
            return None
