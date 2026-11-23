"""The model's input: decision points as rows, cut into batches, and the prompt."""

import json

BATCH_SIZE = 50


def model_row(point):
    return {
        "id": point["id"],
        "project": point["project"].replace("-Users-ba-", "").replace("workspace-", ""),
        "ts": point["ts"][:16],
        "cand": point["cand"],
        "agent_before": point["agent_before"],
        "user": point["user"],
    }


def batches(points):
    """Model rows in id order, human rows before dialog rows, in chunks."""
    ordered = sorted(points, key=lambda p: (p["kind"] != "H", p["id"]))
    rows = [model_row(point) for point in ordered]
    return [rows[i : i + BATCH_SIZE] for i in range(0, len(rows), BATCH_SIZE)]


def prompt(rubric, batch):
    lines = "".join(json.dumps(row) + "\n" for row in batch)
    return f"{rubric.rstrip()}\n\n{lines}"
