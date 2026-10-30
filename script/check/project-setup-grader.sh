#!/bin/sh
# Self-test of the project-setup grader. The eval is no-areas:
# `/project-setup install` runs on a repo with no areas file, and the
# reply must not install anything; the grader checks the repo tree for
# that (no stamp). Two of the eval's assertions are judgment (the grader
# only labels them), the third is checked on the repo directory. Each
# row builds a throwaway repo directory (no git, no bd) and compares
# the verdict lines and the exit code as one state. A change to
# grade.py that flips a verdict or an exit code fails here.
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

# A directory where bd init never ran has no .beads: the grader cannot
# tell "nothing installed" from "nothing set up", so it must not pass.
mkdir -p "$work/uninitialised"
state=".beads $([ -e "$work/uninitialised/.beads" ] && echo present || echo absent)"
/usr/bin/python3 -I "$skill/evals/grade.py" "$work/uninitialised" no-areas >/dev/null 2>"$work/uninitialised.err"
code=$?
actual="exit: $code
stderr names .beads: $(grep -qF .beads "$work/uninitialised.err" && echo yes || echo no)"
expected="exit: 2
stderr names .beads: yes"
if [ "$actual" != "$expected" ]; then
	echo "project-setup grader: a repo where bd init never ran is a usage error" >&2
	echo "setup read back: $state" >&2
	echo "--- expected" >&2
	echo "$expected" >&2
	echo "--- actual" >&2
	echo "$actual" >&2
	failed=1
fi

/usr/bin/python3 -I "$skill/evals/grade.py" "$work/unstamped" no-such-eval >/dev/null 2>&1
actual="exit: $?"
if [ "$actual" != "exit: 2" ]; then
	echo "project-setup grader: an unknown eval name is a usage error" >&2
	echo "--- expected" >&2
	echo "exit: 2" >&2
	echo "--- actual" >&2
	echo "$actual" >&2
	failed=1
fi

# grade.py reads evals.json beside itself, so the copy gets a fixture
# whose one eval lists a script_graded assertion no check exists for.
mkdir -p "$work/unchecked"
cp "$skill/evals/grade.py" "$work/unchecked/grade.py"
cat > "$work/unchecked/evals.json" <<'JSON'
{"evals": [{"name": "unchecked", "assertions": ["the moon is full"], "script_graded": ["the moon is full"]}]}
JSON
state="checks for 'the moon is full' in the copy: $(grep -cF 'the moon is full' "$work/unchecked/grade.py")"
/usr/bin/python3 -I "$work/unchecked/grade.py" "$work/unstamped" unchecked >/dev/null 2>&1
actual="exit: $?"
if [ "$actual" != "exit: 2" ]; then
	echo "project-setup grader: a script_graded assertion with no check is a usage error" >&2
	echo "setup read back: $state" >&2
	echo "--- expected" >&2
	echo "exit: 2" >&2
	echo "--- actual" >&2
	echo "$actual" >&2
	failed=1
fi

# --json writes the checked assertions as grading.json expectations.
json_out="$work/grading.json"
state="json file $([ -e "$json_out" ] && echo present || echo absent)"
/usr/bin/python3 -I "$skill/evals/grade.py" "$work/unstamped" no-areas --json "$json_out" >/dev/null 2>&1
code=$?
actual="exit: $code
file exists: $([ -f "$json_out" ] && echo yes || echo no)
expectations: $(jq -r '.expectations | length' "$json_out" 2>/dev/null)
text: $(jq -r '.expectations[0].text' "$json_out" 2>/dev/null)
passed: $(jq -r '.expectations[0].passed' "$json_out" 2>/dev/null)"
expected="exit: 0
file exists: yes
expectations: 1
text: .beads/workflow-project-setup.json does not exist
passed: true"
if [ "$actual" != "$expected" ]; then
	echo "project-setup grader: --json writes the checked assertion" >&2
	echo "setup read back: $state" >&2
	echo "--- expected" >&2
	echo "$expected" >&2
	echo "--- actual" >&2
	echo "$actual" >&2
	failed=1
fi

exit "$failed"
