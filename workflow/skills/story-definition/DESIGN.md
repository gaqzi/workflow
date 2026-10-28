# story-definition: design record

For humans developing this skill. Not referenced from SKILL.md, so
agents never load it. It is the current expected state of the skill:
what it
is for, the rules in force and why, how it is judged, what the runs
taught. History is in git.

## Description (what and why)

A facilitated session that takes a feature idea to a set of stories that
a group of coding agents can implement without coming back with
questions, unless something genuinely cannot be done while meeting the
criteria.

The problem it solves: the design bead pattern in beads-workflow names a
"breakdown" step that produces implementation beads with acceptance
criteria, but says nothing about how to do that well. Without guidance,
agents either write vague acceptance ("works correctly") or produce
ceremony on three-line tasks, and the implementing agents come back with
questions that the person who could have answered them has already
forgotten the context for.

Goals, in priority order:

1. Stories are question-free at handoff. The session absorbs the
   questions; the implementers don't ask them.
2. Stories are thin enough to be demonstrable one at a time, in an order
   where each builds on the previous. Walking skeleton first.
3. Verification is decided before design. At minimum technical (which
   entry point, what is observed); business acceptance may be deferred.
4. Gherkin is used where it earns its place and not elsewhere.

Non-goals:

- Implementing stories. That is the implementer's job with test-design.
- Project management: estimates, priorities beyond ordering, sprints.
- Replacing beads-workflow. This skill produces content; that one files
  it.

## Design (how)

### Decisions

**Separate skill, not a section in beads-workflow.** Beads-workflow
loads on every `bd` command and every bead ID; story-writing guidance is
irrelevant to most of that traffic. The content is also a method that
applies regardless of where the stories are stored. Beads-workflow
points here from its `--acceptance` field note and from step 4 of the
design bead pattern; this skill points back in "Filing".

**Name: story-definition.** "Feature" is the input, stories are the
output, and the skill's job is producing stories. The user prefers
"story" even though the term is less common now.

**Four phases with exit tests: Goal, Verification, Skeleton, Slices.**
Each phase has one question and one exit test, because the failure mode
of breakdown sessions is sliding into slicing before the goal and the
verification are pinned, then discovering the slices don't add up.
Verification before skeleton follows the Outside-In loop: the failing
outer test defines done, so it has to be nameable before the first
slice is chosen.

**Ask for intent, look up facts.** The user holds the mental model;
the codebase holds the facts. An earlier "ask before proposing" made
agents ask the user for things the router was one grep away from
answering. Where the user is absent, assumptions are listed under
their own heading and the session stops only when one would change
the goal.

**The story sentence is one reason, one capability, no list.** Ask
why until one reason remains; the capability is what gives it; each
other thing in the draft is a check (in the acceptance) or a second
feature. Forced by a live run whose sentence listed every field
written and had three "and"s in the outcome. The pair in the skill is
that sentence and its repair.

**Gherkin versus checklist is a decision rule, not a vibe.** Scenarios
when there is more than one actor or system state to hold, or when the
outcome depends on the setup. Checklist when one actor, default
precondition, flat list of observable facts. The switch signal is a
checklist item that starts to say "if X then Y, but if Z then W". The
user's own observation drove this: Gherkin's verbosity is useful as a
signal that a story is too big, so the response to a long scenario is to
slice, not to trim words.

**A story is one rule.** A story holds one business rule and the
scenarios that show it from both sides; conventional responses (404,
malformed input) are not rules; instances of a rule (each validator)
are rows of one table, and a check earns its own story only when it
needs its own mechanism. An earlier split trigger, "a new Given that
changes the Then is a second story", was also the Gherkin trigger, so
every Gherkin story had to split: Haiku wrote five stories for a 30-day
cookie, Opus ten for the ledger. A later reading of "a rule is a
threshold, a permission..." as "each validator is a rule" split the
contact form into seven; the rule-versus-instance paragraph answers it.

**Slicing rules are borrowed, not invented.** Each traces to a
bjornstack source (see Sources), so the skill doesn't drift from the
tenets the rest of the workflow is built on. The additions without a
source are the one-rule-per-story reading above and the story format,
Gherkin, and agent-readiness material, which bjornstack does not cover.

**Scenarios are the integration-test list, nothing more.** This is what
keeps Gherkin short. Validation, calculation, and edge-case tables are
unit tests the implementer writes; test-design owns that layer. The
cross-link to test-design is explicit: Given is the state with
overrides, When the driver, Then the one comparison; the skeleton is the
invariant test at system scale.

**A scenario says what the actor does and what is observed; test
mechanics stay out.** Layers, fakes, run counts, and test or function
names are replaced by what they stand for or moved to the black-box
line, the epic's verification, or Notes. A live run put layer tags on
titles, "5 of 5 runs" lines, and a replay fixture in a Given; the skill
said what a scenario includes but not what it leaves out, and the
outline example's trailer named where unit tests go, which agents
copied and extended.

**Outline cells hold the value the reader checks.** A column a Then
step reads is written out in every row, even when the same value sits
in an earlier column; a field name is a cell only when the name is
what is checked. A live run wrote `reason` where the row's text
belonged.

**One step, one thing.** A handle marks a thing; a Given introduces
one thing with the attributes it is created with, a When one action,
a Then one observation, and anything further is an `And` of its own.
A thing no later step names or checks is cut. A Background holds the
Given steps every scenario of a multi-scenario story opens with. The
user's own stories had paragraph-long Givens listing every node in
the session and Thens joining three events with "and"; the pair is
one of them. Six drafts failed review: a lexical split test (commas,
"with", "and") breaks the file's own examples, and "attributes a
later step reads" cuts structural attributes such as a parent. The
split is on new handles and the cut on whole things, which every
existing example satisfies.

**Quote texts, bare the handles.** A text someone wrote (a message, a
question, a criterion's wording) is in double quotes, verbatim and
spelled the same in every step; numbers and fixed picks stay bare; a
handle stays bare with its text after it in quotes. A Then that
checks for a text an earlier step wrote carries it in quotes, not a
description or its handle; a Then that checks for no such text
writes the words or describes the text. The user marks up stories
this way by hand and had drafts where the criteria's texts had to be
inferred. Seven drafts failed review: "a value a later step reads
back" did not cover a quoted thread question nobody reads back, and
"a text the system composes" also covered the outline's fixed error
messages. The line that held is whether an earlier step wrote the
text.

**Two budgets: expression and black-box tests.** The scenarios are the
requirement, as expressive as the rules demand; a rule with many
instances is a Scenario Outline with an Examples table, every row a
requirement, one row per side nominated for the black-box layer and the
rest pinned in unit tests. The black-box budget is the epic's pair per
boundary as the floor, plus one scenario per side where a story's rule
changes what the entry point does. Tables stay in the story, never
pushed into the epic, so the user can see and correct every rule. An
earlier draft carried "one happy and one unhappy per boundary" from the
test strategy into the spec, which capped what a story could say.

**Scenarios filed in beads are fenced.** `bd show` renders the
acceptance field as markdown and drops the indentation of plain
lines, so Gherkin read back from a bead lost its structure; a
```gherkin fence keeps it, and checklist items and the black-box line
render fine outside it. The field is passed through a quoted heredoc
because `--acceptance` takes only a string and the shell runs the
fence's backticks inside double quotes. Beads-workflow carries the
same instruction at its `--acceptance` field note.

**Verification goes in the epic's acceptance, contracts in its design.**
Beads-workflow says an evaluation protocol is acceptance even when it
reads like a plan, so the entry point, observed state, and feature-level
scenarios belong there. Shared contracts and anything parallel agents
would collide on go in design.

**Story title and commit subject are different lines.** The commit
subject names the change to the code; the story title names what the
actor gains and is the line scanned in a tracker later. Squeezing the
title to 50 characters pushed toward code-shaped titles. The "and" rule
stands on one rule per story alone. The pair is in the skill because
agents copy examples over prose.

**Size is one valuable commit.** A story lands as one commit holding
its black-box scenario, wiring, and unit tests, reviewable as one
thing, around five hundred changed lines depending on language.
Scenario counts stay as smells for expression; commit size is the size
rule.

**Parallel work is a consequence, never a goal.** Stories are sliced by
how a capability grows; parallelism is whatever independence falls
out, and stories that edit the same function are serial. The rule
exists because the same-code serialisation rule has an inverse
incentive: a run once invented "one validator file per rule" to make
validation stories parallel, which yielded one story per validator.

**Examples are added on evidence, as contrast pairs, lifted from
runs.** Agents copy examples over prose; the checklist example once
overrode its own rule, which proved it. So an example earns its place
only where runs showed the anti-pattern: the skeleton (the 501
foundation), the title (code-shaped by default), the sentence (a
paragraph), outlines versus written-out scenarios, test mechanics in
scenarios. Prefer a pair that shows the wrong thing beside the right
thing, taken from an actual run. Don't add examples to parts that
worked without one; every example is read on every load.

**The handoff checklist is the actual deliverable.** Everything before
it is how you get a story that passes it. The one question the session
is allowed to leave open is a decision the user hasn't made, and then
the session stops rather than guessing. Its items come from handoff
passes: a story already true once its dependency lands, "is not X"
assertions, time and retry rules with no edge scenario, transient
versus permanent failures unnamed, a mechanism named but not specified
("fake the clock" against a Redis TTL), a story contradicting the epic,
parallel stories editing one function, test mechanics in scenarios.

**The core is the short path; the long path loads on demand.**
SKILL.md holds what every run needs: Before starting, Goal, the story
shape, scenarios, the handoff checklist, and filing. Verification,
Skeleton, and Slices live in `references/session.md`, read when the
Goal exit test passes, and the install procedure in
`references/install.md`. Goal stays in the core because the short
path applies its sentence method, and the two derivations stay with
their rules because reviews reject a contrast pair without one.
Forced by SKILL.md reaching 576 lines, over skill-creator's 500-line
ceiling; every real run so far took the short path, so the phases
were the text least often needed. The risk is a section not loaded
being a rule not applied, so the eval loop checks the long-path
transcripts read the reference, not only the outputs.

**Sources are named, not copied.** Say-it-once applied to the skill:
the rationale keeps living in bjornstack, the skill carries the one-line
rule and the attribution.

### Alternatives considered

- A section inside beads-workflow. Rejected: trigger mismatch and
  content kind mismatch (checklists for a tool versus a method).
- Mandatory Gherkin for all acceptance. Rejected: produces ceremony on
  bug fixes and structural stories; the user wants Gherkin only where
  interactions with setup exist.
- INVEST as the slicing checklist. Not adopted as a list; its
  properties are covered by the slicing rules and the handoff checklist,
  and bjornstack's "pause and hand off" test is a sharper independence
  criterion than "I" in INVEST.
- Referencing bjornstack files by path. Rejected: the skill is
  installed on machines that don't have bjornstack checked out.

### Sources

From /Users/ba/workspace/bjornstack:

- tenets/many-more-much-smaller-steps.md: "and" in the commit message;
  structural or behavioural, never both; skeleton, then behaviour, then
  polish; a feature inert behind a flag is a valid step.
- strategies/testing__outside-in-loop.md: happy/unhappy path
  definitions; the failing test defines done; error handling that adds
  thresholds or alternative flows is a separate feature.
- strategies/testing__black-box-integration.md: feature boundary is
  what consumers see; one happy and one unhappy per boundary; blast
  radius ranking.
- strategies/tidy-or-change.md: structural changesets land first and
  leave tests passing unchanged.
- .claude/skills/strategy-editor/SKILL.md: "could you pause between
  steps and hand off to someone else?"; collapse steps that would be
  done simultaneously.
- docs/WORKFLOW.md: design is "facilitate, ask", implementation is
  "execute, follow"; ask before proposing.
- Bead bs-y2f (unwritten Thin Vertical Slice strategy): first slice is
  the template; don't over-engineer it on that account.

bjornstack has no material on story format, Gherkin, or agent-readiness
checklists. Those parts of the skill are original.

Platform facts, checked on bd 1.3.1: `bd show` renders description,
design, acceptance and notes as markdown, so plain lines lose leading
spaces and fenced blocks keep them; `--acceptance` has no file or
stdin form (only `--body-file` and `--design-file` do), so a value
holding backticks goes through a quoted heredoc.

## Acceptance (how we judge it)

The skill works if, for a realistic feature prompt:

1. The output names the entry point driven and the state observed, not
   just "it works".
2. The first story is demonstrable end to end and thinner than any
   later story.
3. No story title contains "and"; no story mixes structural and
   behavioural change.
4. Gherkin appears only on stories with setup or branching outcomes;
   small stories get a checklist.
5. A second, independent agent given one story and the epic context
   lists zero questions it would need to ask the user, or only
   questions that are genuinely the user's decision.
6. Where the user is unavailable, every assumption made is listed under
   its own heading rather than silently baked in.

Method: the skill-creator eval loop over the five prompts in
evals/evals.json (greenfield Go/Postgres ledger; scheduled CSV export
on a Django app; a "remember me" login option; a Rails contact form
with validation and a rate limit; a refund-escalation rule for a
support bot, whose prompt baits the scenarios with a test harness and
run counts), each run with and without the
skill across models and effort levels. Then a handoff pass: a fresh
agent reads each produced story as the implementer and classifies
every question it would ask as CODEBASE, STORY, or USER; STORY-class
questions are the skill's defects. The workspace lives in the session
scratchpad, not in this repo, because the plugin's skills directory is
scanned on load.

Last measured result, at the commit that split SKILL.md into core and
references: assertion pass rate 59/69 with the new text against 54/62
with the committed text, over the five prompts on Sonnet medium, the
contact form also on Sonnet high and the ledger and refund prompts
also on Opus medium, with second samples for the ledger and export
prompts. All ten new-text runs read `references/session.md`. Contact
form: three stories at Sonnet high on both texts. The earlier
handoff-pass numbers (STORY-class questions ledger 14 without the
skill, 3 with; export 28 and 10; remember-me 10 and 6) were measured
at c7e53bd and have not been rerun.

## Lessons

- Eval that last regressed: contact-form-validation (eval 3) on
  Sonnet at high effort, which split validation into seven stories,
  one per validator. Rerun after the rule-versus-instance paragraph:
  three stories.
- Eval prompts must come from a domain no example in the skill uses,
  or agents copy the example verbatim. Domains in use: contact form,
  scheduled export, remember-me, ledger, session close dialog, refund
  escalation.
- A rule that ships with a contrast pair must derive the good example
  from the bad one in the rule's own words. Drafts that only described
  the good sentence ("narrow to one reason", "everything else is a
  check") failed review several times in a row.
- Don't retry, test mechanics rule: tying the Then to the entry point
  (Thens observe state, as Verification and the ledger example say); a
  fixture rule covering only actions (fake clocks and stubbed services
  stand for state); banning function names outright (a library or CLI
  entry point is a function); giving the mechanism or run count a home
  only in the epic (the short path has none); a trailer that says
  "this scenario" (invites a tag under each one; name the scenario).
- Don't retry, step rule: splitting steps on commas, "with" or "and"
  (the good examples contain all three inside one thing); keeping
  only attributes a later step reads (cuts a node's parent and
  text); a Background rule without the two-scenario condition (a
  one-scenario story moves its whole Given up); "a second handle"
  without "new" (D1 open under G holds two).
- Don't retry, quoting rule: "a value the actor enters or a later
  step reads back" (misses a Given's text nobody reads back);
  "when any way would be wrong, quote it" (invites quoting a
  paraphrase); "a text the system composes" as the describe case
  (the outline's error messages are composed and quoted); a
  derivation that cuts the unread criterion first and quotes what is
  left (the cut presupposes the fixed Then).
- Effort level matters less than the rule text: Opus at low effort
  once produced the best breakdown by ignoring the rule that made
  Haiku over-slice. A bad outcome across models is the text, not the
  model.

## Open questions

- Eval assertions flagged by graders in the last loop: the structural
  story check never discriminates because no prompt has code to
  restructure; the export due-window assertion does not name the rule
  it means; the remember-me no-test-only assertion has two clauses
  that can disagree; the refund expectations are nearly saturated.
- Should the skill ask the user to pick the unhappy path from the top
  two blast-radius candidates every time, or only when ranking is
  ambiguous? Currently only when ambiguous.
- Whether to add a worked example of a full session (goal to filed
  stories) as a reference file. Deferred until evals show whether
  agents need it.
- Whether the "more than about five scenarios" threshold is right, or
  whether the Given-size rule alone suffices. Two agents kept a
  cohesive six-scenario story and said so, which is the intended
  reading.
- The evals forbid reading a codebase, which inflates STORY defects
  from invented names. The next full loop should run against a real
  small repo.
- Watch: agents reporting lane counts as if they were a score; and
  runs writing "pinned in unit tests" in Notes or the black-box line.
  If the second grows into named tests, cut that sentence from the
  outline paragraph.
