# The readiness check

Start a `workflow:worker` to check each bead, including each bead of an
epic or chain and each story added to it. You judge nothing about the
bead's contents yourself. Its brief: read the bead (labels, description,
acceptance, epic) and the files it names, as on main now; load
`bjornstack:story-definition` and run its Handoff checklist item on
decisions and tenets over the bead; edit nothing until the human
approves its acceptance or why, then write exactly that, removing
`triage` in the same `bd update` as an approved acceptance; report
whether the bead is ready, whether it is a standalone skill-text story
("From intent to landed work"), and whether it is an epic. A named
mechanism that clashes with a decision or tenet the bead does not name
(by id or tenet number, with which wins) makes it not ready; the report
names the mechanism, the decision id or tenet number, and the sentence
it clashes with. For a bead not ready it names what is missing (the
`triage` label, the why, the acceptance, the open behaviour, or the
clash), and returns in that report its suggested acceptance, each take
written in, with the remaining questions beside it. Where that
acceptance rests on a recorded decision, it copies the rule's text from
the decision, citing the decision's id as its source, and asks for no
new decision holding it. The brief carries word for word the "Decisions"
paragraph that begins "Before any other point reaches the user" as its
test for each open point, Calls taken meaning its report, and the kept
list pasted in; a conflict is a question naming both sources.

A bead that is not ready is not started. Relay what is missing and the
worker's suggestions, and offer a story-definition interview on it,
unless the why is its only gap. Keep that worker (SendMessage) for the
bead's remaining definition. No agent removes `triage` on its own
judgment. A list of ready or triaged beads you give marks ready only
beads the check passed, and the rest as needing their acceptance settled
first. A request only to settle or discuss a bead's acceptance starts no
work and gets no check.
