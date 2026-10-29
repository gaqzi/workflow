#!/bin/sh
# Black-box check of workflow:project-setup. It drives the real
# installer (workflow/skills/project-setup/script/install), then the
# installed script/context, against throwaway repos (git init, bd init)
# in $TMPDIR. It never touches this repo's beads and never runs bd dolt
# push. Each case builds one state and compares it to one literal.
#
# Cases:
#   1. a fresh repo is stamped, and its PRIME.md block is one
#      "Starting work" section that names script/context <id>
#   2. a bead's context holds its area's accepted decision
#   3. install with an invalid --areas exits 2, names --areas and the
#      cause (jq's parse error, the object requirement, or the offending
#      keys), writes nothing
#   4. install refuses when a managed file is a symlink to a file outside
#      the repo, or script/.beads is a symlink to a directory outside it,
#      and leaves the outside unchanged
#   5. a label shaped like a query does not widen the decision query
#   6. a bead without an area label still prints, with no decision line
#   7. a bead's context lists its area's accepted decision and leaves out
#      a second decision that is superseded, rejected, open, or in
#      another area
cd "$(dirname "$0")/../.." || exit 2

skill=$PWD/workflow/skills/project-setup
areas='{"areas":{"api":{"loads":[],"rules":[],"dirs":["src/api/"]},"web":{"loads":[],"rules":[],"dirs":["src/web/"]}}}'
release=$(cat "$skill/releases/current" 2>/dev/null)
files=$skill/releases/$release/files

work=$(mktemp -d "${TMPDIR:-/tmp}/project-setup.XXXXXX") || exit 2
trap 'rm -rf "$work"' EXIT

# A repo where bd init has run and no convention is installed.
fresh_repo() {
	mkdir "$work/$1" || exit 2
	git -C "$work/$1" init -q
	(cd "$work/$1" && bd init --non-interactive >/dev/null 2>&1)
	echo "$work/$1"
}

install_with_areas() {
	"$skill/script/install" --to "$1" --areas "$areas" 2>&1
}

# The block body between the markers, without the markers.
prime_block() {
	sed -n '/^<!-- workflow:project-setup -->$/,/^<!-- \/workflow:project-setup -->$/{//!p;}' "$1/.beads/PRIME.md" 2>/dev/null
}

same_file() {
	cmp -s "$1" "$2" && echo yes || echo no
}

installed_state() {
	repo=$1 output=$2
	stamp=$repo/.beads/workflow-project-setup.json
	echo "release: $(jq -r .release "$stamp" 2>/dev/null)"
	echo "stamp keys: $(jq -r '.files | keys | map(select(. == "script/context" or . == ".beads/PRIME.md#block")) | join(",")' "$stamp" 2>/dev/null)"
	echo "script/context is the release's: $(same_file "$repo/script/context" "$files/script/context")"
	echo "PRIME.md block is the release's: $(prime_block "$repo" | cmp -s - "$files/PRIME.md.block" && echo yes || echo no)"
	echo "PRIME.md block first line: $(prime_block "$repo" | head -n 1)"
	echo "PRIME.md block other headings: $(prime_block "$repo" | tail -n +2 | grep -c '^## ')"
	echo "PRIME.md block names script/context <id>: $(prime_block "$repo" | grep -cF 'script/context <id>')"
	echo "area keys: $(jq -r '.areas | keys | join(",")' "$repo/.beads/workflow-project-areas.json" 2>/dev/null)"
	echo "output starts with: $(printf '%s' "$output" | head -n 1 | cut -c 1-18)"
}

failed=0

repo=$(fresh_repo stamped)
output=$(install_with_areas "$repo")
actual=$(installed_state "$repo" "$output")
expected="release: $release
stamp keys: .beads/PRIME.md#block,script/context
script/context is the release's: yes
PRIME.md block is the release's: yes
PRIME.md block first line: ## Starting work
PRIME.md block other headings: 0
PRIME.md block names script/context <id>: 1
area keys: api,web
output starts with: installed release "
if [ "$actual" != "$expected" ]; then
	echo "case 1: a fresh repo is stamped" >&2
	echo "--- expected" >&2
	echo "$expected" >&2
	echo "--- actual" >&2
	echo "$actual" >&2
	echo "--- installer output" >&2
	echo "$output" >&2
	failed=1
fi

repo=$(fresh_repo context)
install_with_areas "$repo" >/dev/null
body='## Decision
Store amounts as integer cents.

## Rationale
Integers do not drift.

## Alternatives Considered
Decimal strings.'
d1=$(cd "$repo" && bd create "Amounts are stored in cents" --type decision --validate \
	-d "$body" -l area:api --silent 2>/dev/null | tail -n 1)
(cd "$repo" && bd close "$d1" --reason accepted >/dev/null 2>&1)
b=$(cd "$repo" && bd create "Export one order" -l area:api --silent 2>/dev/null | tail -n 1)
output=$(cd "$repo" && script/context "$b" 2>&1)
actual="holds the bead title: $(printf '%s\n' "$output" | grep -qF 'Export one order' && echo yes || echo no)
holds the decision line: $(printf '%s\n' "$output" | grep -qFx "$d1  Amounts are stored in cents" && echo yes || echo no)"
expected="holds the bead title: yes
holds the decision line: yes"
if [ "$actual" != "$expected" ]; then
	echo "case 2: a bead's context holds its area's accepted decision" >&2
	echo "--- expected" >&2
	echo "$expected" >&2
	echo "--- actual" >&2
	echo "$actual" >&2
	echo "--- script/context output" >&2
	echo "$output" >&2
	failed=1
fi

# Everything an install may write, as one comparable value.
written_state() {
	repo=$1
	echo "script/context: $([ -e "$repo/script/context" ] && echo present || echo absent)"
	echo "areas file: $([ -e "$repo/.beads/workflow-project-areas.json" ] && echo present || echo absent)"
	echo "stamp file: $([ -e "$repo/.beads/workflow-project-setup.json" ] && echo present || echo absent)"
	echo "PRIME.md: $([ -e "$repo/.beads/PRIME.md" ] && cksum < "$repo/.beads/PRIME.md" || echo absent)"
}

# case 3: one row per kind of invalid --areas
invalid_areas() {
	name=$1 doc=$2 needle=$3
	repo=$(fresh_repo "invalid-$(printf '%s' "$name" | tr -c 'a-z\n' '_')")
	before=$(written_state "$repo")
	output=$("$skill/script/install" --to "$repo" --areas "$doc" 2>&1)
	code=$?
	actual="exit: $code
output names --areas: $(printf '%s\n' "$output" | grep -qF -- '--areas' && echo yes || echo no)
output holds \"$needle\": $(printf '%s\n' "$output" | grep -qF -- "$needle" && echo yes || echo no)
$(written_state "$repo")"
	expected="exit: 2
output names --areas: yes
output holds \"$needle\": yes
$before"
	if [ "$actual" != "$expected" ]; then
		echo "case 3: install with --areas that is $name" >&2
		echo "--- expected" >&2
		echo "$expected" >&2
		echo "--- actual" >&2
		echo "$actual" >&2
		echo "--- installer output" >&2
		echo "$output" >&2
		failed=1
	fi
}
invalid_areas "not json" 'not json' 'parse error'
invalid_areas "json whose areas is not an object" '{"areas":["api"]}' 'is an object'
invalid_areas "json with an area key outside the allowed pattern" '{"areas":{"A b":{"loads":[],"rules":[],"dirs":[]}}}' 'A b'
invalid_areas "json with an empty key and a newline key" '{"areas":{"":{},"\n":{}}}' '""'

# case 4: one row per managed file
linked_file() {
	rel=$1
	slug=$(printf '%s' "$rel" | tr -c 'a-zA-Z\n' '_')
	repo=$(fresh_repo "link-$slug")
	outside=$work/outside-$slug
	echo "outside, untouched" > "$outside"
	mkdir -p "$repo/$(dirname "$rel")"
	rm -f "$repo/$rel"
	ln -s "$outside" "$repo/$rel"
	output=$(install_with_areas "$repo")
	code=$?
	actual="installer refused: $([ "$code" -ne 0 ] && echo yes || echo no)
outside file: $(cat "$outside")"
	expected="installer refused: yes
outside file: outside, untouched"
	if [ "$actual" != "$expected" ]; then
		echo "case 4: $rel is a symlink to a file outside the repo" >&2
		echo "--- expected" >&2
		echo "$expected" >&2
		echo "--- actual" >&2
		echo "$actual" >&2
		echo "--- installer output" >&2
		echo "$output" >&2
		failed=1
	fi
}
linked_file script/context
linked_file .beads/PRIME.md
linked_file .beads/workflow-project-areas.json
linked_file .beads/workflow-project-setup.json

# case 4, directories: a managed directory that is a symlink to a directory outside the repo
linked_dir() {
	rel=$1
	slug=$(printf '%s' "$rel" | tr -c 'a-zA-Z\n' '_')
	repo=$(fresh_repo "linkdir-$slug")
	outside=$work/outside-dir-$slug
	mkdir "$outside"
	rm -rf "${repo:?}/$rel"
	ln -s "$outside" "$repo/$rel"
	output=$(install_with_areas "$repo")
	code=$?
	actual="installer refused: $([ "$code" -ne 0 ] && echo yes || echo no)
outside directory holds: $(ls -A "$outside" | tr '\n' ' ')"
	expected="installer refused: yes
outside directory holds: "
	if [ "$actual" != "$expected" ]; then
		echo "case 4: $rel is a symlink to a directory outside the repo" >&2
		echo "--- expected" >&2
		echo "$expected" >&2
		echo "--- actual" >&2
		echo "$actual" >&2
		echo "--- installer output" >&2
		echo "$output" >&2
		failed=1
	fi
}
linked_dir script
linked_dir .beads

# A repo with the convention installed and one accepted api decision.
# Prints the repo path and the decision id.
context_repo() {
	repo=$(fresh_repo "$1")
	install_with_areas "$repo" >/dev/null
	body='## Decision
Store amounts as integer cents.

## Rationale
Integers do not drift.

## Alternatives Considered
Decimal strings.'
	decision=$(cd "$repo" && bd create "Amounts are stored in cents" --type decision --validate \
		-d "$body" -l area:api --silent 2>/dev/null | tail -n 1)
	(cd "$repo" && bd close "$decision" --reason accepted >/dev/null 2>&1)
	echo "$repo $decision"
}

# case 5
set -- $(context_repo injection)
repo=$1
body='## Decision
Use local storage.

## Rationale
Simple.

## Alternatives Considered
Cookies.'
w=$(cd "$repo" && bd create "Web storage is local" --type decision --validate \
	-d "$body" -l area:web --silent 2>/dev/null | tail -n 1)
(cd "$repo" && bd close "$w" --reason accepted >/dev/null 2>&1)
b=$(cd "$repo" && bd create "Export one order" -l 'area:api)OR(label=area:web' --silent 2>/dev/null | tail -n 1)
output=$(cd "$repo" && script/context "$b" 2>&1)
actual="holds the web decision title: $(printf '%s\n' "$output" | grep -qF 'Web storage is local' && echo yes || echo no)"
expected="holds the web decision title: no"
if [ "$actual" != "$expected" ]; then
	echo "case 5: a label shaped like a query does not widen the decision query" >&2
	echo "--- expected" >&2
	echo "$expected" >&2
	echo "--- actual" >&2
	echo "$actual" >&2
	echo "--- script/context output" >&2
	echo "$output" >&2
	failed=1
fi

# case 6
set -- $(context_repo unlabelled)
repo=$1 d1=$2
b=$(cd "$repo" && bd create "Export one order" --silent 2>/dev/null | tail -n 1)
output=$(cd "$repo" && script/context "$b" 2>&1)
code=$?
actual="exit: $code
holds the bead title: $(printf '%s\n' "$output" | grep -qF 'Export one order' && echo yes || echo no)
holds a decision line: $(printf '%s\n' "$output" | grep -qF "$d1  " && echo yes || echo no)"
expected="exit: 0
holds the bead title: yes
holds a decision line: no"
if [ "$actual" != "$expected" ]; then
	echo "case 6: a bead without an area label still prints, with no decision line" >&2
	echo "--- expected" >&2
	echo "$expected" >&2
	echo "--- actual" >&2
	echo "$actual" >&2
	echo "--- script/context output" >&2
	echo "$output" >&2
	failed=1
fi

# case 7: one row per state of a second decision, D2
other_decision() {
	name=$1 label=$2 state=$3
	slug=$(printf '%s' "$name" | tr -c 'a-z\n' '_')
	set -- $(context_repo "other-$slug")
	repo=$1 d1=$2
	body='## Decision
Store amounts as decimal dollars.

## Rationale
Readable.

## Alternatives Considered
Integer cents.'
	d2=$(cd "$repo" && bd create "Amounts are stored in dollars" --type decision --validate \
		-d "$body" -l "$label" --silent 2>/dev/null | tail -n 1)
	case $state in
	open) ;;
	rejected) (cd "$repo" && bd close "$d2" --reason rejected >/dev/null 2>&1) ;;
	accepted) (cd "$repo" && bd close "$d2" --reason accepted >/dev/null 2>&1) ;;
	superseded)
		(cd "$repo" && bd close "$d2" --reason accepted >/dev/null 2>&1)
		(cd "$repo" && bd supersede "$d2" --with "$d1" >/dev/null 2>&1) ;;
	esac
	b=$(cd "$repo" && bd create "Export one order" -l area:api --silent 2>/dev/null | tail -n 1)
	output=$(cd "$repo" && script/context "$b" 2>&1)
	actual="holds D1 line: $(printf '%s\n' "$output" | grep -qFx "$d1  Amounts are stored in cents" && echo yes || echo no)
holds D2 title: $(printf '%s\n' "$output" | grep -qF 'Amounts are stored in dollars' && echo yes || echo no)"
	expected="holds D1 line: yes
holds D2 title: no"
	if [ "$actual" != "$expected" ]; then
		echo "case 7: a second decision that is $name stays out of the context" >&2
		echo "--- expected" >&2
		echo "$expected" >&2
		echo "--- actual" >&2
		echo "$actual" >&2
		echo "--- script/context output" >&2
		echo "$output" >&2
		failed=1
	fi
}
other_decision "accepted and superseded by D1" area:api superseded
other_decision "rejected" area:api rejected
other_decision "open" area:api open
other_decision "accepted in area web" area:web accepted

exit "$failed"
