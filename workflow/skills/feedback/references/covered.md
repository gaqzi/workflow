# Covered beads

Part of "Reviewing feedback", run after the reads and before grouping.

## Finding them

A bead is covered when a text on the main branch fully states its
`Rule guess:`. Look in the bead's repo and, when its `Skill:` line names
a skill, in that skill's target as "Where it goes" picks it:
bjornstack's repo for a bjornstack skill, else the workflow target. Read
main, not the working tree:
`git -C '<repo>' grep -nF '<phrase>' main --`, then the lines around
each hit. A repo with no `main` branch covers nothing: say so in one
line and go on. A text that states only part of the rule, or a broader
rule the bead would sharpen, does not cover it, and the bead stays in
the review.

Show the covered beads beside the candidates, one line each:

```
<repo> <bead-id>: <rule guess> — <file:line> "<quote>"
```

`<repo>` is the absolute path of the repo the bead was read from: the
target's directory for a bead read through `target-bd`. `<file:line>` is
the path from the covering repo's root and the line on main where the
quote starts, without git grep's `main:` prefix; when the covering repo
is not the bead's, its absolute path comes first, as
`<covering-repo>/<path>:<line>`. `<quote>` is the covering text,
verbatim. A covered bead is left out of every group and every count.

## Closing them

In the message that shows the candidates, ask which covered beads to
close. A bead closes only after the user's yes names it by its id; an id
that was not shown closes nothing, and a reply that names no id closes
nothing, so ask again with the ids.

Close the named beads in the order shown, one call each, through
`target-bd` with `FEEDBACK_REPO` set to the bead's `<repo>`, never
`bd -C`, with `dangerouslyDisableSandbox: true` as "Where it goes" says.
`<YYYY-MM-DD>` is the date of the user's yes (`date +%F`):

```bash
FEEDBACK_REPO='<repo>' '<base-dir>/scripts/target-bd' close <bead-id> \
  --reason 'Covered on main: <file:line>. User agreed <YYYY-MM-DD>.'
```

A close that exits non-zero stops the rest: say which bead and repo
failed and which beads did close. A call the sandbox refuses is not
failed: rerun it as "Where it goes" says.
