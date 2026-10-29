#!/bin/sh
# Fail when agent-loaded text points at DESIGN.md. DESIGN.md is for
# maintainers; an agent that loads a pointer to it pays tokens for
# text that changes no action.
cd "$(dirname "$0")/../.." || exit 2

set --
for f in workflow/skills/*/SKILL.md workflow/skills/*/references/* \
	workflow/agents/*.md; do
	[ -f "$f" ] && set -- "$@" "$f"
done
[ $# -eq 0 ] && exit 0

if grep -nF 'DESIGN.md' "$@" /dev/null; then
	echo "agent-loaded text points at DESIGN.md" >&2
	exit 1
fi
exit 0
