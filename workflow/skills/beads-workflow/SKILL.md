---
name: beads-workflow
description: 'How to file, link, postpone, update and close beads: relationship types, field selection, reasoning capture. Load before creating, linking, postponing, replacing or closing a bead or changing its fields, before recommending a new bead in a report or an ask, or when implementation findings should be logged as bead comments. Not for reading, searching or claiming.'
---

# Beads Workflow

Beads are the memory layer behind the code. When someone later asks "why
is this code like this?", the bead graph should answer: where it came
from, what was tried, what failed, and why this approach won over the
alternatives.

## Before Every Bead Operation

Run the checks for what you're about to do:

### Creating a bead (`bd create`)

Before filing a bead, or recommending one in a report or an ask, for
something you hit during the work (a planned story, epic or decision is
not this), drop an idea with no observed cost: neither file nor
recommend it. For the rest, ask: will this come back after this session?

- No, as for any one-off: fix it now when the fix is quick and inside
  the work's scope, otherwise name it in one line in the handoff or your
  return. File nothing.
- Yes, unfinished work of the bead you worked on, which a later session
  must do: file an ordinary bead.
- Yes, a cost: file a feedback item (labels `feedback` and `triage`,
  holding what was seen and a suggested fix), without asking, when a
  text caused it and will cause it again, a test or tool failed with no
  change that explains it (even if a rerun passed), or the human
  corrected something a rule should settle.

Then run the checks below.

1. **Link**: tie it to why it exists and to what it waits on, one link
   for each, with types from the
   [relationship table](#relationship-type-reference). When one bead is
   both, use `blocked-by` alone: bd refuses two types between the same
   beads. A standalone thought stays unlinked.

2. **Fields**: put each piece in its field
   ([Which field](#which-field)).

3. **Pattern**: a user iterating on boundaries, trade-offs or approach
   in chat needs a design bead, not just conversation
   ([Design Bead Pattern](#the-design-bead-pattern)).

### Claiming a bead

`bd update <id> --claim`, or the project's own claim command when its
CLAUDE.md or your brief names one, since that may also print what the
work rests on. Other update flags combine with `bd update --claim`
(`--claim --design "..."`).

### While working on a bead

Record what happens as it happens, not at close, using
`bd comments add <id> "..."`.

**Record when:**

- An approach was tried and failed
- A surprising finding changed your understanding
- A pivot happened (were doing X, now doing Y)
- A theory was tested, regardless of whether it was confirmed or refuted
- An external constraint was discovered that shaped a decision

**What makes a useful entry:**

An entry — comment or note — must change what the bead already tells a
reader. "I finally read the existing information correctly" is not a
change: log the corrected fact alone, not your correction of yourself.

Bad: "Tried approach X, didn't work"

Bad: "To clarify, X means A, not B" — when the bead already said A and
only you read it as B

Good: "Tried X to test Y. Failed because Z — rules out Y as stated, not
the broader hypothesis; W would still test it"

Reasoning earns its place when it *is* the new information: a theory
tested against something outside the session, a branch eliminated, a
constraint discovered. Cut it when it is only the path you took to
something the bead could already have told you: theories dropped
in-session with nothing tested, recap of earlier comments, why a
now-refuted idea once looked reasonable. A refutation is one line — what
is false, and what killed it.

### Postponing a bead

Set what brings it back in bd, never only in a note: bd does not act on
text.

- **Another bead in this repo** →
  `bd dep add <id> --blocked-by <blocker>`
- **A date** → `bd defer <id> --until=<date>`
- **Something bd cannot see** (another repo, a release, an install, the
  user's second look) → create a bead for that step and block `<id>` on
  it. If the step must wait too, postpone it the same way. Never block
  on another repo's bead ID: bd counts it as resolved.
- **Nothing, just "not now"** → `bd defer <id> --reason "<why>"`, the
  only defer without a date

A bead you block never returns while it is claimed or deferred without a
date: run `bd update <id> --status open --assignee ""` or
`bd undefer <id>`.

### Which field

| Field       | Holds                                                                                                                                                                           | Command                      |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------- |
| description | What we're trying to do and why. A story's notes for its implementer go at the end.                                                                                             | `--description "..."`        |
| design      | How we're building it: approach, architecture, trade-offs. A story's constraints go here: requirements neither a test nor a thing to observe proves, so a reviewer checks them. | `--design "..."`             |
| acceptance  | How we'll judge the result: success criteria, or an experiment's protocol even when it reads like a plan.                                                                       | `--acceptance "..."`         |
| notes       | What we learned, looking back: implementation decisions, the conclusion from several experiments.                                                                               | `bd note <id> "..."`         |
| comment     | What just happened, such as one experiment: what was tried and why. Append-only.                                                                                                | `bd comments add <id> "..."` |

The first three are flags of `bd create` and `bd update <id>`. For
implementation stories the story-definition skill owns what goes in
them; acceptance is scenarios or a checklist, written so an agent needs
no questions. Scenarios go inside one fenced ```` ```gherkin ```` block
(Background, scenarios, Examples tables), because `bd show` drops the
indentation of plain lines; checklist items and the black-box line stay
outside it. Pass a field holding backticks through a quoted heredoc,
with the terminator on its own line:

```
bd create "<title>" --acceptance "$(cat <<'EOF'
<the acceptance>
EOF
)"
```

### Closing a bead (`bd close`)

Closed reads as done, so any change for it must at least be committed. A
bead your brief or the project keeps open until landed or tried stays
open.

1. **Retrospective check**: Last chance to record what only lives in
   conversation. Move it to its field:

   - How the work went (what was tried, what surprised us, why we ended
     up here) and what we learned → distill into `bd note <id> "..."`
   - The approach evolved → update `--design` with what was built, not
     just planned
   - Success criteria were discussed or refined → `--acceptance`

2. **Ripple check**: Did this work affect other beads?

   - Did this work spawn follow-up tasks that will outlive the session,
     or reveal other problems that pass the check at the top of Creating
     a bead? → Create them with `--deps caused-by:<closing-bead-id>` or
     `--deps discovered-from:<closing-bead-id>`, respectively
   - Did this change assumptions or scope on existing beads? → Update
     their description, design, or acceptance to match
   - Is a different approach replacing this bead? →
     `bd supersede <id> --with <new-id>`
   - Is it a duplicate? → `bd duplicate <id> --of <original-id>`

3. **If this is a design bead closing**: Ship the agreed design to the
   parent epic's `--design` field.

______________________________________________________________________

## Relationship Type Reference

Pick the most specific type that fits, "related" only when nothing else
applies.

| Situation                                                    | Type            | How                                                                     |
| ------------------------------------------------------------ | --------------- | ----------------------------------------------------------------------- |
| B can't start until A is done                                | blocks          | `bd dep add B --blocked-by A`, or `--deps blocked-by:A` when creating B |
| Filing a task under an epic                                  | parent-child    | `bd create --parent <epic>`                                             |
| A was created because of B                                   | caused-by       | `--deps caused-by:<id>`                                                 |
| Working on B revealed A, not merely the same session         | discovered-from | `--deps discovered-from:<id>`                                           |
| A replaces B                                                 | supersedes      | `bd supersede B --with A`                                               |
| A is a duplicate of B                                        | duplicates      | `bd duplicate A --of B`                                                 |
| A tests/validates B                                          | validates       | `bd dep add A B --type validates`                                       |
| A and B are loosely connected (one-directional)              | related         | `bd dep add A B --type related`                                         |
| A and B should link to each other (bidirectional "see also") | relates-to      | `bd dep relate A B`                                                     |

Not `--deps blocks:<id>`: that reverses the edge, so the new bead blocks
`<id>`.

### Finding a bead you must search for

When the user or your brief names a bead you must search for ("the epic
for X"), show each match's ID, title and a one-line summary and ask
whether it is the one, even when only one matches. For epics:

```bash
bd list --type=epic
```

______________________________________________________________________

## The Design Bead Pattern

Use this for non-trivial design with the user before implementation:
iterating on domain boundaries, debating trade-offs, choosing an
approach. The signal: future implementers will need to understand the
decisions, and the reasoning matters as much as the outcome.

### The lifecycle

1. **Epic** describes the outcome (what and why)
2. **Design bead** (child of the epic) is where the design conversation
   happens — domain map (why these boundaries), key decisions with the
   tenets that drove them, naming rationale, development approach. Ask
   questions derived from the tenets and converge with the user — don't
   present a finished design for approval.
3. When design is agreed, the design bead **closes** and the agreed
   design ships to the **epic's `--design` field**. The design bead
   preserves the process (alternatives considered, why this approach
   won); the epic holds the result.
4. A sequencing conversation may follow, producing a breakdown bead
   (e.g., "break into TDD deliverables"), which creates the
   implementation beads with acceptance criteria. Load the
   story-definition skill for this step: it runs goal, verification,
   walking skeleton, slices, and hands back stories that map onto
   `--description`, `--acceptance`, `--design` (constraints),
   `--parent`, and `blocks` (a story that waits on another is created
   with `--deps blocked-by:<that-story-id>`). Implementation beads are
   children of the epic, not dependents of the design bead — the epic
   link is the one-hop path back to the design rationale.

### In practice

- Capture design rationale from the conversation on the design bead —
  don't let it live only in chat
- When an implementing agent hits an edge case its bead doesn't cover,
  read the epic's `design` field, then the design bead for the rationale
  and alternatives — and reason from those tenets, not convention.
  Closed beads stay readable.

______________________________________________________________________

## Autonomy Rules

Add a link or fill a field without asking when the conversation or your
brief settles it, and pick the type yourself. Ask only when the target
bead is uncertain: several could fit, with `<bead-id>: <title>` options,
or you had to search for it. If you cannot ask, stop before creating,
linking or changing any bead that depends on the answer, and name the
candidates and what you held back in your return.

______________________________________________________________________

## Install / Update (`/beads-workflow install`)

When the user runs `/beads-workflow install` or
`/beads-workflow update`, manage the CLAUDE.md section for the current
project:

1. Find the project's CLAUDE.md (in the working directory root)
2. Look for a `## BEADS WORKFLOW` heading — or the legacy
   `## BEADS PROVENANCE` heading from before the skill was renamed
3. **If found**: replace everything from the heading up to (but not
   including) the next same-or-higher-level heading (`## ` or `# `) with
   the section text below
4. **If not found**: insert the section near other workflow/process
   sections, or at the end of the behavioral instructions. Use judgment
   based on the document structure.
5. Confirm what was done: "Installed beads-workflow in CLAUDE.md" or
   "Updated beads-workflow in CLAUDE.md"

### The section to install

```markdown
## BEADS WORKFLOW

Load the /beads-workflow skill before any `bd` command, when a bead ID appears in conversation, or when implementation work produces findings worth logging. The skill has checklists for creating, claiming, postponing, updating, and closing beads — follow them. Every entry must change what the bead already tells a reader: what was tried, what failed, what is now known false. Reasoning that never left the session is noise.
```
