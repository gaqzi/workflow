---
name: feedback
description: "Records the session's pushbacks against the workflow skill they concern, as beads in the skills repo, so a correction outlives the session. A correction that belongs to the project at hand is kept in the project instead. Trigger when the user's message says \"land the plane\", read only as the session closing, whichever skills the session loaded, or when a skill loads feedback at its own handoff; that run counts as a run for the rule that a later run covers only what came after the previous one. /feedback is the exception: the user writes it for a session that closes no other way. Capture runs once per trigger, over the session so far, and files a skill's item without asking for confirmation, except a generic item that is hard to act on later, which is shown and not filed until the user replies."
---

# Feedback

Your job is to keep a correction the user made from being lost when
the session ends. Review the session once per run, file each concept, and
do not ask the user to confirm them, except for the case in "Feedback
that leaves the project": confirming slows closing the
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

The skill an item concerns is the workflow skill whose rule or text
the pushback is about, not merely one that was loaded: when several
are loaded, a correction of how a brief was sliced belongs to the
skill whose text covers how it was sliced. Name it without the plugin
prefix: `story-definition`, not `workflow:story-definition`.

## Whose item it is

Feedback about a workflow skill goes to the target, below. Everything
else the user corrected belongs to the project at hand, the git repo
the session runs in, and never goes to the target.

Sort a pushback by which text covers the point the user corrected, as
that text stood when the step ran (a rule added after the correction
does not count). A text covers the point when it states a rule or
default for that point itself, not merely for the activity the point
arose in: a project process that defines a review covers who reviews,
not which skills a brief names, unless it says so. It is the skill's
when a workflow skill's rule or default covers that point, whether the
agent followed the rule or broke it. It is the project's when the
project's instructions cover it (its CLAUDE.md, or a process document
that file points to), or when no text covers it. When both cover it,
it is the project's: the project's instructions override a skill's. A
workflow skill that CLAUDE.md names is still the skill's text, not a
project document. Ask which text covers the point, not which text
could gain a rule: stated broadly enough, any correction seems to hold
in every project, and that does not make it the skill's.

One session usually has both kinds; sort each pushback, then group and
file only the skill's, as below. Project items are not counted in
`<n>`. When the project shares the target's beads database (the
`project_id` check below), a project item never goes to a bead: it
goes to the project's place for decisions.

## Feedback that leaves the project

Before filing, read `project_id` from the session project's
`.beads/metadata.json` and from the target's. Unless both read and are
equal, treat the session's project as not the target, and what goes to the
target names nothing that identifies the project or its owner: not the
bead's title, nor any line of its description (`Rule guess:`, `Why:`,
`Step:`, `Proposed:`, `User said:`), nor a comment. A project, client
or company name, an internal service, a code identifier that names
any of these, a ticket ID, an internal path or URL, and a person are each
replaced by a generic description of what it is ("the project", "an
internal export service", "a client", "a ticket"). A public product,
a technology and an ordinary business term (Stripe, PDF, Sidekiq,
invoice, tenant) stay as written, and so does every word that carries
nothing identifying: `User said:` is the user's words with only the
identifying ones replaced. When both read and are equal, the project is the target or a
worktree of it, so nothing is replaced and the item is filed verbatim; a
value that cannot be read on either side leaves the item generic. Project
items (see "Recording a project item") are the user's words verbatim and
never made generic.

A new bead filed in the target while the session's project is not the
target, by the check above, also gets the literal label
`source:external`: it names no project, and only marks the bead as
filed from outside, so those beads can be reviewed together. A bead
filed while the project is the target gets no source label.

Before filing a generic item, check that it reads clearly on its own
to someone who has never seen the project. One you judge hard to act
on later, because its point rests on what you replaced, is not filed
yet. Show it in the run's last message, with the user's exact words,
the generic version, and why the generic version may not be clear
later, and ask the user to approve or edit it. Show the user's exact
words nowhere else: they go to no bead. The unit shown is the whole
concept. A shown concept is filed, generic and as the user approved or
edited it, only after the user's reply, through the steps of "Filing"
(the match check, then a bead or a comment); a decline, or no reply,
files nothing. It counts under `<k> not filed` in
the counts line until the user answers. This is the one confirmation
the skill asks for a skill's item. The user's reply to a shown item is
handled where it arrives, starts no new capture run and prints no counts
line.

## Recording a project item

The project's own convention comes first. Read the project's
`CLAUDE.md` for a statement of where its decisions go. When it names a
file inside the project's working tree, append the user's words,
verbatim, as a new list item at the end of that file (create the file
if it does not exist yet), and ask nothing. Write nowhere else. The
file's resolved path (`realpath`, of its directory when the file does
not exist yet) must lie under `git rev-parse --show-toplevel`, and the
file must not be a symlink. A place the `CLAUDE.md` names that is not
such a file (decision beads, a wiki, a path outside the working tree,
a symlink, a path that resolves outside it) counts as no place stated.

When the project states no such place, record nothing and ask the
user, in the run's last message, how to record the user's words in the
project. One question covers all the project items of the run; quote
every one of them. Suggest project-setup, and mark it as the
preferred option when the project has a `.beads` directory. When it
has one, read `project_id` from the project's `.beads/metadata.json`
and from the target's. Only when both read and differ, also offer
keeping the items in the project's beads, and when the project has
`.beads/workflow-project-areas.json`, ask in the same question which
of that file's areas each item belongs to. When they are equal, or
either cannot be read, offer neither: the project is the target or a
worktree of it, a different path on the same database, so compare
`project_id`, never paths or `bd where`. Suggest the other common
option with this line, exactly:

```
- DESIGN.md at the project root, the other common option.
```

That question is the only one this skill asks for a project item. It changes nothing in
the project, the target or any other file. If the user then picks
that file, append their words there as a new list item. If they pick
project-setup, the reply holds `/project-setup install` and, as a
block to copy, each item's words verbatim with the step to record
them once setup is done; record nothing now. If they decline, record nothing and keep the item
nowhere: no file, no bead, no note. If they pick the project's beads,
file each item there as below. The reply to this question is handled as the reply to a shown item
is (see "Feedback that leaves the project").

A project item kept in the project's beads is one open task bead,
filed with plain `bd` run in the project directory, not through
`target-bd`: not run from the target's directory, and never in the
target's database. Label it `feedback`, plus `area:<area>` with the
area the user named when the project has
`.beads/workflow-project-areas.json` and the area is an exact key
under `areas` in that file and matches `^[a-z0-9-]+$`; any other area
is not used. Add `triage` always: the bead is a new item with no
acceptance the user has settled, and `triage` says so. No other label.
Never label it `area:<skill-name>`: the project's areas are its own, and the
skill's name goes in the description only. The title is the rule, as
one sentence. The description holds these lines, in this order:

```
Skill: <skill-name>
Rule guess: <one line: your guess at the rule, as it holds in this project>
Why: <the reasons the user gave>
Project-specific: yes
Situation:
  Step: <the phase, section or checklist item it arose in>
  Proposed: <what the skill proposed or did, quoting a named item as worded>
  User said: "<the user's words, verbatim>"
```

Pass the description as a file, as in Filing: write it with the Write
tool to the session scratchpad. Only the title goes through the shell:

```bash
bd create "$(cat <<'__BD_INPUT__'
<title>
__BD_INPUT__
)" \
  --type task --labels '<feedback,triage, or feedback,area:<area>,triage>' \
  --body-file <scratchpad file holding the description>
```

## Where it goes

The target is the repo in `FEEDBACK_REPO` when it is set, else
`$HOME/workspace/skills--private`. Run every `bd` call to it through the
wrapper script `target-bd`, never `bd -C`. `<base-dir>` in the commands
below stands for the skill's base directory, given when the skill loads
and written in single quotes, with any `'` in it written as `'\''`.
Never use the bare relative path `scripts/target-bd`: the session runs
in the project, which may hold a script of that name or none:

```bash
'<base-dir>/scripts/target-bd' <bd args...>
```

bd stamps owner, created_by and comment author from an actor it
resolves from the environment (BEADS_ACTOR, BD_ACTOR), then the git
identity (GIT_AUTHOR_*, GIT_COMMITTER_*, EMAIL, GIT_CONFIG_*, else the git
config the directory it runs in resolves). BEADS_DIR, BD_* and GIT_DIR
can also point bd at another database. The wrapper runs bd in the
target's directory and clears EMAIL and every variable whose name starts
with GIT_, BEADS_ or BD_ first, so the stamps come from the git config
the target's directory resolves (its local config, else the user's
global one), never from the session's or the project's, and the bead
lands in the target's own database.

The real target lies outside the session's working directory, so
those calls are made with `dangerouslyDisableSandbox: true` from the
first attempt. A call the sandbox refuses is not a failed call: rerun
it that way and do not count it as failed. A target under the session
scratchpad works inside the sandbox.

Before any filing, check that the target holds its own beads
database, because `bd` in a subdirectory without one silently walks up to
a parent's database:

```bash
test -d "${FEEDBACK_REPO:-$HOME/workspace/skills--private}/.beads"
```

If the test fails, treat the target as unreachable: every concept is
not filed, no `bd` call writes to it, and the count query is not run,
so the open count is unavailable.

## When a call fails

A `bd` call to the target that exits non-zero is treated the same whatever the
cause (no such directory, a directory with no beads database, anything
else). It is not retried. Do not look for another target. What it
leaves unfiled depends on the call:

- The open-bead list failed: every concept for that skill, which the
  list served, is not filed.
- A create or a comment failed: the one concept it served is not
  filed.
- The count query failed: no concept is affected. Only the open count
  changes, and `<k>` stays as it was.

The count query still runs after other calls to the target failed. "Open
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
'<base-dir>/scripts/target-bd' list \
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
'<base-dir>/scripts/target-bd' comments add <bead-id> \
  -f <scratchpad file holding the Situation block>
```

File one open task bead per concept without a match, labeled `feedback` and
`area:<skill-name>` and `triage` (a new item has no acceptance the user
has settled), plus `source:external` when the session's project is not
the target (see "Feedback that leaves the project"), with no other
label. A comment added to an open bead changes none of its labels.
The new bead's title is one sentence saying what to do and where it
applies, so it can be followed without reading the description ("Name each test for its situation in a
unit test file"). Title the concept by the rule the
pushbacks share, not by the first pushback's wording or example.

The description holds these lines, in this order, with one Situation
block for each pushback in the concept:

```
Skill: <skill-name>
Rule guess: <one line: your guess at the rule, stated so that it applies beyond this feature, within the skill>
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
'<base-dir>/scripts/target-bd' create \
  "$(cat <<'__BD_INPUT__'
<title>
__BD_INPUT__
)" \
  --type task --labels '<feedback,area:<skill-name>,triage, or feedback,area:<skill-name>,triage,source:external>' \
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

When the run recorded project items, the line gains `<p> routed to
the project` right after the filed count, and only then. `<p>` is the
number of project items the run wrote into the project, counted once
for the run, so only the first counts line printed carries it. An item the run asked
about and did not record is not counted.

```
Feedback: <n> filed this session, <p> routed to the project, <m> open for <skill-name>.
```

`<n>` is the number of beads in the target you created plus the
number you commented on in this session, for that skill only. `<m>` is the number of open
beads labeled `feedback` and `area:<skill-name>` in the target (the
length of the list below), counted
after the run has filed, so it includes what the run just created.
Read it from the target; do not work it out from what you remember:

```bash
'<base-dir>/scripts/target-bd' list \
  --label feedback --label area:<skill-name> --status open --limit 0 --json
```

When a concept is not filed (see "When a call fails") or is shown and
awaits the user's reply (see "Feedback that leaves the project"), the line gains
`<k> not filed`, the number of such concepts for that skill, after the
filed count and after `<p> routed to the project` when that is present:

```
Feedback: <n> filed this session, <k> not filed, <m> open for <skill-name>.
```

When the count query itself fails, or is not run because the target has no `.beads`, `<m> open` becomes `open count
unavailable`, with or without `<k> not filed`:

```
Feedback: <n> filed this session, <k> not filed, open count unavailable for <skill-name>.
Feedback: <n> filed this session, open count unavailable for <skill-name>.
```

The same message prints each concept that is not filed because a call
failed in full: its
title, then the description lines (`Skill:`, `Rule guess:`, `Why:`,
`Situation:` and its block) with the user's words verbatim, so the
author keeps what the target did not take. A shown concept is printed
once, in the form of "Feedback that leaves the project", not again
here. A generic concept not filed because a call failed is printed in its
generic form, with `User said:` as made generic, never the user's exact
words.

When the session loaded no workflow skill other than feedback, the line is
`Feedback: 0 filed this session.` and nothing is read from the target,
or `Feedback: 0 filed this session, <p> routed to the project.` when
the run recorded project items.
