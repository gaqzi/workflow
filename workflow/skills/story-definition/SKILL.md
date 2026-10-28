---
name: story-definition
description: "Turns a feature idea into thin, independently testable stories with acceptance criteria that an agent can implement without coming back with questions. Load whenever the user wants to define, scope, or break down a feature or epic, write user stories, acceptance criteria, Given/When/Then or Gherkin scenarios, slice work into increments, decide what the first deliverable or walking skeleton should be, or prepare work for agents to churn through. Also load when the beads design pattern reaches its breakdown step, or when a bead's acceptance field needs writing. Not for implementing a story, writing or planning tests, splitting a PR into commits, or scoping an experiment or spike."
argument-hint: "[feature idea, epic id, or blank]"
---

# Story definition

A story is done when an agent can pick it up and finish it with only the
story, the epic, and the codebase. Every question the implementer would
have to ask is a defect in the story, and the point of this session is
to find those questions now, while the person who can answer them is in
the room. The only questions allowed to survive are decisions the user
has not made, and those are written down as open, not guessed.

Gherkin is used here for its shape, not its tooling. No step
definitions, no runner: a scenario is a readable spec that the
implementer transcribes into an integration test.

Maintainers: the reasoning behind this skill is in `DESIGN.md` next to
it. It is not needed to apply the skill.

## Before starting

**Ask for intent, look up facts.** The user holds the mental model of
what the feature is for; extracting it is faster than building your own
and iterating on the delta. The codebase holds the facts: entry points,
existing patterns, what is already wired. Read the code before asking
anything the code can answer. An agent that asks the user which endpoint
to drive when the router is one grep away has wasted the user's time.

**Starting from an epic or bead:** read its description, design, and
acceptance first. Ask only about the gaps.

**When the user cannot answer** (they are away, or the session is
non-interactive): record each question with the assumption you made
under a heading "Assumptions made in the user's absence", say which
stories the assumption affects, and continue. Stop only when the
assumption would change the feature's goal, not merely its shape.

**Short path.** For a single story, a bug, or filling one acceptance
field, skip to [The story](#the-story) and the handoff checklist. The
four phases are for a feature that needs slicing.

## The session

Four phases, each with a question and an exit test. Don't move on until
the exit test passes: every later phase builds on the one before, and
the usual failure of breakdown sessions is slicing before the goal and
the verification are pinned, then finding the slices don't add up.

### 1. Goal

Ask what the feature lets someone do that they cannot do today, who
that someone is, and why they want it. Write the answer as a story
sentence:

> As a <role>, I need <capability>, so that <outcome>.

The role is a real actor, not "the user". The outcome is what they get,
not what the system does. Each clause is one phrase with no list in it.
Ask why the actor wants this until the answer is a single reason; that
is the outcome. If two reasons remain, it is two sentences: keep either
one here and the other becomes a second feature. The capability is what
gives them the reason kept. Each other thing the draft mentioned is one
of two kinds: a check on that capability (a field written, a place it is
shown, an input refused), which goes in the acceptance; or something the
actor would still want without this capability, which is a second
feature. A sentence that carries the checks reads as a paragraph.

  Not a sentence:  As a human ending a session, I need a pick in the
                   close dialog to land in the log as the outcome, my
                   words if I gave any, and where they came from, so
                   that the log reads as what happened and what I said,
                   nothing repeated and nothing Claude wrote.
  Sentence:        As a human ending a session, I need my words kept
                   verbatim, so that whoever later asks why can read
                   them.

Asking why: the log should read as what I said because someone will
later ask why. The capability that gives that is the words kept
verbatim. The source and the no-repeat rule are checks on it. The pick
landing as the outcome is wanted even when no words were given, so it
is a second feature, and the slices phase gives it its own story.
Keeping "what happened" instead, with the pick as the capability and
the words as the second feature, would have been as valid.

Then write what is explicitly out of scope. Agents fill silence with
assumptions, and an unstated boundary is where they wander. Three or
four lines of "not this" prevent more questions than any amount of
"this".

**Exit test:** the user can say, in one sentence, what is true after the
feature ships that is not true today.

### 2. Verification

Decide how we'll know it works before deciding how to build it. The
technical verification is the minimum; business acceptance can be
deferred, but the entry point and the observation cannot.

- **Happy path:** the actor accomplished what the feature intends.
- **Unhappy path:** the actor tried but couldn't, given the feature's
  rules.

Name the entry point the test drives (HTTP endpoint, CLI command, page,
message consumer, or the database itself when the guarantee lives
there), what state it observes to judge the result, and what is stubbed
at the network boundary, which may be nothing. A feature boundary is
where a consumer-visible capability enters the system: two endpoints
serving one capability share a boundary, and one capability may have
several.

Write one happy and one unhappy scenario per boundary at this level.
These are the feature's definition of done, the tests to write failing
first, not a cap on what the stories may say. Stories express every
rule they carry; the black-box budget is decided separately, below.

To pick the unhappy path here, list the failures a consumer could hit
and rank by how hard they are to undo and who pays: data lost or
exposed, then wrong result, then degraded experience, then cosmetic.
Take the top one. For a "remember me" login:

  A failed login with the box ticked issues a 30-day session:
    exposure, a credential handed to someone who never authenticated
  An unticked login gets a 30-day session:
    wrong result, the user gets more than they asked for
  The cookie drops its Secure flag:
    degraded, no wrong outcome yet

Lower-ranked failures either become scenarios on a later story or go in
the out-of-scope list, so they are decided rather than forgotten. If the
ranking is ambiguous, show the top two with the reasoning.

Watch for error handling that is really a feature. "Return a clear error
when the fraud service is down" is the payment feature's unhappy path.
"Let payments under five dollars through when the fraud service is down"
adds a threshold and an alternative flow: it is its own story with its
own happy and unhappy path.

**Two budgets, kept apart.** The scenarios are the requirement, and
they are as expressive as the rules demand. The black-box test suite is
slow, so it is budgeted: the epic's pair per boundary is the floor, and
each story may nominate one black-box scenario per side of its rule
when its rule changes what the entry point does. Rows of a table and
cases that differ only in values never add black-box tests; they are
pinned in unit tests. The story says which scenario or row is
black-box, so it carries the whole requirement without implying the
whole requirement is integration-tested.

**Exit test:** someone could write the failing integration test for the
happy path from what is on the page. That failing test is the definition
of done, and the skeleton story owns making it pass or the first step
toward it.

### 3. Skeleton

The first story is the walking skeleton: the thinnest path through every
layer the feature will touch, demonstrable end to end. It is
deliberately underwhelming. A real endpoint that stores one record and
returns it, a form that submits one field and is ignored, a scheduled
task that sends an empty email. A flag is how a skeleton ships safely,
not what it does: behind the flag it still crosses every layer.

  Not a skeleton:  Service foundation, routing, auth middleware, test
                   harness; every ledger route returns 501
  Skeleton:        Record a ledger entry: POST one entry, get 201 and
                   the stored row back, through real Postgres

The first is a horizontal layer with nothing to demonstrate. The second
crosses every layer, and the harness gets built because this one
scenario needs it.

The skeleton proves the wiring, which is the one thing unit tests cannot
prove, and it is the template later stories copy. So it carries only
what its one scenario needs, built to the standard you want everywhere.
Scaffolding that no scenario exercises is not thin, it is speculative;
the second story will show which parts of the pattern need adjusting,
and that is cheaper than guessing.

In an existing system where the path is already wired, the skeleton is
the smallest behaviour change through the existing path. Don't invent a
scaffolding story for wiring that exists. When existing code has to be
extracted before the new path can reach it, that is a structural story
that lands before the skeleton; it is the one case where the skeleton
is not story one.

**Exit test:** the skeleton story has at least one scenario that
crosses every layer, and it could ship alone. Its rule is "the path
works", so a second scenario showing the path refusing is fine; a
second rule is not.

### 4. Slices

Every later story adds one rule on top of the skeleton. Order them so
each is demonstrable on top of what came before, retiring the biggest
unknown first and otherwise in the order the actor would notice.

Each story is either structural (reorganising, no behaviour change) or
behavioural (new or changed behaviour), never both. When a behaviour
needs structural work first, that is a separate story that lands before
it and leaves every existing test passing unchanged. The reviewer of a
mixed change cannot tell which differences are intentional.

**What makes a story: one rule.** A rule is a business decision the
system enforces: a threshold, a permission, an ordering guarantee, an
alternative flow. A story holds one rule and the scenarios that show it
from both sides, so a happy path and the failure of the same rule belong
together. A second rule is a second story, even when it looks like error
handling of the first.

Instances of a rule are not rules. "A submission must be well-formed"
is one rule, and the email format, the required fields, and the ticked
checkbox are its instances, written as rows of one table in one story.
A check earns its own story when it needs its own mechanism: an
external lookup, its own state, its own failure mode, a different
actor. The test is the same as for scenarios: instances differ in
values, rules differ in shape. One story per validator is the
horizontal split this skill exists to prevent.

Conventional responses are not rules: not-found, malformed input, and
the framework's default validation sit in the story whose path they
guard, as one line each, unless the user has asked for designed
behaviour there.

**Size: one valuable commit.** A story lands as one commit that a
reviewer can read as one thing: the black-box scenario, the wiring, and
the unit tests underneath, all in service of the one rule. The layers
are driven out separately while building, but they are reviewed
together, because a human understands "refuse deletes of ledger
entries" as one change and not as three. The commit subject is derived
from the story title, in code terms; commit-style owns its shape.

A commit of around five hundred changed lines is the usual ceiling,
depending on the language and how much of it is test data. Much larger
means the rule is too big; much smaller, and not demonstrable alone,
means it is a scenario of another story. Structural stories are their
own commits, which is what keeps them reviewable as pure moves.

Each story adds one capability the system did not have, testable on
its own. That is the unit of growth: the skeleton is the first
capability, and every later story is the next one the actor would
notice. Slice by how the capability grows, not by how the code is laid
out.

Signs a story is too big, and what they mean:

- The title needs "and": two rules.
- You could not pause after it and hand the next story to someone
  else: it is not a real boundary.
- The Given sets up more than three things that differ from the
  skeleton's state: the reader can no longer hold the setup in their
  head, and the implementer will get one of them wrong.
- The scenarios introduce a new threshold, fallback, or alternative
  flow under the name of error handling: a second rule.
- More than about five scenarios: either a second rule has crept in, or
  instances of one rule are written as separate scenarios when they
  should be rows of one outline.

The counts are smells, not limits. A cohesive story one over stays; a
story that trips two of these splits.

Merge two stories when neither could be demonstrated without the other.

Gherkin's verbosity is a feature. When a scenario gets long because of
setup, trim the story. When it is long because the steps are imperative
("click", "type", "then click"), rewrite them declaratively.

**Parallel work is a consequence, never a goal.** Stories are sliced
by capability; where two capabilities happen to be independent, their
stories can run concurrently, and the output says so. Never split a
story, or arrange the code, to make more lanes: a poor slice costs
more than a serial one. A `Depends on` line records a real dependency:
a story that needs another's schema, contract, or wiring, or that
edits the same function or path. Two stories with independent rules
that both change the write path are serial, because two agents
rewriting one function is a merge nobody asked for. Anything parallel
agents would collide on is decided once in the epic and referenced
from the stories: migration numbering, constraint and index names and
who creates them, the error shape and which error wins when several
apply, file ownership.

**Exit test:** each story passes the handoff checklist.

## The story

Write each story in this shape. Leave out fields the story doesn't
need; don't fill them with "N/A".

```
Title: <what the actor gains, one line, no "and">

As a <role>, I need <capability>, so that <outcome>.

Out of scope: <what this story deliberately does not do>

Acceptance:
  <scenarios, a checklist, or scenarios with a line or two of checks>

Depends on: <story that must land first, if any>

Notes: <an implementation decision the implementer must honour, if any>
```

Notes carry decisions, not suggestions: the flag this ships behind, the
library the epic standardised on. If the implementer could reasonably
choose otherwise and the user would mind, it is a note.

The title names the capability from the actor's side, not the
mechanism from the code's. It is the line someone scans in a story
tracker months later, so it should say why the behaviour exists. One
line that fits the list without wrapping; no fixed length. Verbs like
"refuse", "keep", and "tell" face the actor; "implement" and "add"
face the code and belong in the commit subject.

  Story:  Refuse a contact submission we cannot reply to
  Commit: Validate contact form email and address

The sentence follows the method in Goal: ask why until one reason
remains, name the capability that gives it, put the checks in the
acceptance. Something the actor would want without this capability is
a second story.

A structural story has no actor outcome. Replace the sentence with one
line saying what it reorganises and which behavioural story needs it.

### Scenarios or checklist

Use scenarios when the outcome depends on the setup, or when there is
more than one actor or system state the reader must hold in their head.
Use a flat checklist when there is one actor, the precondition is the
skeleton's default state, and the outcome is a list of observable facts.
Mixing is fine: a story with two scenarios and one checked fact is
normal.

The switch signal: a checklist item that starts to read "if X then Y,
but if Z then W" has become two scenarios. Write them as scenarios. A
bug fix with a trigger condition gets one scenario; a bug fix in the
default state gets a checklist.

A scenario says what an actor does through the entry point and what
is then observed, a response or the state the verification names,
with concrete values. How the test is built stays out of it: the
layer it runs in, a fake or fixture, how many runs must pass, the name
of a test, an eval, or a function other than the entry point. Each is
replaced by what it stands for, or moved out as a test decision. A
fake or fixture stands for an action or a state, and the scenario says
that in the domain's terms: "it is 23:59", not "the clock is faked".
The mechanism that provides it and the run count go in the epic's
verification, or the story's Notes when there is no epic; the layer
goes in the one black-box line at the end of the acceptance; a name
goes nowhere, because the implementer names tests and functions. A
checklist item is held to the same rule: it states a fact that is
observed, not a test that passes.

  Not a scenario:  Scenario: a bare pick of Failed is answered in chat
                     (black-box: eval close-dialog-bare-failed)
                   Given a recorded transcript where the close dialog
                     was answered G1: Failed, no note
                   And the human's next message is "the venue fell
                     through and nothing else fits the dates"
                   When Claude records the goal
                   Then the log has GoalFailed{goal: G1, source: chat,
                     reason: "the venue fell through and nothing else
                     fits the dates"}
                   Guardrail: 5 of 5 runs.
  Scenario:        Scenario: a bare pick of Failed is answered in chat
                   Given a session with open goal G1
                   And the human answered the close dialog with Failed
                     and no note
                   When the human writes "the venue fell through and
                     nothing else fits the dates"
                   Then the log has GoalFailed{goal: G1, source: chat,
                     reason: "the venue fell through and nothing else
                     fits the dates"}

                   Black-box: the bare pick of Failed.

Taking it apart: "black-box" is the layer and "eval
close-dialog-bare-failed" the name of a test, so both leave the title;
the layer goes to the black-box line, the name nowhere. "A recorded
transcript where the close dialog was answered" is a fixture that
stands in for the human answering the dialog, so it becomes that
action, the human answered the close dialog with Failed and no note.
Replaying a recorded transcript is the mechanism, so it goes to the
epic's verification. "5 of 5 runs" is how many runs must pass, so it
goes to the epic's verification. "Claude records the goal" is the
system's step, not something the actor does, so it cannot be the When;
the actor's action is writing the message, so the message moves from
the And to the When. The transcript also carried the open goal G1, a
state, so it becomes a Given in the domain's terms: a session with
open goal G1. Left are the state, one action, and the one thing
observed.

When one rule has many instances (validation rules, thresholds, a
calculation over cases), write a Scenario Outline with an Examples
table: one row per instance, every row a requirement. The outline
counts as one scenario however long the table is. Say in one line at
the end of the acceptance, as the outline example below does, which
rows or scenarios run through the black-box layer, at most one per
side of the rule; the rest are pinned in unit tests of the function
that holds the rule, and the story names neither the function nor the
tests. The story keeps the whole requirement visible, and the test
suite stays proportionate. Don't push the table down into the epic or
a comment: a rule the user can't see in the story is a rule the user
can't correct.

A column that a Then step reads holds the value the reader checks,
written out in every row, even when the same value sits in a column
an earlier step reads: the cell says `"no venue fits"`, not `reason`.
A field name is a fine cell when the name is what is checked, as
`<field>` is below; it is a defect when it stands in for the value,
because that is a check the implementer has to invent.

A table is for instances that differ only in values. When cases differ
in shape, a different Given, a different kind of Then, write them out
as separate scenarios: three scenarios that each read as a sentence are
more expressive than one outline whose columns strain to hold them. A
story with two or three written-out scenarios on each side of its rule
is normal, not a smell.

**Outline example** (one rule, three instances, one black-box row):

```
Scenario Outline: an invalid field is refused with its reason
  Given the contact form filled in validly
  And <field> is <value>
  When the visitor submits
  Then the form is shown again with "<message>" against <field>
  And no message is sent

  Examples:
    | field   | value           | message                     |
    | email   | "bjorn.example" | must contain @              |
    | address | "Oslo, Norway"  | must be in Sweden           |
    | robot   | unchecked       | confirm you are not a robot |

Black-box: the email row.
```

**Scenario example:**

```
Scenario: a recorded ledger entry cannot be removed
  Given a ledger with one posted entry of 120.00 to account 4000
  When the accountant requests its deletion
  Then the entry is still present
  And a reversal entry of -120.00 is appended referencing it
```

**Checklist example** (the story's default state is a ledger with one
entry):

```
Acceptance:
  - GET /ledger/{id} returns 200 with the entry's amount, account, and recorded_at
  - The response is byte-identical on repeated calls
  - An unknown id returns 404 with an empty body
```

## Handoff checklist

Run this per story before filing, then once across the set. For each
item, the fix is to put the answer in the story, move the decision to
the epic, or split the story. Never leave it for the implementer to
guess.

Per story:

- What would an agent have to ask the user to implement this? Answer
  it, or record it as an open decision for the user.
- Is every noun in the scenarios defined in the story, the epic, or the
  codebase? Check the codebase, don't assume.
- Does the story say which entry point to drive and what to observe?
- Does any scenario or checklist item say how the test is built (a
  layer tag, a fake, a run count, a test name) instead of what the
  actor does and what is then observed? The black-box line at the end
  of the acceptance is the one place a layer belongs.
- Could it be implemented in a way that passes its acceptance but is
  not what the user wants? Read each scenario as an adversary looking
  for the laziest passing implementation. If one exists, the acceptance
  is too loose. The usual leaks: an assertion of the form "is not X",
  which anything else satisfies, so state the expected value; and a
  story whose acceptance is already true once its dependency lands, so
  there is nothing to build. When you cannot tell whether existing
  behaviour already covers it, say so in the story and make the first
  task verifying it: if it holds, the story collapses into a line of
  the dependency's acceptance.
- Does every rule about time, limits, or retries have a scenario at
  its edge? Just inside and just outside the window, the first run
  with no history, the attempt after the last retry. Without the edge
  the implementer picks one and the user discovers it in production.
- When a failure is handled, does the story say which failures: what
  counts as transient and is retried, what is permanent and is not?
- Does it name permissions, performance, migration of existing data, or
  compatibility constraints where they apply? These hide behind a
  well-defined entry point.
- If the verification needs a mechanism (a controllable clock, expiring
  a key, a captured outbound message), does the epic say which one?
  "Fake the clock" is not an instruction when the expiry lives in
  Redis.
- Does it depend on a story that is not yet written?
- Does it mix structural and behavioural change?

Across the set:

- Do any two stories disagree on a shared contract: an error shape, an
  id format, a field name? Move the contract to the epic.
- Does any story's scenario contradict the epic's design or
  verification section? The epic wins, so fix the story or change the
  epic deliberately.
- Does the dependency graph say what can run in parallel, and has
  every shared resource the parallel stories touch been settled in the
  epic?

Then show the stories to the user before filing. They are the ones who
will see what the session missed.

## Filing

When stories are stored as beads, load the beads-workflow skill and
follow its create checklist. The mapping is:

- The feature's story sentence and out-of-scope lines go in the epic's
  `--description`.
- The verification decisions from phase 2 (entry point, observed state,
  stubs, the feature-level happy and unhappy scenarios) go in the
  epic's `--acceptance`. That is the evaluation protocol, which
  beads-workflow places in acceptance, not design.
- Shared contracts, the rule list for unit tests, and anything parallel
  agents would collide on go in the epic's `--design`.
- Each story's sentence and out-of-scope lines go in `--description`,
  its scenarios or checklist in `--acceptance`, with `--parent <epic>`.
  Stories don't repeat the epic; the parent link is the one hop back.
- `Depends on` becomes a `blocks` dependency. No dependency, no edge.

Without beads, the same shape goes in one file the user names, epic
section first, stories after, with the dependency summary at the end.

## Relation to test design

A scenario is an integration test at lower resolution: Given is the
state with its overrides, When is the driver, Then is the one
comparison. The implementer loads the test-design skill, transcribes
the black-box scenarios and rows into that layer, and turns each
Examples table into a table test of the pure function that holds the
rule. A row proven in a solitary test is not re-proven in the black-box
layer. The skeleton story is the
invariant test at system scale, and every later story is an override on
it. If a scenario cannot be expressed as one state and one comparison,
the story is asking for two things.

## Install / Update (`/story-definition install`)

When the user runs `/story-definition install` or
`/story-definition update`, manage the CLAUDE.md section for the current
project:

1. Find the project's CLAUDE.md (in the working directory root)
2. Look for a `## STORY DEFINITION` heading
3. **If found**: replace everything from the heading up to (but not
   including) the next same-or-higher-level heading (`## ` or `# `) with
   the section text below
4. **If not found**: insert the section near other workflow/process
   sections, or at the end of the behavioral instructions. Use judgment
   based on the document structure.
5. Confirm what was done: "Installed story-definition in CLAUDE.md" or
   "Updated story-definition in CLAUDE.md"

### The section to install

```markdown
## STORY DEFINITION

Load the /story-definition skill before defining a feature, writing user stories or acceptance criteria, or breaking an epic into tasks. Goal, then verification, then the walking skeleton, then slices of one rule each. A story is done when an agent can implement it without asking a question.
```
