"""The model's labels, and the sidecar rows made from them."""

import json
import re
from pathlib import Path

from .batches import batches, prompt
from .model import ModelFailed

RUBRIC = Path(__file__).with_name("rubric.md").read_text(encoding="utf-8")
ASKED = (
    "commit_land",
    "freeze_text",
    "scope",
    "undefined_behaviour",
    "taste_wording",
    "technical",
    "cost_gate",
    "intent_why",
    "acceptance_readiness",
    "process",
    "other",
)
MECHANISMS = ("skill_message", "ask_dialog", "bare_proceed", "other")
RECS = ("yes", "no")
OUTCOMES = (
    "accepted",
    "accepted_amended",
    "other_option",
    "rejected_redirected",
    "open_answered",
    "unclear",
)
SIDECAR_KEYS = (
    "id",
    "sub",
    "asked",
    "rec",
    "outcome",
    "mechanism",
    "ts",
    "project",
    "path",
    "line",
    "question",
    "section",
)
SECTIONS = (
    ("Open for you", re.compile(r"Open for you:")),
    ("Not safe to clear", re.compile(r"Not safe to clear")),
    ("reply go", re.compile(r"reply go")),
    ("numbered list", re.compile(r"^\d+[.)]", re.MULTILINE)),
)
UNLABELLED = {"asked": None, "rec": None, "outcome": None, "mechanism": None}


def parse_answer(text, ids):
    """The lines of `text` that are JSON objects with an id of the batch."""
    labels = []
    for line in text.splitlines():
        try:
            label = json.loads(line)
        except ValueError:
            continue
        if isinstance(label, dict) and label.get("id") in ids:
            labels.append(label)
    return labels


def counts_as_decision(label):
    return (
        label.get("turn_type") == "decision"
        and label.get("asked") in ASKED
        and label.get("rec") in RECS
        and label.get("outcome") in OUTCOMES
    )


def sub_of(label):
    try:
        return int(label.get("sub", 1))
    except (TypeError, ValueError):
        return 1


def section_of(text):
    """The name of the section marker that occurs earliest in `text`, or None."""
    found = [
        (match.start(), name)
        for name, pattern in SECTIONS
        if (match := pattern.search(text))
    ]
    return min(found)[1] if found else None


def row_of(point, label):
    return {
        "id": point["id"],
        "sub": sub_of(label),
        "asked": label["asked"],
        "rec": label["rec"],
        "outcome": label["outcome"],
        "mechanism": label.get("mechanism")
        if label.get("mechanism") in MECHANISMS
        else None,
        "ts": point["ts"],
        "project": point["project"],
        "path": point["path"],
        "line": point["line"],
        "question": point["question"],
        "section": point["section"],
    }


def sidecar_rows(points, answers):
    rows = []
    for point in points:
        labels = [a for a in answers if a.get("id") == point["id"]]
        decisions = [label for label in labels if counts_as_decision(label)]
        if decisions:
            rows += [row_of(point, label) for label in decisions]
        elif all(label.get("turn_type") == "decision" for label in labels):
            rows.append(row_of(point, UNLABELLED))
    return sorted(rows, key=lambda row: (row["id"], row["sub"]))


def sidecar_text(rows):
    return "".join(
        json.dumps({key: row[key] for key in SIDECAR_KEYS}) + "\n" for row in rows
    )


def parse_sidecar(text):
    rows = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict):
            raise json.JSONDecodeError("not a JSON object", line, 0)
        rows.append(row)
    return rows


def classify(points, model):
    answers = []
    failures = []
    for batch in batches(points):
        try:
            text = model.answer(prompt(RUBRIC, batch))
        except ModelFailed as err:
            # A failed batch stays unlabelled by decision; its message goes on the page.
            failures.append((len(batch), str(err)))
            continue
        answers += parse_answer(text, {row["id"] for row in batch})
    return answers, failures
