# story-definition: design record

For humans developing this skill. Not referenced from SKILL.md, so agents
never load it. Same fields as a bead: what and why, how, how we judge it,
what we learned. Update it when a decision changes, not when the prose
does.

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
design bead pattern; this skill points back in "Filing in beads".
Decided 2026-10-22.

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

**Gherkin versus checklist is a decision rule, not a vibe.** Scenarios
when there is more than one actor or system state to hold, or when the
outcome depends on the setup. Checklist when one actor, default
precondition, flat list of observable facts. The switch signal is a
checklist item that starts to say "if X then Y, but if Z then W". The
user's own observation drove this: Gherkin's verbosity is useful as a
signal that a story is too big, so the response to a long scenario is to
slice, not to trim words.

**Slicing rules are borrowed, not invented.** Each one traces to a
bjornstack source (see Sources). Rules without a source were avoided so
the skill doesn't drift from the tenets the rest of the workflow is
built on. The one addition is "a new Given that changes the Then is a
second story", which restates the Outside-In rule about error handling
that introduces business logic in Gherkin terms.

**Scenarios are the integration-test list, nothing more.** This is what
keeps Gherkin short. Validation, calculation, and edge-case tables are
unit tests the implementer writes; test-design owns that layer. The
cross-link to test-design is explicit: Given is the state with
overrides, When the driver, Then the one comparison; the skeleton is the
invariant test at system scale.

**Verification goes in the epic's acceptance, contracts in its design.**
Beads-workflow says an evaluation protocol is acceptance even when it
reads like a plan, so the entry point, observed state, and feature-level
scenarios belong there. Shared contracts and anything parallel agents
would collide on go in design. The first draft put verification in
design; the Opus reviewer caught the clash.

**A story is one rule.** The first draft said "a new Given that changes
the Then is a second story", which is also the condition for using
Gherkin, so read literally every Gherkin story had to split. Runs
over-sliced (Haiku: five stories for a 30-day cookie; Opus: ten for the
ledger, and reported fighting the rule). Replaced with: a story holds
one business rule and the scenarios that show it from both sides;
conventional responses (404, malformed input) are not rules.

**Two budgets: expression and black-box tests.** The first drafts
carried "one happy and one unhappy path per boundary" from the
black-box strategy into the spec, which capped what a story could say.
The user's correction (2026-10-22): the goal is to be expressive, and a
rule with many instances is written as a Scenario Outline with an
Examples table, every row a requirement, with one row nominated for the
black-box layer and the table pinned in unit tests. The scenario
budget is the requirement; the test budget is a separate line in the
epic's verification. Tables stay in the story, never pushed into the
epic, so the user can see and correct every rule.

**Story title and commit subject are different lines.** A first cut
made the title the commit subject (imperative, 50 characters). The
user's correction (2026-10-22): the commit subject names the change to
the code, the story title names what the actor gains, and it is the
line scanned in a story tracker later. Squeezing it to 50 characters
pushes toward code-shaped titles. The "and" rule stands on "one rule
per story" alone. An example pair is in the skill because agents copy
examples over prose.

**Size is one valuable commit.** The user's rule (2026-10-22): a story
lands as one commit holding its black-box scenario, wiring, and unit
tests, reviewable as one thing, around five hundred changed lines
depending on language. The story title is the commit subject, which
grounds the "and" rule. Scenario counts stay as smells for expression;
commit size is the size rule. This also resolves the parallelism
incentive: stories are sliced by how a capability grows, parallelism
is whatever independence falls out, and the skill now says never to
split or arrange code to make lanes.

**Examples are added on evidence, as contrast pairs, lifted from
runs.** Agents copy examples over prose (the round-one reviewer said
so; the checklist example overriding its own rule proved it). So an
example earns its place only where runs showed confusion or the
anti-pattern: the skeleton (baseline produced the 501 foundation),
the title (code-shaped by default), blast radius (ties reported),
outlines versus written-out scenarios. Prefer a pair that shows the
wrong thing beside the right thing, and take the text from an actual
run rather than inventing it. Don't add examples to parts that worked
without one; every example is read on every load.

**The handoff checklist is the actual deliverable.** Everything before
it is how you get a story that passes it. The one question the session
is allowed to leave open is a decision the user hasn't made, and then
the session stops rather than guessing.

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

From /Users/ba/workspace/bjornstack (surveyed 2026-10-22):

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

Method: the skill-creator eval loop. Three feature prompts (greenfield
Go/Postgres ledger; scheduled CSV export on an existing Django app; a
small "remember me" login option), each run with and without the skill
across models and effort levels. Then a handoff pass: a fresh agent
reads each produced story and lists the questions it would ask. The
workspace lives in the session scratchpad, not in this repo, because
the plugin's skills directory is scanned on load.

## Notes (what we learned)

- 2026-10-22, iteration 1 (first draft). Eleven subagent runs: three
  feature prompts, with and without the skill, across Haiku, Sonnet, and
  Opus at low to xhigh effort, plus two independent reviewers of the
  skill text.
  - The skill clearly wins on the thing it exists for. Opus without the
    skill wrote a 500-line "foundation" story 1 returning 501 on every
    route (a horizontal layer); with the skill, story 1 was one POST,
    one row, one 201, with a boundary table and a dependency tree.
  - Every with-skill run surfaced assumptions under a heading; the
    baselines left open questions for the user.
  - Over-slicing was the consistent failure, caused by the Gherkin
    trigger being the same as the split trigger. See Decisions.
  - Other gaps found and fixed: no fallback for an absent user; "ask
    before proposing" made agents ask for facts the codebase holds;
    serial `blocks` chain hid parallelism; no skeleton guidance for an
    existing wired system; verification filed in the wrong bead field;
    the checklist example broke the skill's own switch rule; thresholds
    with no "why"; no short path for a single story or bug.
  - Effort level mattered less than expected. Opus at low effort
    produced the best remember-me breakdown (two stories) by ignoring
    the rule that made Haiku produce five.
- 2026-10-22, iteration 2 (after the one-rule rewrite). Three with-skill
  runs at the same model and effort as iteration 1, then a handoff pass
  per output: a fresh Sonnet agent reads it as the implementer and
  classifies every question it would ask as CODEBASE, STORY, or USER.
  - Story counts: ledger 10 to 7 (five parallel after the skeleton),
    export 7 serial to 6 with four parallel, remember-me 5 to 3.
  - Handoff passes found one or zero USER questions per set, and the
    STORY defects fell into classes the checklist did not cover: a
    story whose acceptance is already true once its dependency lands;
    negative assertions ("is not X"); time and retry rules with no
    scenario at the edge; transient versus permanent failures unnamed;
    a verification mechanism named but not specified ("fake the
    clock" against a Redis TTL); a story contradicting the epic; and
    parallel stories that edit the same function. All added to the
    checklist and the parallel-work rule.
  - Several STORY defects in the export set came from the agent
    inventing a field it could not confirm because the eval forbids
    reading a codebase. That is the eval setup, not the skill. A future
    eval should run against a real small repo.
- 2026-10-22, iteration 3 (after the two-budgets change and a fourth
  prompt: a Rails contact form with validation rules and a rate limit).
  - Comparable defect counts, same reviewer prompt on both sides, run on
    the iteration 2 with-skill outputs and the original no-skill ones.
    STORY-class questions (handoff defects): ledger 14 without, 3 with;
    export 28 without, 10 with; remember-me 10 without, 6 with. First
    story was a horizontal layer in two of three baselines and a thin
    slice in all three with the skill.
  - Expressiveness: agents chose outlines where rows differ only in
    values and written-out scenarios where shape differs (window edges,
    "all errors at once", "validation wins over throttle"). Several
    stories carried two or three written-out scenarios per side, which
    is what the user wanted and the skill now says is normal.
  - One regression found and fixed in the same round: Sonnet at high
    effort split the contact form into seven stories, one per
    validator, because "a rule is a threshold, a permission..." read as
    "each validator is a rule". Added the rule-versus-instance paragraph
    (instances differ in values, rules differ in shape; a check earns
    its own story only when it needs its own mechanism). Rerun on the
    same model and effort: three stories, outlines for the fields,
    written-out scenarios for the shape-different cases.
  - Also clarified: the black-box budget (epic pair is the floor, each
    story may nominate one black-box scenario per side when its rule
    changes what the entry point does, table rows never add black-box
    tests), and what to do with a story that may already be true
    (verify first, collapse into the dependency's acceptance if so).
  - Export at Sonnet medium went 6 to 8 stories from finer rule
    splitting, with correct serialisation reasoning (five stories edit
    one function, so one lane). Not evidence of splitting by function.
  - Worth watching: the same-code serialisation rule creates an inverse
    incentive. The pre-fix Sonnet contact-form run made its validation
    stories parallel by inventing "one validator file per rule", a code
    layout chosen to satisfy the rule, which yielded one story per
    validator. The rule-versus-instance fix removed that case, but the
    incentive remains. If it recurs, add: parallelism is a consequence
    of independent rules, never a goal that shapes them.
  - Still open: all evals forbid reading a codebase, which inflates
    STORY defects from invented names. Next iteration should run
    against a real small repo.
- 2026-10-28, first real-run evidence (the user defined a story in a
  live project with the committed skill).
  - Story sentence came out as a paragraph: the capability clause
    listed every field written and the outcome had three "and"s. The
    skill gave the shape and a split rule but no shape rule for the
    clauses. Added, with a pair lifted from the run: ask why until one
    reason, the capability gives that reason, the rest is a check (in
    acceptance) or a second feature. Earlier drafts that said "narrow
    to one reason" or "everything else is a check" failed review
    because they did not derive the example from the bad sentence.
  - A Scenario Outline cell said `reason` where the row's text belonged.
    "Concrete values" was stated for scenarios, not for a column that
    repeats another column. Added the cell rule next to the outline
    example; a field name is allowed when the name is what is checked.
  - Evidence: opus on the pre-change text reproduced the paragraph
    sentence; fable, opus, and sonnet on the new text produced one-line
    sentences and written-out cells in two domains; the Sonnet-high
    contact form stayed at three stories.
  - Lessons: eval prompts must come from a different domain than any
    example in the skill, or agents copy the example verbatim (opus and
    sonnet did, one story each). Sonnet review caught four of five
    round-one findings and missed the two semantic ones; opus and fable
    caught all five, which set the review ladder in CLAUDE.md.
- 2026-10-28, second real-run defect (same live project, same story).
  - Scenarios explained how to write the test: layer tags on titles
    ("black-box: eval close-dialog-pick", "unit: decide"), "Guardrail:
    5 of 5 runs" lines, a function name under the outline, checklist
    items naming test files and graders, and a Given that was the
    test's replay fixture ("a recorded transcript where the close
    dialog was answered") in place of the actor's action.
  - Cause in the text: "observable behaviour through the entry point"
    said what to include but never what to leave out, and the outline
    example's trailer ("The table is pinned in the validator's tests")
    showed the story naming where unit tests go. Agents copied that
    and extended it to layers, names, and run counts.
  - Fix: a rule in "Scenarios or checklist" that lists what stays out
    (layer, fake or fixture, run count, test or function name), where
    each goes (fixture becomes the action or state it stands for;
    mechanism and run count to the epic's verification or Notes;
    layer to the one black-box line; names nowhere), a contrast pair
    lifted from the run with its derivation, a handoff item, and the
    outline example's trailer cut to "Black-box: the email row."
  - Drafts that failed review, so the next editor does not retry
    them: "observe through the entry point" (contradicts the stored-
    state Thens in Verification and the ledger example; now "what is
    then observed, a response or the state the verification names");
    a fixture rule that covered only actions (fake clocks and stubbed
    services stand for state); "the name of a test, eval, or function"
    (strips a library or CLI entry point; now "other than the entry
    point"); mechanism and run count with no home on the short path
    (now Notes when there is no epic); "Black-box: this scenario."
    as the trailer (invites a tag under each scenario; now names the
    scenario by title); a derivation that skipped the Given and the
    When move. Four reviews: sonnet (3 major), opus (2 major), fable
    (2 major), fable (minor only).
  - Evidence. New-domain prompt: a support bot that escalates refunds
    over 500 SEK, with a fake ticket store and a replay harness named
    in the prompt as bait. Opus on the pre-change text reproduced the
    defect: a Given describing the stubbed model's output, a stub list
    inside the acceptance, "Unit tests: the threshold function", and
    an eval line with run counts. Fable, opus, and sonnet on the new
    text all wrote scenarios of the customer writing and the ticket
    state observed, one black-box line at the end, and the harness
    and run count in Notes. Sonnet at high effort on the contact form
    stayed at three stories.
  - Residue to watch: Notes in two runs said the remaining rows "are
    pinned in unit tests", and the contact-form black-box line did the
    same. That is outside scenario text and copies the rule's own
    sentence, so it was left; if it grows into named tests, cut the
    sentence from the outline paragraph.
  - Size: the skill is 4787 words, up from 3849 at first commit. The
    two derivations ("Asking why", "Taking it apart") are written for
    the reviewer; whether the agent needs them at run time is untested.

## Open questions

- Should the skill ask the user to pick the unhappy path from the top
  two blast-radius candidates every time, or only when ranking is
  ambiguous? Currently only when ambiguous.
- Whether to add a worked example of a full session (goal to filed
  stories) as a reference file. Deferred until evals show whether
  agents need it.
- Whether the "more than about five scenarios" threshold is right, or
  whether the Given-size rule alone suffices. Iteration 3: two agents
  kept a cohesive six-scenario story and said so, which is the intended
  reading.
- Resolved 2026-10-22: the same-code serialisation rule's inverse
  incentive is addressed by "parallel work is a consequence, never a
  goal" and the one-valuable-commit size rule. Watch whether agents
  still report lane counts as if they were a score.
