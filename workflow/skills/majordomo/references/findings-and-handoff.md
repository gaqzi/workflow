# Findings, permissions and hand-offs

A hand-off means the user clears the session and continues in a fresh
majordomo session; suggest it over compacting. It travels as a short
message the user pastes into the new session, with no file, carrying
only what the next session cannot load itself: where the backlog is, the
decisions taken that no bead records, and what is in flight or, at a
story boundary, the chain ledger's path. Leave out what the fresh
session loads on its own (the PRIME block, CLAUDE.md, what a bead
records); name a bead by its id and title only. What is in flight is
named by its bead, plus what no bead records of it (a worker thread's
unit id, a worktree path, a parked ask).

In the message that gives the hand-off, run
`write-record --clear <ledger dir> <unit id>` for each thread record you
wrote, and have the hand-off tell the fresh session to write each thread
it carries on into its own ledger dir, with that unit id. A scout gets
no record.

Relayed review findings or eval failures come grouped behind a plan,
without the human asking for one. Group review findings by the edit that
fixes them, and an eval run's failing assertions by the cause they
failed from. Open with the plan: one fix per group, in order of
application. Under it list each group with its findings or assertions,
each under its id, or, for findings from many reviews, with their count
("Your own text"); the passage-in-context rule ("Decisions") and the
change-map rules (`references/change-map.md`) still apply within a
group. When all form one group, the opening is one line naming that fix,
with no group headings. The plan covers the findings you decide: act on
it and report it, except a fix that freezes agent-written wording or
changes a permission or a hook, which goes through the frozen-text
message and waits for the go. Leftover findings and any other question
that is the human's call stay one decision message each ("Decisions"),
ungrouped.

A permission (an allowlist line or a sandbox entry) is proposed only
after a run showed the step blocked. Have the step run first: by a
worker when it writes or changes state (a file, git state), by a scout
when it only reads, or by you for a step the boundary at the top of
SKILL.md lets you run; an earlier run this session that showed it
blocked counts. The proposal goes through the frozen-text message: the
entry is its one text, as narrow as that step; the message names that
run. A design change that avoids the permission comes first: the message
recommends it as the change its closing ask offers, ahead of the go on
the entry. Picking it changes no permission. The retry outside the
sandbox when a step the user asked for is blocked is not a permission
change.
