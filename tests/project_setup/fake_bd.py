"""A stand-in for `bd` that answers only the calls the contract suite covers.

The conftest installs this file's source as an executable named `bd`.
BD_FAKE_RECORDS names a file whose bytes are the answer of `bd export`.
`bd update --claim -- <id>` rewrites that file: the bead becomes in_progress
and gets an assignee, started_at, heartbeat_at and lease_expires_at, and its
updated_at moves, as a real bd claim does.
BD_FAKE_FAIL, when set, makes a covered call print that text on stderr and
exit 1. Any call not in COVERED exits 97 and names itself on stderr.
"""
import json
import os
import sys

CLAIMED_AT = "2026-11-01T10:00:00Z"
LEASE_ENDS_AT = "2026-11-01T10:05:00Z"


def export():
    path = os.environ.get("BD_FAKE_RECORDS")
    if path:
        with open(path, "rb") as answer:
            sys.stdout.buffer.write(answer.read())
    return 0


def claimed(record):
    # the keys come in the order bd writes them
    out = {}
    for key, value in record.items():
        out[key] = value
        if key == "issue_type":
            out["assignee"] = "Author"
    out.update(
        status="in_progress", updated_at=CLAIMED_AT, started_at=CLAIMED_AT,
        lease_expires_at=LEASE_ENDS_AT, heartbeat_at=CLAIMED_AT,
    )
    return out


def claim(bead_id):
    path = os.environ["BD_FAKE_RECORDS"]
    with open(path) as answer:
        records = [json.loads(line) for line in answer.read().splitlines() if line.strip()]
    rewritten = [claimed(r) if r["id"] == bead_id else r for r in records]
    with open(path, "w") as answer:
        answer.write("".join(json.dumps(r) + "\n" for r in rewritten))
    return 0


COVERED = {("export",): export}


def covered_call(argv):
    if len(argv) == 4 and argv[:3] == ["update", "--claim", "--"]:
        return lambda: claim(argv[3])
    return COVERED.get(tuple(argv))


def main(argv):
    call = covered_call(argv)
    if call is None:
        sys.stderr.write("fake bd: call not covered by the contract: " + " ".join(argv) + "\n")
        return 97
    failure = os.environ.get("BD_FAKE_FAIL")
    if failure is not None:
        sys.stderr.write(failure + "\n")
        return 1
    return call()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
