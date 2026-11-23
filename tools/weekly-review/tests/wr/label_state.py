"""Decision points, model answers and sidecar rows, one default each.

The defaults agree: wr.point() answered by wr.answer() is wr.sidecar_row().
"""

TS = "2026-11-18T10:00:00.000Z"
PROJECT = "-Users-ba-workspace-skills--private"
PATH = "/home/u/.claude/projects/p/s.jsonl"


def point(**overrides):
    """A point as transcripts.number returns it."""
    return {
        "id": "H0001",
        "kind": "H",
        "project": PROJECT,
        "path": PATH,
        "line": 3,
        "ts": TS,
        "question": "Which db?",
        "cand": True,
        "agent_before": "Which db?",
        "user": "pg",
        "section": None,
        **overrides,
    }


def answer(**overrides):
    """One label object as the model answers it."""
    return {
        "id": "H0001",
        "sub": 1,
        "turn_type": "decision",
        "asked": "technical",
        "rec": "yes",
        "outcome": "accepted",
        "mechanism": "other",
        **overrides,
    }


def sidecar_row(**overrides):
    """One row of the labels sidecar, keys in the written order."""
    return {
        "id": "H0001",
        "sub": 1,
        "asked": "technical",
        "rec": "yes",
        "outcome": "accepted",
        "mechanism": "other",
        "ts": TS,
        "project": PROJECT,
        "path": PATH,
        "line": 3,
        "question": "Which db?",
        "section": None,
        **overrides,
    }


def unlabelled_row(**overrides):
    """A point the model did not label: no asked, rec, outcome or mechanism."""
    return sidecar_row(
        **{"asked": None, "rec": None, "outcome": None, "mechanism": None, **overrides}
    )
