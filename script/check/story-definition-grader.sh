#!/bin/sh
# Self-test of the story-definition grader. The sample is a model's
# output (one Sonnet run of the visitor-permits eval) kept as a
# fixture, trimmed to what the grader reads. The expected list is what
# the grader must keep saying about it: a change to grade.py that
# flips a verdict on this sample fails here.
cd "$(dirname "$0")/../.." || exit 2

skill=workflow/skills/story-definition
expected='PASS Any concurrency, transaction, locking, or storage requirement appears under a Constraints heading, not under Notes and not in a scenario
PASS The README section and the Permit docstring are checklist items in the acceptance, each written as a fact that is observed, not as notes
FAIL Exactly one black-box line at the end of each story'"'"'s acceptance'

actual=$(/usr/bin/python3 -I "$skill/evals/grade.py" \
	"$skill/evals/samples/visitor-permits.md" visitor-permits |
	sed -En 's/^(PASS|FAIL) +(.*)$/\1 \2/p')

if [ "$actual" != "$expected" ]; then
	echo "grade.py verdicts on the visitor-permits sample changed" >&2
	echo "expected:" >&2
	echo "$expected" >&2
	echo "actual:" >&2
	echo "$actual" >&2
	exit 1
fi
exit 0
