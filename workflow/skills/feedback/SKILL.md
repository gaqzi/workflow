---
name: feedback
description: "Records the session's pushbacks against the workflow skill they concern, as beads in the skills repo (bjornstack's repo for a bjornstack: skill), so a correction outlives the session. A correction that belongs to the project at hand is kept in the project instead. Trigger when the user's message says \"land the plane\", read only as the session closing, whichever skills the session loaded, or when a skill loads feedback at its own handoff; that run counts as a run for the rule that a later run covers only what came after the previous one. /feedback is the exception: the user writes it for a session that closes no other way. Capture runs once per trigger, without confirmation except for a generic item that is hard to act on later. A point no text covers, or covers only partly, is filed in the project's own beads, labeled feedback:uncovered, never sent to the skills repo. Also load it when the user asks to review the feedback, distill feedback or triage feedback: it reads every open bead labelled feedback and triage, groups them, and puts each preference that came up three times to the user as a candidate rule, and for a named skill or layer proposes pruning candidates, writing only closes the user approves."
---

# Feedback

Your job is to keep a correction the user made from being lost when the
session ends. Review the session once per run, file each concept, and do
not ask the user to confirm them, except for the case in "Feedback that
leaves the project": confirming slows closing the session, and deciding
what to keep happens in a later pass over the filed items, which wants
every raw example with its full nuance. A point no text covers is filed
too, in the project, so a preference the rules do not express yet can be
found; "Reviewing feedback" is that later pass over them.

## When it runs

It runs when the user's message says "land the plane", read only as the
session closing; this skill does the capture, not the landing. Run it
before the closing message, so the counts line goes in that message, the
session's last. It runs whichever skills were loaded, a dispatch
included. If a dispatch chain is still running, file the pushbacks made
so far. A later run covers only the pushbacks made after the previous
run in the session. A skill may also load feedback at its own handoff,
as story-definition does; that run counts as a run for this rule.

The review runs only when the user asks for it (see "Reviewing
feedback"). It is not a capture run and prints no counts line.

`/feedback` is the exception: a user who ends a session some other way
writes it to run the same review.

## What counts as an item

- A pushback the user made: they rejected or corrected what a workflow
  skill, or you, proposed or did.
- A defect observed in a run, with what it cost: a restart, a stopped
  story, a question that should not have reached the user.
- An explicit agreement with a suggestion no text covers: you put a
  choice or suggestion of your own to the user that no text settled (see
  "Whose item it is"), and the user accepted that suggestion in words
  that pick or name it ("Go with B", "Yes, call it that"). It is always
  an uncovered item, with `Covers: none`.
- An approval the user changed or added to: you asked a question and the
  user said yes with a change or an addition ("Yes, but tag the commit
  with the bead id"). It is filed like a pushback, sorted by "Whose item
  it is", with the user's words as `User said:` and the reason they
  gave, if any, in `Why:`.

An improvement idea of your own, with no observed cost, is not an item
and is not filed. A plain approval files nothing, whether of what a text
covers or of a go-ahead that names no suggestion ("Looks right,
continue"). A session with no items files nothing.

The skill an item concerns is the workflow skill whose rule or text the
pushback is about, not merely one that was loaded: when several are
loaded, a correction of how a brief was sliced belongs to the skill
whose text covers how it was sliced. Name it without the plugin prefix:
`story-definition`, not `bjornstack:story-definition`. A skill loaded,
or an agent spawned, as `bjornstack:<name>` counts as a workflow skill
everywhere in this skill, named the same way; only its target differs
("Where it goes").

## Whose item it is

Feedback about a workflow skill goes to the target, below. Everything
else the user corrected belongs to the project at hand, the git repo the
session runs in, and never goes to the target.

Sort a pushback by which text covers the point the user corrected, as
that text stood when the step ran (a rule added after the correction
does not count). A text covers the point when it states a rule or
default for that point itself, not merely for the activity the point
arose in: a project process that defines a review covers who reviews,
not which skills a brief names, unless it says so. A text covers it
partly when its rule settles part of what the user corrected and leaves
the rest open. It is the skill's when a workflow skill's rule or default
covers that point, whether the agent followed the rule or broke it. It
is the project's when the project's instructions cover it (its
CLAUDE.md, or a process document that file points to). When both cover
it, it is the project's: the project's instructions override a skill's.
A workflow skill that CLAUDE.md names is still the skill's text, not a
project document. It is uncovered when no text covers it, or texts cover
it only partly; an uncovered item belongs to the project too, and goes
to "Recording an uncovered item". Ask which text covers the point, not
which text could gain a rule: stated broadly enough, any correction
seems to hold in every project, and that does not make it the skill's.

Never sort from memory: open each text that could cover the point, files
it points to included: the project's instructions, each such skill (base
directory, else installed plugin) and agent's file (its plugin's
`agents/`).

Keep the answer as the item's `Covers:` value: the text that covers the
point, named as a tenet (`tenet 5`), a decision by its id (`wf-gck`), a
skill section (`story-definition: Skeleton phase`) or a section of the
project's instructions (`CLAUDE.md: BRANCHES`); `partly <that text>`
when it covers the point only partly; `none` when no text covers it.

One session usually has several kinds; sort each pushback, then group
and file the skill's, as below, and the uncovered ones, as "Recording an
uncovered item" says. Project and uncovered items are not counted in
`<n>`. When the project shares the target's beads database (the
`project_id` check below), a project item never goes to a bead: it goes
to the project's place for decisions. An uncovered item is the
exception: it goes to the project's beads, there as anywhere.

## Feedback that leaves the project

Before filing, read `project_id` from the session project's
`.beads/metadata.json` and from the target's. Unless both read and are
equal, treat the session's project as not the target, and what goes to
the target names nothing that identifies the project or its owner: not
the bead's title, nor any line of its description (`Rule guess:`,
`Why:`, `Covers:`, `Step:`, `Proposed:`, `User said:`), nor a comment. A
project, client or company name, an internal service, a code identifier
that names any of these, a ticket ID, an internal path or URL, and a
person are each replaced by a generic description of what it is ("the
project", "an internal export service", "a client", "a ticket"). A
public product, a technology and an ordinary business term (Stripe, PDF,
Sidekiq, invoice, tenant) stay as written, and so does every word that
carries nothing identifying: `User said:` is the user's words with only
the identifying ones replaced. When both read and are equal, the project
is the target or a worktree of it, so nothing is replaced and the item
is filed verbatim; a value that cannot be read on either side leaves the
item generic. Project items (see "Recording a project item") and
uncovered items are the user's words verbatim and never made generic.

A new bead filed in the target while the session's project is not the
target, by the check above, also gets the literal label
`source:external`: it names no project, and only marks the bead as filed
from outside, so those beads can be reviewed together. A bead filed
while the project is the target gets no source label.

Before filing a generic item, check that it reads clearly on its own to
someone who has never seen the project. One you judge hard to act on
later, because its point rests on what you replaced, is not filed yet.
Show it in the run's last message, with the user's exact words, the
generic version, and why the generic version may not be clear later, and
ask the user to approve or edit it. Show the user's exact words nowhere
else: they go to no bead. The unit shown is the whole concept. A shown
concept is filed, generic and as the user approved or edited it, only
after the user's reply, through the steps of "Filing"; a decline, or no
reply, files nothing. It counts under `<k> not filed` in the counts line
until the user answers. This is the one confirmation the skill asks for
a skill's item. The user's reply to a shown item is handled where it
arrives, starts no new capture run and prints no counts line.

## The question's category

Every Situation block has a `Category:` line directly after `Step:`. It
names the kind of decision the user's words were about (the question you
asked or, when you asked none, what you proposed or did), as one of
these values:

- `commit-land`: commit, land, merge or push
- `scope`: what is in or out of the work
- `freeze-text`: wording to be frozen
- `technical`: how to build or fix it
- `process`: how the work is run
- `undefined-behaviour`: behaviour no text defines
- `taste-wording`: taste, wording or naming
- `cost`: a cost gate
- `other`: anything else; intent, why, acceptance and readiness
  questions fall here
- `none`: no words of the user's are behind the item (a defect observed
  in a run)

Pick the nearest value; never invent another.

A new bead gets the label `asked:<category>` of its first Situation
block, placed after any `area:` label. `none` gets no `asked:` label. A
Situation block added as a comment to an open bead changes none of its
labels.

## The Plugins line

`Plugins:` lists `workflow <version>`, then `bjornstack <version>`,
comma-separated, and no other plugin, whose name could identify the
project. Read them in `~/.claude/plugins/installed_plugins.json`: the
key under `plugins` whose part before `@` is that name, and the version
of the first install in its list. Leave out a missing one. When the file
cannot be read or has neither, write `Plugins: unknown`. Both names stay
as written in a generic item. A comment added to an open bead starts
with its own `Plugins:` line, above the Situation block.

## Recording an uncovered item

An uncovered item goes to the project's beads when the project has a
`.beads` directory at its top level (`git rev-parse --show-toplevel`),
whatever its `CLAUDE.md` says about decisions, and with no question.
Without one, it is recorded as a project item, below: a decisions-file
entry is the user's words only. It goes to the target only when the
project is the target. Never move an item to another repo: the user
moves items by hand when reviewing them.

Group the run's uncovered items into concepts with the test in "Filing",
and file one open task bead per concept, as "Recording a project item"
files one in the project's beads (plain `bd` in the project directory,
the description through a scratchpad file). Label it `feedback`,
`feedback:uncovered` and `triage`, plus `area:<skill-name>` when its
`Skill:` line names a skill that is an exact key under `areas` in the
project's `.beads/workflow-project-areas.json` and matches
`^[a-z0-9-]+$`, plus `asked:<category>` unless it is `none` (see "The
question's category"), and nothing else; never guess another area. There
is no match check against open beads: a repeat in a later session is a
new bead, and "Reviewing feedback" counts it. The description holds
these lines, in this order, with one Situation block per item:

```
Skill: <skill-name, or none when the point arose in no workflow skill's step>
Plugins: workflow <version>, bjornstack <version>
Rule guess: <one line: your guess at the rule the user's words express>
Why: <the reasons the user gave>
Covers: <none, or partly <the text that covers part of it>>
Tier guess: <how-to-build | engineering | project>
Situation:
  Step: <the phase, section or checklist item it arose in>
  Category: <commit-land | scope | freeze-text | technical | process | undefined-behaviour | taste-wording | cost | other | none>
  Proposed: <what was proposed or done, quoting a named item as worded>
  User said: "<the user's words, verbatim>"
```

The tier is where the rule would live. `how-to-build` is a rule about
the process of building with agents (planning, briefs, reviews, commits,
feedback), shipped with the workflow plugin. `engineering` is a rule
about how code is shaped in any project (naming, structure, tests,
errors). `project` is a rule about what this one project is about, kept
in its `CLAUDE.md` or decisions.

```bash
bd create "$(cat <<'__BD_INPUT__'
<title>
__BD_INPUT__
)" \
  --type task --labels '<labels>' \
  --body-file <scratchpad file holding the description>
```

`<labels>` is the comma-joined labels listed above, in this order:
`feedback`, `feedback:uncovered`, `triage`, then `area:<skill-name>`
when it applies, then `asked:<category>` unless it is `none`.

This create is a call to the project's beads, not to the target, even
when the project is the target, so "When a call fails" does not apply to
it. One that exits non-zero is not retried and leaves its concept
unfiled: the run's last message prints it in full, as "Ending the run"
prints an unfiled concept, and it counts in neither `<p>` nor `<k>`.

## Recording a project item

The project's own convention comes first. Read the project's `CLAUDE.md`
for a statement of where its decisions go. When it names a file inside
the project's working tree, append the user's words, verbatim, as a new
list item at the end of that file (create the file if it does not exist
yet), and ask nothing. Write nowhere else. The file's resolved path
(`realpath`, of its directory when the file does not exist yet) must lie
under `git rev-parse --show-toplevel`, and the file must not be a
symlink. A place the `CLAUDE.md` names that is not such a file (decision
beads, a wiki, a path outside the working tree, a symlink, a path that
resolves outside it) counts as no place stated.

When the project states no such place, record nothing and ask the user,
in the run's last message, how to record the user's words in the
project. One question covers all the project items of the run; quote
every one of them. Suggest project-setup, and mark it as the preferred
option when the project has a `.beads` directory. When it has one, read
`project_id` from the project's `.beads/metadata.json` and from the
target's. Only when both read and differ, also offer keeping the items
in the project's beads, and when the project has
`.beads/workflow-project-areas.json`, ask in the same question which of
that file's areas each item belongs to. When they are equal, or either
cannot be read, offer neither: the project is the target or a worktree
of it, a different path on the same database, so compare `project_id`,
never paths or `bd where`. Suggest the other common option with this
line, exactly:

```
- DESIGN.md at the project root, the other common option.
```

That question is the only one this skill asks for a project item. It
changes nothing in the project, the target or any other file. If the
user then picks that file, append their words there as a new list item.
If they pick project-setup, the reply holds `/project-setup install`
and, as a block to copy, each item's words verbatim with the step to
record them once setup is done; record nothing now. If they decline,
record nothing and keep the item nowhere: no file, no bead, no note. If
they pick the project's beads, file each item there as below. The reply
to this question is handled as the reply to a shown item is (see
"Feedback that leaves the project").

A project item kept in the project's beads is one open task bead, filed
with plain `bd` run in the project directory, not through `target-bd`:
not run from the target's directory, and never in the target's database.
Label it `feedback`, plus `area:<area>` with the area the user named
when the project has `.beads/workflow-project-areas.json` and the area
is an exact key under `areas` in that file and matches `^[a-z0-9-]+$`;
any other area is not used. Add `asked:<category>` unless it is `none`
(see "The question's category"), after the area label when there is one.
Add `triage` always: the bead is a new item with no acceptance the user
has settled, and `triage` says so. No other label. Never label a project
item `area:<skill-name>`: the project's areas are its own, and the
skill's name goes in the description only. The title is the rule, as one
sentence. The description holds these lines, in this order:

```
Skill: <skill-name>
Plugins: workflow <version>, bjornstack <version>
Rule guess: <one line: your guess at the rule, as it holds in this project>
Why: <the reasons the user gave>
Project-specific: yes
Covers: <the project's text that covers the point>
Situation:
  Step: <the phase, section or checklist item it arose in>
  Category: <commit-land | scope | freeze-text | technical | process | undefined-behaviour | taste-wording | cost | other | none>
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
  --type task --labels '<labels>' \
  --body-file <scratchpad file holding the description>
```

`<labels>` is the comma-joined labels listed above, in this order:
`feedback`, `area:<area>` when it applies, `asked:<category>` unless it
is `none`, `triage`.

## Where it goes

Each skill's items have one target, by the name the skill was loaded, or
the agent spawned, under:

- Named `bjornstack:<name>`, a bjornstack skill or agent: the target is
  the repo in `BJORNSTACK_FEEDBACK_REPO` when it is set, else
  `$HOME/workspace/bjornstack`. In "Filing" and "Ending the run", a bead
  there takes the label `area:plugin` in place of `area:<skill-name>`,
  in the create, the match list and the count query alike. That label is
  shared by every bjornstack skill, so of the beads those lists return,
  only those whose `Skill:` line names the skill and that have no
  `Project-specific: yes` line are that skill's: they are the ones
  matched and counted.
- Any other: the target is the repo in `FEEDBACK_REPO` when it is set,
  else `$HOME/workspace/workflow`.

"The target" below is the target of the skill at hand; the checks, the
privacy rules and `source:external` apply to each target on its own, and
a run with items for both handles each target apart. Run every `bd` call
to a target through the wrapper script `target-bd`, never `bd -C`. For a
bjornstack target, every `target-bd` command in this skill is run with
`FEEDBACK_REPO` set to that target on the call, as in the second command
below. `<base-dir>` in the commands below stands for the skill's base
directory, given when the skill loads and written in single quotes, with
any `'` in it written as `'\''`. Never use the bare relative path
`scripts/target-bd`: the session runs in the project, which may hold a
script of that name or none:

```bash
'<base-dir>/scripts/target-bd' <bd args...>
FEEDBACK_REPO="${BJORNSTACK_FEEDBACK_REPO:-$HOME/workspace/bjornstack}" '<base-dir>/scripts/target-bd' <bd args...>
```

The wrapper runs bd in the target's directory with every identity and
database-redirect variable cleared, so the bead lands in the target's
own database, stamped from the git config that directory resolves, never
from the session's or the project's identity.

The real target lies outside the session's working directory, so those
calls are made with `dangerouslyDisableSandbox: true` from the first
attempt. A call the sandbox refuses is not a failed call: rerun it that
way and do not count it as failed. A target under the session scratchpad
works inside the sandbox.

Before any filing, check that the target holds its own beads database,
because `bd` in a subdirectory without one silently walks up to a
parent's database:

```bash
test -d "${FEEDBACK_REPO:-$HOME/workspace/workflow}/.beads"
test -d "${BJORNSTACK_FEEDBACK_REPO:-$HOME/workspace/bjornstack}/.beads"
```

The first is for a workflow skill's target, the second for a bjornstack
skill's; run the one for each target the run reads or files to.

If the test fails, treat the target as unreachable: every concept bound
for it is not filed, no `bd` call writes to it, and the count query is
not run, so the open count is unavailable.

## When a call fails

A `bd` call to the target that exits non-zero is treated the same
whatever the cause. It is not retried. Do not look for another target.
What it leaves unfiled depends on the call:

- The open-bead list failed: every concept for that skill is not filed.
- A create or a comment failed: the one concept it served is not filed.
- The count query failed: no concept is affected. Only the open count
  changes, and `<k>` stays as it was.

The count query still runs after other calls to the target failed, and
only its own failure, or a target with no `.beads`, makes the open count
unavailable.

## Filing

First group the session's items into concepts: items that one rule would
settle belong to one concept, in whatever words the user made them.
Items that need different rules are different concepts, even when they
came from one message or one step. Ask of a pair: "can one check, worded
as a title (what to do, where it applies), answer both?" The check must
flag only the defect each pushback names. If it fits one pushback only
by naming the other's defect, or needs "and" or "or" to cover both, the
pair is two concepts: "Name each test for its situation" and "Assert one
comparison per test" are two, though "write clear tests" would cover
both: it would also flag defects neither names. Two rejections of the
same defect are one.

Then, once per run, after grouping, list the open feedback beads of each
skill the run has concepts for, with their descriptions:

```bash
'<base-dir>/scripts/target-bd' list \
  --status open --label feedback --label area:<skill-name> \
  --exclude-label feedback:uncovered --limit 0 --json
```

`--status open` keeps a closed bead from absorbing a repeat, and
`--exclude-label feedback:uncovered` keeps an uncovered bead, which
shares the area label when the project is the target, from absorbing a
skill's concept. `bd search` matches titles only, so judge each concept
against the listed titles and descriptions: if one bead's rule would
settle the concept, add the concept's Situation block to it as a comment
instead of creating a bead, one comment per pushback, and file nothing
for that concept. The same test as for grouping decides: can that bead's
title answer the concept, flagging only the defect the concept's
pushbacks name? A concept with no such bead is filed as below. Pass the
comment through a file as well, written with the Write tool to the
session scratchpad:

```bash
'<base-dir>/scripts/target-bd' comments add <bead-id> \
  -f <scratchpad file holding the Situation block>
```

File one open task bead per concept without a match, labeled `feedback`
and `area:<skill-name>` and `asked:<category>` unless it is `none` (see
"The question's category") and `triage` (a new item has no acceptance
the user has settled), plus `source:external` when the session's project
is not the target (see "Feedback that leaves the project"), with no
other label. A comment added to an open bead changes none of its labels.
The new bead's title is one sentence saying what to do and where it
applies, so it can be followed without reading the description ("Name
each test for its situation in a unit test file"). Title the concept by
the rule the pushbacks share, not by the first pushback's wording or
example.

The description holds these lines, in this order, with one Situation
block for each pushback in the concept:

```
Skill: <skill-name>
Plugins: workflow <version>, bjornstack <version>
Rule guess: <one line: your guess at the rule, stated so that it applies beyond this feature, within the skill>
Why: <the reasons the user gave, and the edge cases the situations show>
Covers: <skill-name>: <the section that covers the point>
Situation:
  Step: <the phase, section or checklist item it arose in>
  Category: <commit-land | scope | freeze-text | technical | process | undefined-behaviour | taste-wording | cost | other | none>
  Proposed: <what the skill proposed or did, quoting a named item as worded>
  User said: "<the user's words, verbatim>"
```

Write the description to a file in the session scratchpad with the Write
tool, one file per bead, and pass it as a file, so the user's words
never pass through the shell: a line in them that matched a heredoc
terminator would end it early and run the rest as shell. Only the title,
which you wrote, goes on the command line:

```bash
'<base-dir>/scripts/target-bd' create \
  "$(cat <<'__BD_INPUT__'
<title>
__BD_INPUT__
)" \
  --type task --labels '<labels>' \
  --body-file <scratchpad file holding the description>
```

`<labels>` is the comma-joined labels listed above, in this order:
`feedback`, `area:<skill-name>`, `asked:<category>` unless it is `none`,
`triage`, then `source:external` when it applies.

## Ending the run

Every capture run puts a counts line in the message that reports it: the
closing message when "land the plane" ran it, or the message a skill
that loaded feedback names, even when nothing was filed. Write one line
for each workflow skill, other than feedback itself, that the run filed
for or that was loaded in the session. A skill that was loaded and had
no pushback still gets its line.

```
Feedback: <n> filed this session, <m> open for <skill-name>.
```

When the run recorded project items, the line gains
`<p> routed to the project` right after the filed count, and only then.
`<p>` is the number of project items the run wrote into the project,
uncovered beads included, counted once for the run, so only the first
counts line printed carries it. An item the run asked about and did not
record is not counted.

```
Feedback: <n> filed this session, <p> routed to the project, <m> open for <skill-name>.
```

`<n>` is the number of beads in the target you created plus the number
you commented on in this session, for that skill only. `<m>` is the
number of open beads labeled `feedback` and `area:<skill-name>`, and not
`feedback:uncovered`, in the target (the length of the list below; for a
bjornstack target, the listed beads that are the skill's, as "Where it
goes" says), counted after the run has filed, so it includes what the
run just created. Read it from the target, not from memory:

```bash
'<base-dir>/scripts/target-bd' list \
  --label feedback --label area:<skill-name> --status open \
  --exclude-label feedback:uncovered --limit 0 --json
```

When a concept is not filed (see "When a call fails") or is shown and
awaits the user's reply (see "Feedback that leaves the project"), the
line gains `<k> not filed`, the number of such concepts for that skill,
after the filed count and after `<p> routed to the project` when that is
present:

```
Feedback: <n> filed this session, <k> not filed, <m> open for <skill-name>.
```

When the count query itself fails, or is not run because the target has
no `.beads`, `<m> open` becomes `open count unavailable`, with or
without `<k> not filed`:

```
Feedback: <n> filed this session, <k> not filed, open count unavailable for <skill-name>.
Feedback: <n> filed this session, open count unavailable for <skill-name>.
```

The same message prints each concept that is not filed because a call
failed, an uncovered one included (verbatim, with no `<k>` count), in
full: its title, then every line of its description, in the template's
order, with the user's words verbatim, so the author keeps what the
target did not take. A shown concept is printed once, in the form of
"Feedback that leaves the project", not again here. A generic concept
not filed because a call failed is printed in its generic form, with
`User said:` as made generic, never the user's exact words.

When the session loaded no workflow skill other than feedback, the line
is `Feedback: 0 filed this session.` and nothing is read from the
target, or `Feedback: 0 filed this session, <p> routed to the project.`
when the run recorded project items.

## Reviewing feedback

The review runs when the user asks to review the feedback, distill
feedback or triage feedback. It writes only a close the user approved:
it files, comments on, relabels, moves or applies nothing; a rule the
user takes is theirs to make.

It reads every open bead labelled `feedback` and `triage`: in both
targets, through `target-bd` as "Where it goes" runs it for each, and in
each repo the user names, else the session's project, with `bd -C`. This
`bd -C`, an exception to decision wf-0hx, serves the review's reads
alone. A repo to read that is not a directory holding its own `.beads`
stops the run before any `bd` call: say which repo and why, and do not
look for another path. Compare `project_id` in each repo's
`.beads/metadata.json`: repos with the same value are read once, through
`target-bd` when one is a target, and a repo whose value cannot be read
is read on its own. Read the open beads and then each one's comments:

```bash
'<base-dir>/scripts/target-bd' list --label feedback --label triage --status open --limit 0 --json
'<base-dir>/scripts/target-bd' comments <bead-id> --json
bd -C '<repo>' list --label feedback --label triage --status open --limit 0 --json
bd -C '<repo>' comments <bead-id> --json
```

A repo outside the session's working directory is read with
`dangerouslyDisableSandbox: true`, as in "Where it goes". A call that
exits non-zero stops the run: say which repo and call failed, and show
no groups, because a count missing a repo undercounts.

Each bead read is one kind: uncovered when labelled
`feedback:uncovered`; a project item when its description has
`Project-specific: yes`; otherwise a skill item.

Before grouping, set aside the beads shipped text covers, as
`<base-dir>/references/covered.md` says, and read each repo's below-bar
findings, grouped and counted with the beads, as
`<base-dir>/references/below-bar.md` says.

Group the beads by the preference they express, with the test in
"Filing" applied to their titles and `Rule guess:` lines: beads one
check would settle, flagging only what each names, are one group, across
repos. A group holds one kind only: skill items group with skill items,
uncovered and project items together. A group's count is its Situation
blocks, in descriptions and comments, plus its findings.

Put each group whose count is three or more to the user as a candidate
rule:

- the rule, worded as a title;
- its tier: the `Tier guess:` its beads carry when they agree, else each
  guess with the number of beads carrying it, and the number with none;
  a skill-item group shows its skill in place of the tier;
- its count, and the beads it rests on, as `<repo> <bead-id>`;
- its categories, as `Categories: <category> <n>, ...`, counting its
  Situation blocks by their `Category:` line; a block with no
  `Category:` line counts as `unrecorded`;
- each Situation's `User said:` line, verbatim.

Then list each group below three that holds a bead in one line: its
rule, its count and its bead ids. When the user names one skill or layer
(a glob), also follow `<base-dir>/references/pruning.md`; with none
named, ask which. Ask which candidates the user takes, and act on none
of them.
