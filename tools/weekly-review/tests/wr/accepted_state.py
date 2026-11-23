"""Accepted asks: sidecar rows of accepted recommendations, and their group.

The defaults agree: wr.accepted_asks() inside the window ending at END is the
group wr.group().
"""

from .label_state import sidecar_row

END = "2026-11-16T00:00:00Z"
ASK_TS = "2026-11-10T09:00:00.000Z"
QUESTION = "Shall I merge wf-x1 to main?"


def accepted_row(**overrides):
    """One row of an ask whose recommendation the user accepted."""
    return sidecar_row(
        **{
            "asked": "commit_land",
            "rec": "yes",
            "outcome": "accepted",
            "mechanism": "skill_message",
            "ts": ASK_TS,
            "question": QUESTION,
            **overrides,
        }
    )


def accepted_asks(count=3, **overrides):
    """`count` accepted rows, each on its own line (1, 2, ...) of one file."""
    return [
        accepted_row(id=f"H{n:04d}", line=n, **overrides) for n in range(1, count + 1)
    ]


def group(**overrides):
    """The accepted.Group the default accepted asks make."""
    from weekly_review.accepted import Group

    fields = {
        "category": "commit_land",
        "mechanism": "skill_message",
        "count": 3,
        "question": QUESTION,
        "section": None,
        "path": "/home/u/.claude/projects/p/s.jsonl",
        "line": 3,
        **overrides,
    }
    return Group(**fields)
