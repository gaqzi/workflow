# Pruning candidates

Part of "Reviewing feedback", run when the user names one skill, or one
layer: a glob such as `agents/*.md` or `references/*`. One skill or layer
per run.

A skill resolves against the target repo "Where it goes" picks for it,
not the session's directory. A layer names no skill, so it resolves
against the default target repo, or bjornstack's when the user says
bjornstack. The glob matches at any depth under the directory holding
that repo's `skills/` and `agents/`, so `agents/*.md` and `references/*`
work as written. An unknown skill name, a glob matching no file, or a
second name stops the run before any worker: say which, and guess
nothing.

Spawn one opus worker (`workflow:worker`, model opus) with the skill or
glob, the beads the review read, and the path of this file. It only
reads: it edits no file, files no bead, and runs no command that writes.

## Grounds

Exactly three: a rule becomes a pruning candidate when it is said in
two places, could be enforced by a script, or is contradicted by later
feedback. The rule lies inside the named skill or glob; its second place
may lie anywhere in the target repo. Invent no other ground. "Nobody has cited this rule" is never one: source lines
and call logs die at dispatch close-out, and a rule that is simply
followed leaves no trace, so it would select quiet working rules.

## Candidates

Each candidate has:

- the rule, as a short quote with its `file:line`;
- its ground, one of the three;
- its kind: delete; merge to one home plus a pointer; move to
  `references/`; or turn into a script;
- its evidence: the `file:line` of each place that says it, or of the
  script that would enforce it, or the `<repo> <bead-id>` of each
  feedback bead that contradicts it;
- the words saved, counted by whitespace split.

Rank by words saved, most first. Show them beside the rule candidates.

## What the user picks

Every candidate is the user's pick. Put each deletion, merge, move to
`references/` and script to the user and apply none; the review removes
nothing. Text the skill's design record marks superseded is no candidate:
whoever edits the skill must already remove it.
