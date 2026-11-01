#!/bin/sh
# Black-box check of workflow:project-setup. It drives the real
# installer (workflow/skills/project-setup/script/install) against a
# throwaway repo (git init, bd init in embedded mode) in $TMPDIR, and
# reads back what it wrote; it also checks the shipped release
# statically. What the installed script/context does is proved by its
# own Python tests, not here. It never touches this repo's beads and
# never runs bd dolt push. Each case builds one state and compares it to
# one literal.
#
# A bd init costs about 5 s, so a case does not build its own repo. One
# repo carries the cases that need one:
#   install    cases 1-7. Every case starts from reset_repo, which puts
#              back what a fresh bd init left and stops the run (exit 2,
#              naming the paths) if the repo's file listing then differs
#              from the one taken right after bd init.
# Cases 18-21 are static and need no repo.
#
# Each group is a job (job_install, job_static) that runs in a subshell
# with its own work dir and log, so groups share no repo and no temp
# file. At most four jobs run at once; four keeps a small machine from
# running several CPU-bound bd databases at once, and the two jobs here
# never reach it. When the cap is reached the scheduler waits for the
# oldest started job, not for the first to end. The order of $start at
# the end of the file is the launch order; install is first because it
# is the slow one. Each job is its own process group, so an interrupt
# stops the jobs' children too. A job passing prints nothing. When all
# have ended, the log of every failed job is printed whole, in case
# order; a job that dies (a failed bd init exits 2) fails the run and is
# named. The cases of a job run in the order below, and the exit status
# is 0 only when every job exited 0. The scheduler is at the end of the
# file.
#
# Cases:
#   1. a fresh install (CLAUDE.md at mode 640) is stamped with the release
#      named in releases/current and the same files map as release.json;
#      script/context, script/decisions (executable), the PRIME.md block
#      body and the CLAUDE.md block body equal the release's, their
#      sha256 equal the map's entries (read back as 64 hex); the map's
#      keys are exactly script/context, script/decisions,
#      .beads/PRIME.md#block, CLAUDE.md#block, in that order; the
#      PRIME.md block holds the four sections in order and names
#      script/context <id>; the CLAUDE.md block starts
#      "## BEADS WITH DECISIONS"; bd init's "## Beads Issue Tracker"
#      section is read back before and left as it was; the mode of
#      CLAUDE.md survives and no .CLAUDE.md.* temp file is left
#   2. an install replaces an existing "## BEADS WITH DECISIONS" section
#      of CLAUDE.md (one row with a section after it, one with it last)
#      or appends the block when there is none, or creates CLAUDE.md when
#      the repo has none: no "Old text.", the other sections kept, exactly
#      one heading, one marker pair, the block the release's, bd init's
#      section unchanged; the seeded CLAUDE.md is read back before the
#      install, and the row without a section is the one where the block
#      must appear on its own; two more rows: an old section just before
#      bd init's markers, and one holding a fenced code block with a "#"
#      line; bd's marker pair and section stay byte-identical and the
#      whole old section goes
#   3. install with an invalid --areas (not json, an areas that is not an
#      object, a key outside the pattern, an empty and a newline key) or
#      without --areas (with only --to, or with --to and the current
#      --release) exits 2, names --areas and, for an invalid one, the
#      cause, and writes nothing; each row reads the stamp back (absent)
#      before the install
#   4. install refuses when a managed file (script/context,
#      script/decisions, the PRIME.md, areas, stamp and CLAUDE.md files)
#      is a symlink to a file outside the repo, or script or .beads is a
#      symlink to a directory outside it, and leaves the outside
#      unchanged and CLAUDE.md as it was
#   5. an install refuses before its first write when CLAUDE.md is a
#      directory or a read-only file, or the repo root is read-only: exit
#      non-zero naming CLAUDE.md, no temp file, and PRIME.md,
#      script/context, the stamp, the areas file and CLAUDE.md read back
#      as before
#   6. an install warns 'SessionStart hook "bd prime --hook-json" not
#      found in .claude/settings.json' when that file lacks the hook (a
#      hook-less file without a trailing newline), has it under another
#      event or in a non-command field, is absent, or is a FIFO (without
#      hanging: a watchdog kills a hang with 124), and leaves the file
#      byte-identical (absent stays absent, the FIFO stays a FIFO); with
#      the hook bd init wrote it prints no such line and its first line
#      starts "installed release "; the hook count and the file's kind
#      are read back first, so the untouched row is the one where the
#      hook must be found and an absence check cannot pass on a failed
#      setup
#   7. the installer run as the skill runs it, from the repo root with
#      no --to: exit 0, the stamp in that repo names the current
#      release, the areas file holds api,web, and the directory the
#      check runs from gains no stamp (read back before and after); the
#      repo's stamp is read back (absent) before the install; this is
#      also the control that an install with --areas succeeds, so case
#      3's absence rows cannot pass on a failed setup
#  18. the release named in releases/current is the sha256 of its
#      shipped files concatenated in the key order of its release.json
#      (a "#block" key is files/<basename>.block); the four keys and
#      files are counted first, so an empty current or a missing file
#      fails
#  19. release.json of the current release has from null, a non-empty
#      note that says "areas' current decisions", and no migrate file
#      beside it
#  20. the shipped blocks have their shape: the PRIME.md block has the
#      four ## sections in order and fewer than 60 lines, marks the
#      "script/context --area" line read-only and never says to commit
#      docs/decisions.md; the CLAUDE.md block is its heading and three
#      non-empty lines, read per line: line 1 the claim and area forms
#      and "decisions", line 2 the areas file, line 3 the decisions
#      script and file; it holds "at least one", not the word "commit",
#      and none of "release", "stamp", "sha"
#  21. the skill's shape (static): SKILL.md has the frontmatter name
#      and disable-model-invocation, names /project-setup install and
#      /project-setup update; the evals hold one eval, no-areas, with
#      its one script-graded assertion and a non-empty files list whose
#      paths all exist under the skill; DESIGN.md has headings starting
#      Decisions, Lessons, Acceptance and Open questions; both
#      workflow plugin descriptions say "project setup"
cd "$(dirname "$0")/../.." || exit 2

skill=$PWD/workflow/skills/project-setup
areas='{"areas":{"api":{"loads":[],"rules":[],"dirs":["src/api/"]},"web":{"loads":[],"rules":[],"dirs":["src/web/"]}}}'
release=$(cat "$skill/releases/current" 2>/dev/null)
files=$skill/releases/$release/files
manifest=$skill/releases/$release/release.json

work=$(mktemp -d "${TMPDIR:-/tmp}/project-setup.XXXXXX") || exit 2
trap 'rm -rf "$work"' EXIT

failed=0

# Compares one state to one literal. On a difference it prints the case,
# both sides and, when given, a label and the output that produced them.
verify() {
	title=$1 expected=$2 actual=$3 label=${4:-} extra=${5:-}
	[ "$actual" = "$expected" ] && return 0
	echo "$title" >&2
	echo "--- expected" >&2
	echo "$expected" >&2
	echo "--- actual" >&2
	echo "$actual" >&2
	if [ -n "$label" ]; then
		echo "--- $label" >&2
		echo "$extra" >&2
	fi
	failed=1
}

# Builds a repo where bd init has run and no convention is installed, and
# sets $repo to its path. bd init runs per folder in embedded mode (its
# default); the run stops if it did not, so a case can never use the
# shared dolt server.
fresh_repo() {
	repo=$work/$1
	mkdir "$repo" || exit 2
	git -C "$repo" init -q
	(cd "$repo" && bd init --non-interactive >/dev/null 2>&1)
	dolt_mode=$(jq -r .dolt_mode "$repo/.beads/metadata.json" 2>/dev/null)
	if [ "$dolt_mode" != embedded ]; then
		echo "project-setup check: bd init in $1 did not give an embedded database (dolt_mode: ${dolt_mode:-unreadable})" >&2
		exit 2
	fi
}

install_with_areas() {
	"$skill/script/install" --to "$1" --areas "$areas" 2>&1
}

# Runs a command for at most 20s with its output going to the file in $1;
# the command may leave children behind. It kills the whole process
# group: alarm+exec kills only the shell, and the orphaned jq keeps the
# pipe open. Exits 124 on timeout, 128+signal if the child died from one.
bounded_group() {
	perl -e '
		my $out = shift; my $pid = fork();
		if ($pid == 0) { setpgrp(0, 0); open(STDOUT, ">", $out); open(STDERR, ">&", \*STDOUT); exec @ARGV; exit 127 }
		$SIG{ALRM} = sub { kill "KILL", -$pid; waitpid($pid, 0); exit 124 };
		$SIG{TERM} = $SIG{INT} = sub { kill "KILL", -$pid; waitpid($pid, 0); exit 143 };
		alarm 20; waitpid($pid, 0); exit(($? & 127) ? 128 + ($? & 127) : $? >> 8);
	' "$@"
}

# The block body between the markers, without the markers.
prime_block() {
	sed -n '/^<!-- workflow:project-setup -->$/,/^<!-- \/workflow:project-setup -->$/{//!p;}' "$1/.beads/PRIME.md" 2>/dev/null
}

# The block body in CLAUDE.md between the markers, without the markers.
claude_block() {
	sed -n '/^<!-- workflow:project-setup -->$/,/^<!-- \/workflow:project-setup -->$/{//!p;}' "$1/CLAUDE.md" 2>/dev/null
}

# bd init's section of CLAUDE.md, markers included.
beads_section() {
	sed -n '/^<!-- BEGIN BEADS INTEGRATION/,/^<!-- END BEADS INTEGRATION -->$/p' "$1/CLAUDE.md" 2>/dev/null
}

claude_sum() {
	cksum < "$1/CLAUDE.md" 2>/dev/null || echo absent
}

same_file() {
	cmp -s "$1" "$2" && echo yes || echo no
}

# Everything an install may write, as one comparable value.
written_state() {
	repo=$1
	echo "script/context: $([ -e "$repo/script/context" ] && echo present || echo absent)"
	echo "areas file: $([ -e "$repo/.beads/workflow-project-areas.json" ] && echo present || echo absent)"
	echo "stamp file: $([ -e "$repo/.beads/workflow-project-setup.json" ] && echo present || echo absent)"
	echo "PRIME.md: $([ -e "$repo/.beads/PRIME.md" ] && cksum < "$repo/.beads/PRIME.md" || echo absent)"
	echo "CLAUDE.md: $(claude_sum "$repo")"
}

# The jobs, run by the scheduler at the end of the file. A job body is not
# indented, and the helpers it defines exist only in that job's subshell.
job_install() {
# The install repo: the CLAUDE.md and settings.json that bd init wrote
# are kept aside, with a listing of the repo's files, so reset_repo can
# put the repo back to a fresh one and check that it did.
fresh_repo install
home=$repo
mkdir "$work/pristine"
cp -p "$home/CLAUDE.md" "$work/pristine/CLAUDE.md"
cp -p "$home/.claude/settings.json" "$work/pristine/settings.json"

# The repo's paths, without .git and bd's database.
listing() {
	(cd "$1" && find . -path ./.git -prune -o -path ./.beads/embeddeddolt -prune -o -print | sort)
}
listing "$home" >"$work/pristine/listing"

reset_repo() {
	chmod 755 "${1:?}"
	rm -rf "$1/script" "$1/CLAUDE.md" "$1/.claude/settings.json" "$1"/.CLAUDE.md.* \
		"$1/.beads/PRIME.md" "$1/.beads/workflow-project-areas.json" "$1/.beads/workflow-project-setup.json"
	mkdir -p "$1/.claude"
	cp -p "$work/pristine/CLAUDE.md" "$1/CLAUDE.md"
	cp -p "$work/pristine/settings.json" "$1/.claude/settings.json"
	listing "$1" >"$work/now.listing"
	if ! cmp -s "$work/pristine/listing" "$work/now.listing"; then
		echo "project-setup check: reset_repo did not restore a fresh repo; paths only after (>) or only before (<) the reset:" >&2
		diff "$work/pristine/listing" "$work/now.listing" >&2
		exit 2
	fi
}

# case 1: one install of a fresh repo, read in full. CLAUDE.md is set to
# mode 640 first; bd init's section and the mode are read back before.
mode_of() { ls -l "$1/CLAUDE.md" 2>/dev/null | cut -c 1-10; }
repo=$home
reset_repo "$repo"
chmod 640 "$repo/CLAUDE.md"
beads_before=$(beads_section "$repo")
mode_before=$(mode_of "$repo")
output=$(install_with_areas "$repo")
code=$?
stamp=$repo/.beads/workflow-project-setup.json
actual="set up: bd init's section holds its heading: $(printf '%s\n' "$beads_before" | grep -cx '## Beads Issue Tracker')
set up: mode of CLAUDE.md: $mode_before
exit: $code
output starts with: $(printf '%s' "$output" | head -n 1 | cut -c 1-17)
release: $(jq -r .release "$stamp" 2>/dev/null)
files: $(jq -c .files "$stamp" 2>/dev/null)
script/context is the release's: $(same_file "$repo/script/context" "$files/script/context")
script/context sha256: $(shasum -a 256 <"$repo/script/context" | cut -d' ' -f1)
script/decisions is the release's: $(same_file "$repo/script/decisions" "$files/script/decisions")
script/decisions sha256: $({ shasum -a 256 <"$repo/script/decisions"; } 2>/dev/null | cut -d' ' -f1)
script/decisions is executable: $([ -x "$repo/script/decisions" ] && echo yes || echo no)
stamp file keys: $(jq -r '.files | keys_unsorted | join(",")' "$stamp" 2>/dev/null)
PRIME.md block is the release's: $(prime_block "$repo" | cmp -s - "$files/PRIME.md.block" && echo yes || echo no)
PRIME.md block sha256: $(prime_block "$repo" | shasum -a 256 | cut -d' ' -f1)
PRIME.md block headings: $(prime_block "$repo" | grep '^## ' | paste -sd'|' -)
PRIME.md block names script/context <id>: $(prime_block "$repo" | grep -qF 'script/context <id>' && echo yes || echo no)
CLAUDE.md block is the release's: $(claude_block "$repo" | cmp -s - "$files/CLAUDE.md.block" && echo yes || echo no)
CLAUDE.md block sha256: $(claude_block "$repo" | shasum -a 256 | cut -d' ' -f1)
CLAUDE.md block first line: $(claude_block "$repo" | head -n 1)
bd init's section is unchanged: $([ "$(beads_section "$repo")" = "$beads_before" ] && echo yes || echo no)
stamp hashes are 64 hex: $(jq -r '.files | [.["script/context"], .["script/decisions"], .[".beads/PRIME.md#block"], .["CLAUDE.md#block"]] | map(test("^[0-9a-f]{64}$")) | all' "$stamp" 2>/dev/null)
area keys: $(jq -r '.areas | keys | join(",")' "$repo/.beads/workflow-project-areas.json" 2>/dev/null)
mode of CLAUDE.md after the install: $(mode_of "$repo")
temp files in the repo root: $(find "$repo" -maxdepth 1 -name '.CLAUDE.md.*' | wc -l | tr -d ' ')"
expected="set up: bd init's section holds its heading: 1
set up: mode of CLAUDE.md: -rw-r-----
exit: 0
output starts with: installed release
release: $(cat "$skill/releases/current" 2>/dev/null)
files: $(jq -c .files "$manifest" 2>/dev/null)
script/context is the release's: yes
script/context sha256: $(jq -r '.files["script/context"]' "$manifest" 2>/dev/null)
script/decisions is the release's: yes
script/decisions sha256: $(jq -r '.files["script/decisions"]' "$manifest" 2>/dev/null)
script/decisions is executable: yes
stamp file keys: script/context,script/decisions,.beads/PRIME.md#block,CLAUDE.md#block
PRIME.md block is the release's: yes
PRIME.md block sha256: $(jq -r '.files[".beads/PRIME.md#block"]' "$manifest" 2>/dev/null)
PRIME.md block headings: ## Starting work|## Recording work|## Decisions|## Ending a session
PRIME.md block names script/context <id>: yes
CLAUDE.md block is the release's: yes
CLAUDE.md block sha256: $(jq -r '.files["CLAUDE.md#block"]' "$manifest" 2>/dev/null)
CLAUDE.md block first line: ## BEADS WITH DECISIONS
bd init's section is unchanged: yes
stamp hashes are 64 hex: true
area keys: api,web
mode of CLAUDE.md after the install: -rw-r-----
temp files in the repo root: 0"
verify "case 1: a fresh install is stamped and writes the release's blocks" "$expected" "$actual" "installer output" "$output"

# case 2: one row per CLAUDE.md before the install. $2 names the
# function that makes the seed from the file bd init wrote; $3 is how
# many "## BEADS WITH DECISIONS" sections the seed holds (each with
# "Old text."), $4 how many "## Build" sections ("Build with make."),
# $5 how many sections bd init's CLAUDE.md holds after the seed. The
# setup line reads the seed back, so a failed setup fails the row.
seed_middle() { printf '\n## BEADS WITH DECISIONS\nOld text.\n\n## Build\nBuild with make.\n' >>"$1/CLAUDE.md"; }
seed_last() { printf '\n## BEADS WITH DECISIONS\nOld text.\n' >>"$1/CLAUDE.md"; }
seed_none() { printf '\n## Build\nBuild with make.\n' >>"$1/CLAUDE.md"; }
seed_absent() { rm -f "$1/CLAUDE.md"; }
seed_before_beads() {
	awk '/^<!-- BEGIN BEADS INTEGRATION/ { print "## BEADS WITH DECISIONS"; print "Old text."; print "" } { print }' "$1/CLAUDE.md" >"$work/seed.tmp" &&
		cp "$work/seed.tmp" "$1/CLAUDE.md"
}
seed_fenced() { printf '\n## BEADS WITH DECISIONS\n```\n# comment\n```\nOld text.\n\n## Build\nBuild with make.\n' >>"$1/CLAUDE.md"; }
holds() { cat "$1/CLAUDE.md" 2>/dev/null | grep -cF -- "$2"; }
holds_line() { cat "$1/CLAUDE.md" 2>/dev/null | grep -cx -- "$2"; }
replace_row() {
	name=$1 seed=$2 bd=$3 section=$4 build=$5
	repo=$home
	reset_repo "$repo"
	"$seed" "$repo"
	beads_before=$(beads_section "$repo")
	set_up="bd init's section: $(printf '%s\n' "$beads_before" | grep -cx '## Beads Issue Tracker'), BEADS WITH DECISIONS: $(holds_line "$repo" '## BEADS WITH DECISIONS'), Old text.: $(holds "$repo" 'Old text.'), Build: $(holds_line "$repo" '## Build'), Build with make.: $(holds "$repo" 'Build with make.')"
	output=$(install_with_areas "$repo")
	code=$?
	actual="set up: $set_up
exit: $code
Old text.: $(holds "$repo" 'Old text.')
Build: $(holds_line "$repo" '## Build')
Build with make.: $(holds "$repo" 'Build with make.')
BEADS WITH DECISIONS headings: $(holds_line "$repo" '## BEADS WITH DECISIONS')
marker pairs: $(holds_line "$repo" '<!-- workflow:project-setup -->') $(holds_line "$repo" '<!-- /workflow:project-setup -->')
CLAUDE.md block is the release's: $(claude_block "$repo" | cmp -s - "$files/CLAUDE.md.block" && echo yes || echo no)
bd init's section is unchanged: $([ "$(beads_section "$repo")" = "$beads_before" ] && echo yes || echo no)"
	expected="set up: bd init's section: $bd, BEADS WITH DECISIONS: $section, Old text.: $section, Build: $build, Build with make.: $build
exit: 0
Old text.: 0
Build: $build
Build with make.: $build
BEADS WITH DECISIONS headings: 1
marker pairs: 1 1
CLAUDE.md block is the release's: yes
bd init's section is unchanged: yes"
	verify "case 2: $name" "$expected" "$actual" "installer output" "$output"
}
replace_row "a section with another section after it is replaced and the other kept" seed_middle 1 1 1
replace_row "a section that is last in the file is replaced" seed_last 1 1 0
replace_row "without a section the block is appended and the other section kept" seed_none 1 0 1
replace_row "a section just before bd init's markers is replaced and bd's lines kept" seed_before_beads 1 1 0
replace_row "a section holding a fenced code block with a # line is replaced whole" seed_fenced 1 1 1
replace_row "a repo without CLAUDE.md gets one holding the block" seed_absent 0 0 0

# case 3: one row per way to ask for an install the installer refuses.
# $2 is a string the output must hold; the rest are the arguments after
# --to. The stamp is read back before, so a failed setup cannot pass as
# "nothing was written".
refuse_row() {
	name=$1 needle=$2
	shift 2
	repo=$home
	reset_repo "$repo"
	stamp_before=$([ -e "$repo/.beads/workflow-project-setup.json" ] && echo present || echo absent)
	before=$(written_state "$repo")
	output=$("$skill/script/install" --to "$repo" "$@" 2>&1)
	code=$?
	actual="stamp before: $stamp_before
exit: $code
output names --areas: $(printf '%s\n' "$output" | grep -qF -- '--areas' && echo yes || echo no)
output holds \"$needle\": $(printf '%s\n' "$output" | grep -qF -- "$needle" && echo yes || echo no)
$(written_state "$repo")"
	expected="stamp before: absent
exit: 2
output names --areas: yes
output holds \"$needle\": yes
$before"
	verify "case 3: install $name" "$expected" "$actual" "installer output" "$output"
}
refuse_row "with --areas that is not json" 'parse error' --areas 'not json'
refuse_row "with --areas whose areas is not an object" 'is an object' --areas '{"areas":["api"]}'
refuse_row "with an area key outside the allowed pattern" 'A b' --areas '{"areas":{"A b":{"loads":[],"rules":[],"dirs":[]}}}'
refuse_row "with an empty key and a newline key" '""' --areas '{"areas":{"":{},"\n":{}}}'
refuse_row "without --areas, with only --to" '--areas'
refuse_row "without --areas, with --to and the current --release" '--areas' --release "$release"

# case 4: one row per managed file or directory that is a symlink. A
# directory that holds the repo's database is moved aside and put back.
linked_file() {
	rel=$1
	slug=$(printf '%s' "$rel" | tr -c 'a-zA-Z\n' '_')
	repo=$home
	reset_repo "$repo"
	outside=$work/outside-$slug
	echo "outside, untouched" > "$outside"
	mkdir -p "$repo/$(dirname "$rel")"
	rm -f "$repo/$rel"
	ln -s "$outside" "$repo/$rel"
	claude_before=$(claude_sum "$repo")
	output=$(install_with_areas "$repo")
	code=$?
	actual="installer refused: $([ "$code" -ne 0 ] && echo yes || echo no)
outside file: $(cat "$outside")
CLAUDE.md as it was: $([ "$(claude_sum "$repo")" = "$claude_before" ] && echo yes || echo no)"
	expected="installer refused: yes
outside file: outside, untouched
CLAUDE.md as it was: yes"
	verify "case 4: $rel is a symlink to a file outside the repo" "$expected" "$actual" "installer output" "$output"
}
linked_dir() {
	rel=$1
	slug=$(printf '%s' "$rel" | tr -c 'a-zA-Z\n' '_')
	repo=$home
	reset_repo "$repo"
	outside=$work/outside-dir-$slug
	mkdir "$outside"
	[ -e "$repo/$rel" ] && { mv "$repo/$rel" "$work/kept-$slug" || { echo "project-setup check: could not move $rel aside in $repo" >&2; exit 2; }; }
	ln -s "$outside" "$repo/$rel"
	claude_before=$(claude_sum "$repo")
	output=$(install_with_areas "$repo")
	code=$?
	actual="installer refused: $([ "$code" -ne 0 ] && echo yes || echo no)
outside directory entries: $(ls -A "$outside" | wc -l | tr -d ' ')
CLAUDE.md as it was: $([ "$(claude_sum "$repo")" = "$claude_before" ] && echo yes || echo no)"
	rm -f "$repo/$rel"
	[ -e "$work/kept-$slug" ] && { mv "$work/kept-$slug" "$repo/$rel" || { echo "project-setup check: could not restore $rel in $repo" >&2; exit 2; }; }
	expected="installer refused: yes
outside directory entries: 0
CLAUDE.md as it was: yes"
	verify "case 4: $rel is a symlink to a directory outside the repo" "$expected" "$actual" "installer output" "$output"
}
linked_file script/context
linked_file script/decisions
linked_file .beads/PRIME.md
linked_file .beads/workflow-project-areas.json
linked_file .beads/workflow-project-setup.json
linked_file CLAUDE.md
linked_dir script
linked_dir .beads

# case 5: a CLAUDE.md the installer cannot write. The state before is
# read back with the setup; the install must refuse before any write, so
# the same state reads back after.
claude_kind() { if [ -d "$1/CLAUDE.md" ]; then echo directory; elif [ -w "$1/CLAUDE.md" ]; then echo writable-file; elif [ -f "$1/CLAUDE.md" ]; then echo read-only-file; else echo absent; fi; }
dir_kind() { if [ -w "$1" ]; then echo writable; else echo read-only; fi; }
refused_row() {
	name=$1 prepare=$2 kind=$3 root=${4:-writable}
	repo=$home
	reset_repo "$repo"
	mkdir -p "$repo/script"
	"$prepare" "$repo"
	before=$(written_state "$repo")
	set_up="CLAUDE.md is a $(claude_kind "$repo"); repo root is $(dir_kind "$repo"); script/ is $(dir_kind "$repo/script"); .beads is $(dir_kind "$repo/.beads")"
	output=$(install_with_areas "$repo")
	code=$?
	chmod 755 "$repo"
	chmod u+w "$repo/CLAUDE.md" 2>/dev/null
	actual="set up: $set_up
exit is non-zero: $([ "$code" -ne 0 ] && echo yes || echo no)
output names CLAUDE.md: $(printf '%s\n' "$output" | grep -cF 'CLAUDE.md')
temp files in the repo root: $(find "$repo" -maxdepth 1 -name '.CLAUDE.md.*' | wc -l | tr -d ' ')
$(written_state "$repo")"
	expected="set up: CLAUDE.md is a $kind; repo root is $root; script/ is writable; .beads is writable
exit is non-zero: yes
output names CLAUDE.md: 1
temp files in the repo root: 0
$before"
	verify "case 5: $name" "$expected" "$actual" "installer output" "$output"
}
make_directory() { rm -f "$1/CLAUDE.md" && mkdir "$1/CLAUDE.md"; }
make_read_only() { chmod a-w "$1/CLAUDE.md"; }
make_read_only_root() { chmod 555 "$1"; }
refused_row "a CLAUDE.md that is a directory is refused before anything is written" make_directory directory
refused_row "a read-only CLAUDE.md is refused before anything is written" make_read_only read-only-file
refused_row "a read-only repo root is refused before anything is written" make_read_only_root writable-file read-only

# case 6: the SessionStart hook warning. Each row reads the hook count
# and the kind of settings.json back before the install; the file is
# never written. Every install runs under the watchdog, so a hang on the
# FIFO fails the row (124).
hook_count() { { [ -f "$1/.claude/settings.json" ] && cat "$1/.claude/settings.json"; } 2>/dev/null | grep -cF 'bd prime --hook-json'; }
settings_state() {
	if [ -p "$1/.claude/settings.json" ]; then
		echo fifo
	elif [ -e "$1/.claude/settings.json" ]; then
		cksum < "$1/.claude/settings.json"
	else
		echo absent
	fi
}
settings_kind() { case $(settings_state "$1") in fifo) echo fifo ;; absent) echo absent ;; *) echo file ;; esac; }
make_hookless() { printf '{"hooks":{"SessionStart":[{"hooks":[{"type":"command","command":"bd prime"}]}]}}' > "$1/.claude/settings.json"; }
make_other_event() { printf '{"hooks":{"SessionStart":[{"hooks":[{"type":"command","command":"bd prime"}]}],"PreCompact":[{"hooks":[{"type":"command","command":"bd prime --hook-json"}]}]}}' > "$1/.claude/settings.json"; }
make_other_field() { printf '{"hooks":{"SessionStart":[{"matcher":"bd prime --hook-json","hooks":[{"type":"command","command":"bd prime","description":"bd prime --hook-json"}]}]}}' > "$1/.claude/settings.json"; }
make_no_settings() { rm -f "$1/.claude/settings.json"; }
make_fifo() { rm -f "$1/.claude/settings.json" && mkfifo "$1/.claude/settings.json"; }
leave_settings() { :; }
hook_row() {
	name=$1 prepare=$2 kind=$3 hooks=$4 warnings=$5
	repo=$home
	reset_repo "$repo"
	"$prepare" "$repo"
	hooks_before=$(hook_count "$repo")
	before=$(settings_state "$repo")
	kind_before=$(settings_kind "$repo")
	bounded_group "$work/hook.out" "$skill/script/install" --to "$repo" --areas "$areas"
	code=$?
	output=$(cat "$work/hook.out")
	actual="settings.json before the install: $kind_before
hook lines in settings before the install: $hooks_before
install exit code (124 is the watchdog): $code
warning lines: $(printf '%s\n' "$output" | grep -cF 'SessionStart hook "bd prime --hook-json" not found in .claude/settings.json')
SessionStart lines: $(printf '%s\n' "$output" | grep -cF 'SessionStart hook')
first line starts with installed release: $(printf '%s\n' "$output" | head -n 1 | grep -c '^installed release ')
settings unchanged: $([ "$(settings_state "$repo")" = "$before" ] && echo yes || echo no)"
	expected="settings.json before the install: $kind
hook lines in settings before the install: $hooks
install exit code (124 is the watchdog): 0
warning lines: $warnings
SessionStart lines: $warnings
first line starts with installed release: 1
settings unchanged: yes"
	verify "case 6: $name" "$expected" "$actual" "installer output" "$output"
}
hook_row "settings without the hook are reported and left alone" make_hookless file 0 1
hook_row "a missing settings file is reported and stays missing" make_no_settings absent 0 1
hook_row "the hook bd init wrote is not reported" leave_settings file 1 0
hook_row "the hook under another event is reported" make_other_event file 1 1
hook_row "the hook text in a non-command field is reported" make_other_field file 1 1
hook_row "a settings file that is a FIFO is reported without hanging" make_fifo fifo 0 1

# case 7: the installer run from the repo root with no --to installs
# into the working directory, not into the directory the check runs from.
cwd_stamp() {
	cksum <"$PWD/.beads/workflow-project-setup.json" 2>/dev/null || echo absent
}
repo=$home
reset_repo "$repo"
repo_stamp_before=$([ -e "$repo/.beads/workflow-project-setup.json" ] && echo present || echo absent)
cwd_before=$(cwd_stamp)
output=$(cd "$repo" && "$skill/script/install" --areas "$areas" 2>&1)
code=$?
cwd_after=$(cwd_stamp)
actual="repo stamp before: $repo_stamp_before
exit: $code
repo stamp release: $(jq -r .release "$repo/.beads/workflow-project-setup.json" 2>/dev/null)
area keys: $(jq -r '.areas | keys | join(",")' "$repo/.beads/workflow-project-areas.json" 2>/dev/null)
check directory stamp unchanged: $([ "$cwd_before" = "$cwd_after" ] && echo yes || echo no)"
expected="repo stamp before: absent
exit: 0
repo stamp release: $release
area keys: api,web
check directory stamp unchanged: yes"
verify "case 7: the installer with no --to installs into the working directory" "$expected" "$actual" "installer output" "$output"

} # job_install

job_static() {
# case 18: recompute the release's name from release.json's .files keys
# in their stored order. A key ending in "#block" is the file
# files/<basename>.block; any other key is files/<key>.
shipped_path() {
	stem=${1%#block}
	if [ "$stem" != "$1" ]; then
		echo "$files/$(basename "$stem").block"
	else
		echo "$files/$1"
	fi
}
keys=$(jq -r '.files | keys_unsorted[]' "$manifest" 2>/dev/null)
found=0
computed=$(
	printf '%s\n' "$keys" | while IFS= read -r key; do
		cat "$(shipped_path "$key")" 2>/dev/null
	done | shasum -a 256 | cut -d' ' -f1
)
for key in $keys; do
	[ -f "$(shipped_path "$key")" ] && found=$((found + 1))
done
actual="keys read: $(printf '%s' "$keys" | grep -c .)
shipped files found: $found
release name: $computed"
expected="keys read: 4
shipped files found: 4
release name: $release"
verify "case 18: the release name is the sha256 of its shipped files in stamp key order" "$expected" "$actual"

# case 19: the first release has no predecessor and no migration, and
# says what it is. A migration is an optional file beside release.json.
# The note names the areas' decisions with the possessive.
note=$(jq -r .note "$manifest" 2>/dev/null)
actual="from is present and null: $(jq -r 'has("from") and .from == null' "$manifest" 2>/dev/null)
note is a non-empty string: $(jq -r '.note | type == "string" and length > 0' "$manifest" 2>/dev/null)
has migrate file: $(if [ -e "$skill/releases/$release/migrate" ]; then echo yes; else echo no; fi)
note holds areas' current decisions: $(printf '%s\n' "$note" | grep -cF "areas' current decisions")
note holds areas current decisions: $(printf '%s\n' "$note" | grep -cF 'areas current decisions')"
expected="from is present and null: true
note is a non-empty string: true
has migrate file: no
note holds areas' current decisions: 1
note holds areas current decisions: 0"
verify "case 19: release.json names no predecessor, carries a note that says areas' current decisions and no migrate file" "$expected" "$actual"

# case 20: the shipped blocks. Each line is one property, read from the
# release's files/. The CLAUDE.md block is read per line: line 1 is the
# first non-empty line after the heading.
block_text=$(cat "$files/CLAUDE.md.block" 2>/dev/null)
block_line() { tail -n +2 "$files/CLAUDE.md.block" 2>/dev/null | grep . | sed -n "$1p"; }
line_holds() { block_line "$1" | grep -qF -- "$2" && echo yes || echo no; }
prime_text=$(cat "$files/PRIME.md.block" 2>/dev/null)
actual="PRIME.md block headings: $(grep '^## ' "$files/PRIME.md.block" 2>/dev/null | paste -sd'|' -)
PRIME.md block has fewer than 60 lines: $([ -f "$files/PRIME.md.block" ] && [ "$(wc -l <"$files/PRIME.md.block")" -lt 60 ] && echo yes || echo no)
PRIME.md area line marked read-only: $(printf '%s\n' "$prime_text" | grep -F 'script/context --area <area>' | grep -cF 'read-only')
PRIME.md lines saying commit docs/decisions.md: $(printf '%s\n' "$prime_text" | tr '\n' ' ' | sed 's/  */ /g' | grep -cF 'commit `docs/decisions.md`')
CLAUDE.md block first line: $(head -n 1 "$files/CLAUDE.md.block" 2>/dev/null)
CLAUDE.md block headings: $(grep -c '^## ' "$files/CLAUDE.md.block" 2>/dev/null)
CLAUDE.md block non-empty lines after the heading: $(tail -n +2 "$files/CLAUDE.md.block" 2>/dev/null | grep -c .)
line 1 names script/context <id> --claim: $(line_holds 1 'script/context <id> --claim')
line 1 names script/context --area <area>: $(line_holds 1 'script/context --area <area>')
line 1 says decisions for the area form: $(line_holds 1 'decisions')
line 2 names .beads/workflow-project-areas.json: $(line_holds 2 '.beads/workflow-project-areas.json')
line 3 names script/decisions: $(line_holds 3 'script/decisions')
line 3 names docs/decisions.md: $(line_holds 3 'docs/decisions.md')
block holds at least one: $(printf '%s\n' "$block_text" | grep -cF 'at least one')
block lines with the word commit: $(printf '%s\n' "$block_text" | grep -ciw 'commit')
lines naming release, stamp or sha: $(printf '%s\n' "$block_text" | grep -ciE 'release|stamp|sha')"
expected="PRIME.md block headings: ## Starting work|## Recording work|## Decisions|## Ending a session
PRIME.md block has fewer than 60 lines: yes
PRIME.md area line marked read-only: 1
PRIME.md lines saying commit docs/decisions.md: 0
CLAUDE.md block first line: ## BEADS WITH DECISIONS
CLAUDE.md block headings: 1
CLAUDE.md block non-empty lines after the heading: 3
line 1 names script/context <id> --claim: yes
line 1 names script/context --area <area>: yes
line 1 says decisions for the area form: yes
line 2 names .beads/workflow-project-areas.json: yes
line 3 names script/decisions: yes
line 3 names docs/decisions.md: yes
block holds at least one: 1
block lines with the word commit: 0
lines naming release, stamp or sha: 0"
verify "case 20: the shipped blocks have their sections, size and lines" "$expected" "$actual"

# case 21: the skill's shape, read from the three roots given so a
# fixture can stand in for any of them.
shape_state() {
	dir=$1 plugin=$2 market=$3
	md=$dir/SKILL.md
	front=$(awk '/^---$/{n++; next} n==1{print} n>=2{exit}' "$md" 2>/dev/null)
	echo "SKILL.md exists: $([ -f "$md" ] && echo yes || echo no)"
	echo "frontmatter name: $(printf '%s\n' "$front" | sed -n 's/^name: *//p')"
	echo "disable-model-invocation lines: $(printf '%s\n' "$front" | grep -cx 'disable-model-invocation: true')"
	echo "names /project-setup install: $(grep -qF '/project-setup install' "$md" 2>/dev/null && echo yes || echo no)"
	echo "names /project-setup update: $(grep -qF '/project-setup update' "$md" 2>/dev/null && echo yes || echo no)"
	echo "evals: $(jq -c '[.evals[] | {name, script_graded}]' "$dir/evals/evals.json" 2>/dev/null)"
	eval_files=$(jq -r '.evals[] | select(.name == "no-areas") | .files[]' "$dir/evals/evals.json" 2>/dev/null)
	missing=0
	for f in $eval_files; do [ -e "$dir/$f" ] || missing=1; done
	echo "eval files present: $([ -n "$eval_files" ] && [ "$missing" = 0 ] && echo yes || echo no)"
	echo "DESIGN.md headings: $(sed -En 's/^#+ +(Decisions|Lessons|Acceptance|Open questions).*$/\1/p' "$dir/DESIGN.md" 2>/dev/null | sort | paste -sd, -)"
	echo "plugin.json says project setup: $(jq -r '.description | test("project setup"; "i")' "$plugin" 2>/dev/null)"
	echo "marketplace.json says project setup: $(jq -r '[.plugins[] | select(.name == "workflow") | .description | test("project setup"; "i")] | join(",")' "$market" 2>/dev/null)"
}
actual=$(shape_state "$skill" "$PWD/workflow/.claude-plugin/plugin.json" "$PWD/.claude-plugin/marketplace.json")
expected='SKILL.md exists: yes
frontmatter name: project-setup
disable-model-invocation lines: 1
names /project-setup install: yes
names /project-setup update: yes
evals: [{"name":"no-areas","script_graded":[".beads/workflow-project-setup.json does not exist"]}]
eval files present: yes
DESIGN.md headings: Acceptance,Decisions,Lessons,Open questions
plugin.json says project setup: true
marketplace.json says project setup: true'
verify "case 21: the skill's shape" "$expected" "$actual"

} # job_static

# The scheduler (described in the header). A job's exit status is 1 when
# a case failed and 2 when it died. $start is the launch order, $order
# the order logs are printed in; both must name the same jobs, or a job
# could run and its failure never be read.
cap=4
start="install static"
order="install static"

for name in $start; do
	case " $order " in *" $name "*) ;; *) echo "project-setup check: job $name is in start but not in order" >&2; exit 2 ;; esac
done
for name in $order; do
	case " $start " in *" $name "*) ;; *) echo "project-setup check: job $name is in order but not in start" >&2; exit 2 ;; esac
done

jobs_dir=$work/jobs
mkdir "$jobs_dir" || exit 2

# Each job is its own process group (set -m), so killing the group stops
# bd and the job's other children. bounded_group puts its command in a
# group of its own, so its perl wrapper kills that group when it gets
# TERM or INT. The work dir is removed only after they end. Only jobs
# not yet reaped are signalled: reap removes the pid file, because a
# finished job's pid may be reused.
stop_jobs() {
	for pidfile in "$jobs_dir"/*/pid; do
		kill -TERM -- "-$(cat "$pidfile")" 2>/dev/null
	done
	wait
	exit 2
}
trap stop_jobs INT TERM
set -m

reap() {
	wait "$(cat "$jobs_dir/$1/pid")"
	echo $? >"$jobs_dir/$1/status"
	rm -f "$jobs_dir/$1/pid"
}

started=
running=0
for name in $start; do
	if [ "$running" -ge "$cap" ]; then
		set -- $started
		reap "$1"
		shift
		started=$*
		running=$((running - 1))
	fi
	mkdir "$jobs_dir/$name" "$jobs_dir/$name/work" || exit 2
	(
		trap - EXIT INT TERM
		work=$jobs_dir/$name/work
		"job_$name"
		exit "$failed"
	) >"$jobs_dir/$name/log" 2>&1 &
	echo $! >"$jobs_dir/$name/pid"
	started="$started $name"
	running=$((running + 1))
done
for name in $started; do
	reap "$name"
done

for name in $order; do
	status=$(cat "$jobs_dir/$name/status")
	[ "$status" = 0 ] && continue
	cat "$jobs_dir/$name/log" >&2
	[ "$status" = 1 ] || echo "project-setup check: job $name died with status $status" >&2
	failed=1
done

exit "$failed"
