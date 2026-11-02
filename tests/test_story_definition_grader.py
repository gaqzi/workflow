"""The story-definition grader's verdicts on a kept model output.

The sample is one Sonnet run of the visitor-permits eval, trimmed to
what the grader reads. A change to grade.py that flips a verdict on it
fails here. JUDGMENT and detail lines are ignored.
"""

import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "workflow/skills/story-definition"


def verdicts(sample, eval_name):
    result = subprocess.run(
        [sys.executable, "-I", str(SKILL / "evals/grade.py"), str(sample), eval_name],
        check=False,
        capture_output=True,
        text=True,
    )
    lines = [
        line.split(None, 1)[0] + " " + line.split(None, 1)[1].strip()
        for line in result.stdout.splitlines()
        if line.startswith(("PASS", "FAIL"))
    ]
    return lines, result.returncode


def test_visitor_permits_sample_keeps_its_three_verdicts():
    assert verdicts(SKILL / "evals/samples/visitor-permits.md", "visitor-permits") == (
        [
            "PASS Any concurrency, transaction, locking, or storage requirement appears under a Constraints heading, not under Notes and not in a scenario",
            "PASS The README section and the Permit docstring are checklist items in the acceptance, each written as a fact that is observed, not as notes",
            "FAIL Exactly one black-box line at the end of each story's acceptance",
        ],
        1,
    )
