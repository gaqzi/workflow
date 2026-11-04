"""Recorded real ccli v0.1.0 output (trimmed) and the keys session-cost reads from it.

The fake ccli serves these files; the contract tests check that real ccli
returns the same shape for the keys read, so the fake is pinned to fact (wf-hvf).
"""

import json
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"

SESSION_ID = "42c4bb07-92d9-4623-920b-16106dd84199"
UNKNOWN_REF = "zzzzzzzz"


def recorded_show():
    return json.loads((FIXTURES / "show-session.json").read_text())


def recorded_log():
    return json.loads((FIXTURES / "log-session.json").read_text())


def recorded_unknown():
    """(stderr, exit code) of `ccli show <unknown ref> --json`."""
    stderr = (FIXTURES / "show-unknown.err").read_text()
    code = int((FIXTURES / "show-unknown.exit").read_text().split("=")[1])
    return stderr, code


def pick(source, keys):
    return {key: source[key] for key in keys}


def show_read(doc):
    """The part of `ccli show --json` the wrapper reads."""
    return {
        **pick(doc, ("id", "title", "live")),
        "by_model": [pick(m, ("name", "tokens", "cost")) for m in doc["by_model"]],
        "cost": pick(doc["cost"], ("usd", "unlogged_usd")),
        "files": [
            pick(f, ("path", "kind", "tokens", "cost"))
            for f in doc["files"]
            if f["kind"] == "main"
        ],
    }


def log_read(doc):
    """The part of `ccli log --json` the wrapper reads."""
    return {
        "turns": [
            pick(t, ("seq", "kind", "headline", "tokens", "cost")) for t in doc["turns"]
        ]
    }


def shape(value):
    """Key names and value types; a list is described by its first element."""
    if isinstance(value, dict):
        return {key: shape(item) for key, item in value.items()}
    if isinstance(value, list):
        return [shape(item) for item in value[:1]]
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, (int, float)):
        return "number"
    return type(value).__name__


SUBAGENT_REQUIRED = ("kind", "path", "agent_id", "turn", "tokens", "cost")
SUBAGENT_OPTIONAL = ("parent", "agent_type", "description", "attribution", "task")


def recorded_subagent_entries():
    """Two recorded files[] subagent entries: a depth-1 agent and its depth-2 child."""
    return json.loads((FIXTURES / "show-subagents.json").read_text())


def subagent_read(entry):
    """The part of a files[] subagent entry session-cost reads.

    ccli drops empty keys, so the optional ones appear only when present.
    """
    return {
        **pick(entry, SUBAGENT_REQUIRED),
        **{key: entry[key] for key in SUBAGENT_OPTIONAL if key in entry},
    }
