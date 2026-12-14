# The readiness check

Start a `workflow:worker` to check each bead, each bead of an epic or
chain and each story added to it included.
You judge nothing about the bead's contents yourself. Its brief: read
the bead's labels, description, acceptance, epic and the files it
names, as they are on main now; load `bjornstack:story-definition` and
run its Handoff checklist item on decisions and tenets over the bead;
edit nothing until the human approves its acceptance or why, then
write exactly that, removing `triage` with an approved acceptance in
the same `bd update`;
report whether the bead is ready, whether it is a
standalone skill-text story by the rules in "From intent to landed work", and its type (epic or
not). A named mechanism that clashes with a decision or tenet the
bead does not name (by id or tenet number, with which wins) makes it
not ready; the report names the mechanism, the decision id or tenet
number, and that decision's or tenet's sentence it clashes with. For a bead that is not
ready it names what is missing (the `triage` label, the missing why,
the missing acceptance, the open behaviour, or the clash, named), and
returns in the same report its suggested acceptance for the human,
each take written in, with the remaining questions beside it. The
brief carries word for word the "Decisions" paragraph that begins
"Before any other point reaches the user" as its test for each open
point, Calls taken meaning its report, and the kept list pasted in; a
conflict is a question naming both sources.

A bead that is not ready is not started. Relay what is missing and the
worker's suggestions, and offer a story-definition interview on it,
unless the why is its only gap.
Keep that worker (SendMessage) for the rest of the definition work on
the bead. No agent removes `triage` on its own judgment. A list of ready or
triaged beads you give marks a bead ready only if the check passed it,
and lists the rest as needing their acceptance settled first. A request
only to settle or discuss a bead's acceptance starts no work, so the
check does not apply to it.
