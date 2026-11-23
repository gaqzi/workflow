"""A stand-in for `claude -p --model sonnet --tools "" --strict-mcp-config
--setting-sources "" --no-session-persistence`, installed as an executable named `claude`.

It models only what tests/test_weekly_review_claude_contract.py checks against
the real tool: the call is that argv with the prompt on stdin,
and the answer is JSONL on stdout (decision wf-hvf).

The stub refuses any other argv (exit 2, the argv on stderr). Its answers come
from the JSONL file named by CLAUDE_STUB_ANSWERS and from nowhere else: with
the variable unset or the file missing it fails. It prints, in the file's
order, the answer rows whose id is the id of a row of the batch in the prompt
(a prompt line that is a JSON object with an "id"), and nothing for any other id.

A prompt that holds no such row is a say-back call (one rule's paragraph, asked
for one sentence). It is answered with the text of CLAUDE_STUB_SAYBACK, as given,
and fails when the variable is unset.
"""

import json
import os
import sys

EXPECTED_ARGV = [
    "-p",
    "--model",
    "sonnet",
    "--tools",
    "",
    "--strict-mcp-config",
    "--setting-sources",
    "",
    "--no-session-persistence",
]


def batch_ids(prompt):
    ids = set()
    for line in prompt.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and "id" in row:
            ids.add(row["id"])
    return ids


def main(argv):
    if argv != EXPECTED_ARGV:
        sys.stderr.write(f"fake claude: expected argv {EXPECTED_ARGV}, got {argv}\n")
        return 2
    ids = batch_ids(sys.stdin.read())
    if not ids:
        sys.stdout.write(os.environ["CLAUDE_STUB_SAYBACK"])
        return 0
    answers = os.environ["CLAUDE_STUB_ANSWERS"]
    with open(answers) as lines:
        for line in lines.read().splitlines():
            if line.strip() and json.loads(line)["id"] in ids:
                sys.stdout.write(line + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
