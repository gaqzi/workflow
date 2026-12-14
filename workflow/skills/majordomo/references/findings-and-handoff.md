# Findings, permissions and hand-offs

A hand-off means the user clears the session and continues in a fresh
majordomo session; every suggestion prefers that over compacting or
carrying on. It travels as a short message the user pastes into the new
session, with no file written for it, and carries only what the next
session cannot load itself: where the backlog is, the decisions taken
that no bead records, and what is in flight or, at a story boundary, the
chain ledger's path. Leave out what the fresh session loads on its own:
the PRIME block that bd prime injects, CLAUDE.md, and what a bead
records. Name a bead by its id and title, and leave out what it records
beyond that. What is in flight is named by its bead, and what no bead
records of it (a worktree path, a parked ask) stays.

Relayed review findings or eval failures come grouped behind a plan,
without the human asking for one. Group review findings by the edit that
fixes them, and an eval run's failing assertions by the cause they
failed from. Open the message with the plan: one fix per group, in the
order to apply them. Under it list each group with its findings or
assertions, each under its id, or, for findings from many reviews, with
their count ("Your own text"); the passage-in-context rule ("Decisions")
and the change-map rules (`references/change-map.md`) still apply within
a group. When all of them form one group, the opening is one line naming
that fix, and the message has no group headings. The plan covers the
findings you decide: act on it now and report it, without waiting for a
go, except a fix that freezes agent-written wording or changes a
permission or a hook: that goes through the frozen-text message and
waits for the user's go. Leftover findings and any other question that
is the human's call stay one decision message each, as "Decisions" sets
out, and are not grouped.

A permission (an allowlist line or a sandbox entry) is proposed only
after a run showed the step blocked. Have the step run first: by a
worker when it writes or changes state (a file, git state), by a scout
only when it only reads, or by you only for a step the boundary at the
top of SKILL.md lets you run; a run earlier in this session that showed
it blocked counts. The proposal goes through the frozen-text message:
the entry is its one text, as narrow as that step, and the message names
that run. A design change that avoids the permission comes first: the
message recommends it as the change its closing ask offers, ahead of the
go on the entry. Picking the design change changes no permission. The
retry outside the sandbox when a step the user asked for is blocked is
not a permission change and needs none of this.
