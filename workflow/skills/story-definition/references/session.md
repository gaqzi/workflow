# The session, phases 2 to 4

Loaded from SKILL.md after the Goal exit test passes. Each phase has a
question and an exit test; do not move on until the exit test passes.
Phase 1, Goal, is in SKILL.md.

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

