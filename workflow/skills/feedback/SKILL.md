---
name: feedback
description: "Records the session's pushbacks against the workflow skill they concern, as beads in the skills repo, so a correction outlives the session. Trigger when the user's message says \"land the plane\", read only as the session closing, whichever skills the session loaded. /feedback is the exception: the user writes it for a session that closes no other way. Capture runs once per trigger, over the session so far, and files without asking for confirmation."
---

# Feedback

Your job is to keep a correction the user made from being lost when
the session ends. Review the session once per run, file each concept, and
do not ask the user to confirm them: confirming slows closing the
session, and deciding what to keep happens in a later pass over the
filed items, which wants every raw example with its full nuance.

## When it runs

It runs when the user's message says "land the plane", read only as
the session closing; this skill does the capture, not the landing. Run it before the closing message, so the counts line goes in
that message, the session's last. It does not matter which skills the session loaded, a
dispatch included. If a dispatch chain is still running, file the
pushbacks made so far. A later run covers only the pushbacks made
after the previous run in the session, so nothing is filed twice.
A skill may also load feedback at its own handoff, as story-definition
does; that run counts as a run for this rule.

`/feedback` is the exception: a user who ends a session some other way
writes it to run the same review.

## What counts as an item

- A pushback the user made: they rejected or corrected what a workflow
  skill proposed or did.
- A defect observed in a run, with what it cost: a restart, a stopped
  story, a question that should not have reached the user.

An improvement idea of your own, with no observed cost, is not an item
and is not filed. Agreement is not a pushback: an approval of what
the skill proposed ("Looks right, continue") files nothing. A session with no items files nothing.

The skill an item concerns is the workflow skill whose rule or
behaviour the pushback is about, not merely one that was loaded: when
several are loaded, a correction of how a brief was sliced belongs to
the skill that sliced it. Name it without the plugin prefix:
`story-definition`, not `workflow:story-definition`.

## Where it goes

The target is the repo in `FEEDBACK_REPO` when it is set, else
`$HOME/workspace/skills--private`. Reach it with `bd -C`, from
wherever the session runs:

```bash
bd -C "${FEEDBACK_REPO:-$HOME/workspace/skills--private}" <args>
```

The real target lies outside the session's working directory, so
those calls are made with `dangerouslyDisableSandbox: true` from the
first attempt. A call the sandbox refuses is not a failed call: rerun
it that way and do not count it as failed. A target under the session
scratchpad works inside the sandbox.

Before any filing, check that the target holds its own beads
database, because `bd -C` on a subdirectory without one silently uses
a parent's:

```bash
test -d "${FEEDBACK_REPO:-$HOME/workspace/skills--private}/.beads"
```

If the test fails, treat the target as unreachable: every concept is
not filed, no `bd` call writes to it, and the count query is not run,
so the open count is unavailable.

## When a call fails

A `bd -C` call that exits non-zero is treated the same whatever the
cause (no such directory, a directory with no beads database, anything
else). It is not retried. Do not look for another target. What it
leaves unfiled depends on the call:

- The open-bead list failed: every concept for that skill, which the
  list served, is not filed.
- A create or a comment failed: the one concept it served is not
  filed.
- The count query failed: no concept is affected. Only the open count
  changes, and `<k>` stays as it was.

The count query still runs after other `bd -C` calls failed. "Open
count unavailable" rests only on the count query's own result (or on
the target having no `.beads`, where it is not run), never on another
call's failure.

## Filing

First group the session's items into concepts: items that one rule
would settle belong to one concept, however often or in whatever words
the user made them. Items that need different rules are different
concepts, even when they came from one message or one step. Ask of a
pair: "can one check, worded as a title (what to do, where it
applies), answer both?" The check must flag only the defect each
pushback names. If it fits one pushback only by naming the other's
defect, or needs "and" or "or" to cover both, the pair is two
concepts: "Name each test for its situation" and "Assert one
comparison per test" are two, though "write clear tests" would cover
both: it would also flag defects neither names. Two rejections of the
same defect are one.

Then, once per run, after grouping and before filing, list the open
feedback beads of each skill the run has concepts for, with their
descriptions:

```bash
bd -C "${FEEDBACK_REPO:-$HOME/workspace/skills--private}" list \
  --status open --label feedback --label area:<skill-name> --limit 0 --json
```

`--status open` keeps a closed bead from absorbing a repeat. `bd
search` matches titles only, so judge each concept against the listed
titles and descriptions: if one bead's rule would settle the concept,
add the concept's Situation block to it as a comment instead of
creating a bead, one comment per pushback, and file nothing for that
concept. The same test as for grouping decides: can that bead's title
answer the concept, flagging only the defect the concept's pushbacks name? A
concept with no such bead is filed as below. Pass the comment through a
file as well, written with the Write tool to the session scratchpad:

```bash
bd -C "${FEEDBACK_REPO:-$HOME/workspace/skills--private}" comments add <bead-id> \
  -f <scratchpad file holding the Situation block>
```

File one open task bead per concept without a match, labeled `feedback` and
`area:<skill-name>`, with no other label. Its title is one sentence
saying what to do and where it applies, so it can be followed without
reading the description ("Name each test for its situation in a
unit test file"). Title the concept by the rule the
pushbacks share, not by the first pushback's wording or example.

The description holds these lines, in this order, with one Situation
block for each pushback in the concept:

```
Skill: <skill-name>
Rule guess: <one line: your guess at the rule, stated so that it applies beyond this feature>
Why: <the reasons the user gave, and the edge cases the situations show>
Situation:
  Step: <the phase, section or checklist item it arose in>
  Proposed: <what the skill proposed or did, quoting a named item as worded>
  User said: "<the user's words, verbatim>"
```

Write the description to a file in the session scratchpad with the
Write tool, one file per bead, and pass it as a file, so the user's
words never pass through the shell: a line in them that matched a
heredoc terminator would end it early and run the rest as shell. Only
the title, which you wrote, goes on the command line:

```bash
bd -C "${FEEDBACK_REPO:-$HOME/workspace/skills--private}" create \
  "$(cat <<'__BD_INPUT__'
<title>
__BD_INPUT__
)" \
  --type task --labels 'feedback,area:<skill-name>' \
  --body-file <scratchpad file holding the description>
```

## Ending the run

Every run puts a counts line in the message that reports it: the
closing message when "land the plane" ran it, or the message a skill
that loaded feedback names, even when nothing was filed. Write one line for each workflow
skill, other than feedback itself, that the run filed for or that was
loaded in the session. A skill
that was loaded and had no pushback still gets its line.

```
Feedback: <n> filed this session, <m> open for <skill-name>.
```

`<n>` is the number of beads in the target you created plus the
number you commented on in this session, for that skill only. `<m>` is the number of open
beads labeled `feedback` and `area:<skill-name>` in the target (the
length of the list below), counted
after the run has filed, so it includes what the run just created.
Read it from the target; do not work it out from what you remember:

```bash
bd -C "${FEEDBACK_REPO:-$HOME/workspace/skills--private}" list \
  --label feedback --label area:<skill-name> --status open --limit 0 --json
```

When a concept is not filed (see "When a call fails"), the line gains
`<k> not filed`, the number of such concepts for that skill:

```
Feedback: <n> filed this session, <k> not filed, <m> open for <skill-name>.
```

When the count query itself fails, or is not run because the target has no `.beads`, `<m> open` becomes `open count
unavailable`, with or without `<k> not filed`:

```
Feedback: <n> filed this session, <k> not filed, open count unavailable for <skill-name>.
Feedback: <n> filed this session, open count unavailable for <skill-name>.
```

The same message prints each concept that is not filed in full: its
title, then the description lines (`Skill:`, `Rule guess:`, `Why:`,
`Situation:` and its block) with the user's words verbatim, so the
author keeps what the target did not take.

When the session loaded no workflow skill other than feedback, the line is
`Feedback: 0 filed this session.` and nothing is read from the target.
