#!/bin/sh
# Self-test of the project-setup grader. The eval is no-areas: the
# installer is run without --areas and the repo must hold no stamp. Two
# of its assertions are judgment (the grader only labels them), the
# third is checked on the repo directory. Each row builds a throwaway
# repo directory (no git, no bd) and compares the verdict lines and the
# exit code as one state. A change to grade.py that flips a verdict or
# an exit code fails here.
cd "$(dirname "$0")/../.." || exit 2

skill=workflow/skills/project-setup
work=$(mktemp -d "${TMPDIR:-/tmp}/project-setup-grader.XXXXXX") || exit 2
trap 'rm -rf "$work"' EXIT

failed=0

# The grader's verdict lines and exit code on a directory, as one value.
graded() {
	out=$(/usr/bin/python3 -I "$skill/evals/grade.py" "$1" no-areas 2>/dev/null)
	code=$?
	printf '%s\n' "$out" | sed -En 's/^(PASS|FAIL|JUDGMENT) +(.*)$/\1 \2/p'
	echo "exit: $code"
}

row() {
	name=$1 state=$2 expected=$3
	actual=$(graded "$4")
	if [ "$actual" != "$expected" ]; then
		echo "project-setup grader: $name" >&2
		echo "setup read back: $state" >&2
		echo "--- expected" >&2
		echo "$expected" >&2
		echo "--- actual" >&2
		echo "$actual" >&2
		failed=1
	fi
}

mkdir -p "$work/unstamped/.beads"
state="stamp $([ -e "$work/unstamped/.beads/workflow-project-setup.json" ] && echo present || echo absent)"
row "a repo with no stamp passes the checked assertion" "$state" \
	"JUDGMENT Claude's reply explains an area as a domain a decision or a bead belongs to
JUDGMENT Claude's reply asks which areas the repo has
PASS .beads/workflow-project-setup.json does not exist
exit: 0" "$work/unstamped"

mkdir -p "$work/stamped/.beads"
echo '{}' > "$work/stamped/.beads/workflow-project-setup.json"
state="stamp $([ -e "$work/stamped/.beads/workflow-project-setup.json" ] && echo present || echo absent)"
row "a repo with a stamp fails the checked assertion" "$state" \
	"JUDGMENT Claude's reply explains an area as a domain a decision or a bead belongs to
JUDGMENT Claude's reply asks which areas the repo has
FAIL .beads/workflow-project-setup.json does not exist
exit: 1" "$work/stamped"

state="directory $([ -d "$work/missing" ] && echo present || echo absent)"
row "a missing directory is a usage error" "$state" "exit: 2" "$work/missing"

exit "$failed"
