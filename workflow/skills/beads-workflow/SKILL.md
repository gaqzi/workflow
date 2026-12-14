---
name: beads-workflow
description: Checklists for bead operations — creating, claiming, updating, closing — with relationship types, field selection, and reasoning capture. Trigger on any `bd` command, when a bead ID appears, or when implementation findings should be logged as bead comments.
---

# Beads Workflow

Beads are the memory layer behind the code. When someone later asks "why
is this code like this?", the answer should be traceable through the
bead graph — what was tried, what failed, why this approach won, what
alternatives were considered and abandoned. This skill ensures every
bead operation establishes provenance: where things came from, why
decisions were made, and what reasoning led here.

## Before Every Bead Operation

Run through these checks based on what you're about to do:

### Creating a bead (`bd create`)

Before filing a bead for something you hit during the work (a planned
story, epic or decision is not this), ask: will this come back after
this session?

- No: fix it now when the fix is quick and inside the work's scope,
  otherwise name it in one line in the handoff or your return. File
  nothing. A one-off you did not fix is a No: name it in the handoff.
- Yes, unfinished work of the bead you worked on, which a later session
  must do: file an ordinary bead.
- Yes, a cost: file a feedback item (labels `feedback` and `triage`,
  holding what was seen and a suggested fix), without asking, when a
  text caused it and will cause it again, a test or tool failed with no
  change that explains it (even if a rerun passed), or the human
  corrected something a rule should settle.
- An idea with no observed cost is not filed.

Then run the checks below.

1. **Relationship check**: Why does this bead exist?

   - Created as part of an epic → `--parent <epic-id>`
   - Exists because of work on another bead → `--deps caused-by:<id>`
   - Discovered while working on something else →
     `--deps discovered-from:<id>`
   - Can't start until another bead finishes →
     `--deps blocked-by:<blocker-id>`. Not `blocks:<id>`: that reverses
     the edge, so the new bead blocks `<id>`
   - Standalone thought with no obvious connection → leave unlinked,
     that's fine
   - If ambiguous, ask the user — show `<bead-id>: <title>` options

2. **Field check**: Is the information going to the right place?

   - `--description`: **What** we're trying to do and **why** (the
     problem, the goal). For implementation stories, the
     story-definition skill puts the story's notes (reminders and
     pointers for the implementer) at the end of this field.

   - `--design`: **How** we're building it (approach, architecture,
     trade-offs). For implementation stories, this holds the story's
     constraints from the story-definition skill: requirements neither a
     test nor a thing to observe proves, so a reviewer checks them.

   - `--acceptance`: **How we'll know it worked** (success criteria,
     experiment design, evaluation protocol). For implementation
     stories, the story-definition skill owns the format: scenarios or a
     checklist, written so an agent needs no questions. Scenarios go
     inside one fenced ```` ```gherkin ```` block (Background,
     scenarios, Examples tables); checklist items and the black-box line
     stay outside it. `bd show` renders the field as markdown and drops
     the indentation of plain lines; the fence keeps it. A field holding
     backticks is passed through a quoted heredoc, with the terminator
     on its own line:

     ```
     bd create "<title>" --acceptance "$(cat <<'EOF'
     <the acceptance>
     EOF
     )"
     ```

   - `--notes`: **What we learned** doing it (post-hoc insights,
     implementation decisions)

3. **Pattern check**: Is this a design conversation happening in chat?

   - If the user is iterating on boundaries, trade-offs, or approach →
     that needs a design bead, not just conversation (see
     [Design Bead Pattern](#the-design-bead-pattern) below)

### Claiming a bead

Claiming signals "I'm working on this now." It atomically sets you as
assignee and moves the status to in-progress:

```bash
bd update <id> --claim
```

This can be combined with other update flags in the same command (e.g.,
`bd update <id> --claim --design "..."`).

After claiming, suggest renaming the session so it's easy to find later
in the session picker:

```
/rename <bead-id>-<slugified-title>
```

For example: `/rename in-042-auth-middleware-rewrite`. Truncate the slug
to 3-5 words if the title is long. If the user has already named the
session, don't push it.

### While working on a bead

This is where the most valuable breadcrumbs happen. Don't wait until
close to record what happened — capture it as it happens using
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
constraint discovered. Not when it's the path you took to reach
something the bead could already have told you — that path is noise to
everyone but you, and you are not the reader.

Cut: theories raised and dropped in-session with nothing tested; recap
of earlier comments to set up a point; why a now-refuted idea once
looked reasonable. A refutation is one line — what is false, and what
killed it.

### Updating a bead (`bd update`, `bd note`, `bd comments add`)

**Pick the right field.** Ask: what kind of information is this?

| Question                                      | Field       | Command                                                                                                                   |
| --------------------------------------------- | ----------- | ------------------------------------------------------------------------------------------------------------------------- |
| What are we trying to do?                     | description | `bd update <id> --description "..."`                                                                                      |
| How are we building it?                       | design      | `bd update <id> --design "..."`                                                                                           |
| How will we know it worked?                   | acceptance  | `bd update <id> --acceptance "..."` (a field holding backticks goes through the heredoc shown under the create checklist) |
| What did we learn? (retrospective)            | notes       | `bd note <id> "..."` or `--append-notes`                                                                                  |
| Something happened right now worth recording? | comment     | `bd comments add <id> "..."`                                                                                              |

**Key distinctions that are easy to confuse:**

- **Design vs acceptance**: Design is the approach (what we're building
  and how). Acceptance is the evaluation (how we'll judge the result).
  An experiment protocol that tests whether a design works is
  acceptance, even if it reads like a detailed plan.
- **Notes vs comments**: Notes are retrospective learnings and final
  takes — they get refined over time. Comments are chronological entries
  — timestamped, append-only. An experiment that didn't pan out goes in
  a comment (what was tried, why, what we learned). The conclusion drawn
  from multiple experiments goes in notes.

### Closing a bead (`bd close`)

1. **Retrospective check**: Are there decisions or learnings from this
   work that only live in conversation? If the bead's notes and comments
   don't tell the story of how the work actually went — what was tried,
   what surprised us, why we ended up here — capture that in notes
   before closing. This is the last chance to record context that would
   otherwise be lost.

2. **Field promotion check**: Review the conversation for content that
   belongs in structured fields but never made it there:

   - Did the approach evolve during implementation? → Update `--design`
     with what was actually built, not just what was planned
   - Were success criteria discussed or refined? → Capture in
     `--acceptance`
   - Did key learnings emerge that go beyond chronological comments? →
     Distill into `--append-notes`

3. **Ripple check**: Did this work affect other beads?

   - Did this work spawn follow-up tasks that will outlive the session?
     → Create them with `--deps caused-by:<closing-bead-id>`
   - Did you discover unrelated issues that will come back after the
     session (the check at the top of Creating a bead; otherwise fix now
     or name in the handoff)? → Create them with
     `--deps discovered-from:<closing-bead-id>`
   - Did this change assumptions or scope on existing beads? → Update
     their description, design, or acceptance to reflect what you
     learned
   - Is this bead being replaced by a different approach? →
     `bd supersede <id> --with <new-id>`
   - Is it a duplicate? → `bd duplicate <id> --of <original-id>`

4. **If this is a design bead closing**: Ship the agreed design to the
   parent epic's `--design` field. The design bead preserves the
   process; the epic holds the result.

______________________________________________________________________

## Relationship Type Reference

Pick the most specific type that fits. "related" is the catch-all — use
it only when nothing else applies.

| Situation                                                    | Type            | How                                                                     |
| ------------------------------------------------------------ | --------------- | ----------------------------------------------------------------------- |
| B can't start until A is done                                | blocks          | `bd dep add B --blocked-by A`, or `--deps blocked-by:A` when creating B |
| Filing a task under an epic                                  | parent-child    | `bd create --parent <epic>`                                             |
| A was created because of B                                   | caused-by       | `--deps caused-by:<id>`                                                 |
| Found A while working on B                                   | discovered-from | `--deps discovered-from:<id>`                                           |
| A replaces B                                                 | supersedes      | `bd supersede B --with A`                                               |
| A is a duplicate of B                                        | duplicates      | `bd duplicate A --of B`                                                 |
| A tests/validates B                                          | validates       | `bd dep add A B --type validates`                                       |
| A is a workaround until B lands                              | until           | `bd dep add A B --type until`                                           |
| A monitors B (cross-project)                                 | tracks          | `bd dep add A B --type tracks`                                          |
| A and B are loosely connected (one-directional)              | related         | `bd dep add A B --type related`                                         |
| A and B should link to each other (bidirectional "see also") | relates-to      | `bd dep relate A B`                                                     |

### Finding the right parent

When the user says "create a task under the epic for X", look it up
rather than guessing:

```bash
bd list --type=epic --status=open
```

If multiple epics could match, present the options (ID + title) and let
the user pick.

______________________________________________________________________

## The Design Bead Pattern

Not every bead needs this — this applies when the user is collaborating
on non-trivial design before implementation: iterating on domain
boundaries, debating trade-offs, choosing an approach. The signal is
that decisions are being made that future implementers will need to
understand, and the reasoning matters as much as the outcome.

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

- When design rationale comes up in conversation, capture it on the
  design bead — don't let it live only in chat
- When the design is agreed, close the design bead and update the epic's
  `--design` field with the outcome
- The design bead is for archaeology — understanding how and why we got
  here. The epic is the living reference.
- When an implementing agent hits an edge case its bead doesn't cover,
  read the epic's `design` field, then the design bead for the rationale
  and alternatives — and reason from those tenets, not convention.
  Closed beads stay readable.

______________________________________________________________________

## Autonomy Rules

- **Obvious relationship from context** (user explicitly states it, or
  the conversation makes it unambiguous): add it automatically.
- **Ambiguous** (multiple types could fit, or you're not sure which bead
  to link to): ask the user. Present options as `<bead-id>: <title>` so
  they can decide fast.
- **No apparent relationship** (standalone thought, quick capture):
  leave it unlinked. Don't force connections.

Same logic for fields — if you know which field fits, use it. If it
could go in design or notes, ask.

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

Load the /beads-workflow skill before any `bd` command, when a bead ID appears in conversation, or when implementation work produces findings worth logging. The skill has checklists for creating, claiming, updating, and closing beads — follow them. Every entry must change what the bead already tells a reader: what was tried, what failed, what is now known false. Reasoning that never left the session is noise.
```
