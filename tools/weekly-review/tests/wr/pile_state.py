"""The waiting pile as pile.waiting_pile returns it.

The default is what the default records give: the default feedback bead
(wf-a1) and wr.bead().awaiting_use() (wf-b1) at wr.NOW.
"""


def area_row(**overrides):
    return {
        "area": "majordomo",
        "count": 1,
        "oldest_id": "wf-a1",
        "oldest_title": "Ask fewer",
        "oldest_created": "2026-11-02",
        **overrides,
    }


def awaiting_row(**overrides):
    return {"id": "wf-b1", "title": "Commit freely", "days": 20, **overrides}


def pile(**overrides):
    return {"feedback": [area_row()], "awaiting_use": [awaiting_row()], **overrides}
