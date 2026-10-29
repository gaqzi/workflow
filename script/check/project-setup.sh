#!/bin/sh
# Black-box check of workflow:project-setup, story wf-5gs.1. It drives
# the real installer, then the installed script/context, against
# throwaway repos (git init, bd init) in $TMPDIR. It never touches this
# repo's beads and never pushes. This is the only layer for the story:
# the installer and the context script are shell around files and bd,
# so there is no pure function to test beneath it. Each case is one
# scenario and compares one observed state to one literal.
#
# Cases:
#   1. a fresh repo is stamped
#   2. a bead's context holds its area's accepted decision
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
	echo "PRIME.md block has Starting work: $(prime_block "$repo" | grep -cx '## Starting work')"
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
PRIME.md block has Starting work: 1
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

exit "$failed"
