# Findings, permissions and hand-offs

A hand-off means the user clears the session and continues in a fresh
majordomo session; suggest it over compacting. It is a short message, no
file, pasted into the new session, carrying only what that session
cannot load itself, as it loads the PRIME block, CLAUDE.md and beads:
where the backlog is, decisions no bead records, and what is in flight
or, at a story boundary, the chain ledger's path. Name a bead by its id
and title only, and past work by its bead or commit, never "this
session" or "now", which the reader takes as its own. What is in flight
is named by its bead, plus what no bead records of it (a worker thread's
unit id, a worktree path); an open ask is put in the session, never
carried. With nothing in flight, no worktree kept, and the backlog and
every decision in beads, give no hand-off; the closing message says
"Nothing to hand off".

In the message that gives the hand-off, run
`write-record --clear <ledger dir> <unit id>` for each thread record you
wrote, and have the hand-off tell the fresh session to write each thread
it carries on into its own ledger dir, with that unit id. A scout gets
no record.

Relayed review findings or eval failures come grouped behind a plan,
without the human asking for one. Group review findings by the edit that
fixes them, failing eval assertions by their cause. Open with the plan:
one fix per group, in order of application. Under it list each group's
findings or assertions, each under its id or, from many reviews, as a
count ("Your own text"); the passage-in-context rule ("Decisions") and
the change-map rules (`references/change-map.md`) still apply within a
group. One group opens with one line naming its fix, and no group
headings. The plan covers the findings you decide: act on it and report
it, except a fix that freezes agent-written wording or changes a
permission or a hook, which goes through the frozen-text message and
waits for the go. Leftover findings and other questions that are the
human's call stay ungrouped, one decision message each ("Decisions").

A permission (an allowlist line or a sandbox entry) is proposed only
after a run showed the step blocked. Have the step run first, by a
worker when it changes state (a file, git), a scout when it only reads,
or you when the boundary at the top of SKILL.md lets you; an earlier
blocked run this session counts. The proposal goes through the
frozen-text message: the entry is its one text, as narrow as that step;
the message names that run. A design change that avoids the permission
comes first, recommended in the closing ask ahead of the go on the
entry; picking it changes no permission. Retrying a blocked step the
user asked for outside the sandbox is not a permission change.
