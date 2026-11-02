# dispatch: design record

For humans developing this skill. Not referenced from SKILL.md, so
agents never load it. It is the current expected state of the skill:
what it is for, the rules in force and why, how it is judged, what the
runs taught. History is in git.

## Description (what and why)

A coordinator skill that takes one or more stories that
story-definition has made question-free and runs them to landed on
main, using a fleet of agents so that the main session stays small
enough to keep planning in. The implementer builds in a worktree; a
test-writer and a green agent alternate per layer; an arbiter rules on
test disputes; independent reviewers check the diff; fix rounds are
bounded; the coordinator merges. A chain of stories runs serially and
paces itself against the account's usage window.

The problem it solves: the main session is where the user and the
model plan, track, and decide. Every line of code read or written
there is context that planning no longer has, and a session that has
implemented three stories can no longer hold the fourth's design.
Delegation without structure replaces that with a different failure:
an implementer that reviews its own work, weakens a test to pass it,
or decides something the user would have decided differently.

Goals, in priority order:

1. Nothing that is the user's decision is decided by an agent. It
   flows up, analysed, with a recommendation.
2. A test cannot be changed by the agent trying to pass it.
3. The main session sees statuses, findings, and packets, not code.
4. Review is independent of production: different agents, chosen by
   the coordinator, not by the implementer.
5. Models and effort match the role: cheap where the work is
   mechanical, strongest where a judgement is made.
6. A chain leaves a slice of every usage window for the user's own
   work.

Non-goals:

- Defining or slicing stories. story-definition does that, and a story
  that fails the dispatch checks goes back there.
- Knowing where decisions are stored. The project decides (a tracker,
  a log, a file); the skill asks the project's instructions, and when
  nothing says, the final report is the record.
- Parallel waves across stories. Chains are serial.
- Pushing, pull requests, ticket closing. Project business.

## Design (how)

### Decisions

**Own skill in the workflow plugin, not an adopted framework.** The two
mature candidates, obra/superpowers' subagent-driven-development and
EveryInc's compound-engineering, both own brainstorm-to-ship and would
fight story-definition, test-design, commit-style, and beads-workflow.
Pieces are borrowed instead (see Sources). Same plugin rather than a
separate one because the agents preload `test-design` and
`commit-style`; plugin-qualified names also resolve, so this is now a
preference, not a constraint.

**Name: dispatch.** Pairs with story-definition as the verb that
follows it, and does not say "code", because the loop is meant to take
other profiles.

**Generic loop, code profile first.** Produce against an acceptance,
review through lenses, bounded rounds, escalate, land. A profile
replaces four parts: producer, what counts as green, the lenses, what
landing means. The code profile lives in `references/code-profile.md`.

**Implementer spawns red, green, and arbiter; the coordinator spawns
reviewers.** Both superpowers and compound-engineering forbid
implementers from spawning anything, because a reviewer the
implementer picks inherits its blind spots and makes fix loops hard to
track. The user wanted the implementer to drive its own red/green,
which does not have that problem: those agents produce, they do not
judge. Reviewers stay with the coordinator. Depth check: main is zero,
implementer one, test-writer, green, and arbiter two; the default
nesting limit is three.

**Separate red and green agents, run per layer.** bjornstack's bs-2rf
says one builder owns the TDD decomposition, and the outside-in loop
alternates layers, which does not suit one red batch. Reconciled by
keeping the split but running it per layer: the implementer drives the
outside-in order and dispatches a test-writer then a green agent for
each layer. The adversarial property survives: the author of a test and
the agent passing it are never the same mind.

**Green never edits a test; the test-writer owns tests.** Enforced
twice: the plugin's PreToolUse hook refuses Edit, Write, MultiEdit, and
NotebookEdit on test paths when `agent_type` is `workflow:green`, and
the implementer diffs test files after each green run and reverts any
change. Legitimate test changes do not originate from green: a rename
is part of the structural commit the implementer does before red, with
the test-writer; an assertion change goes through the arbiter and is
applied by the test-writer. Any request from green to change a test is
a `BLOCKED_ON_TEST` claim and goes up. Confirmed by the user.

**Arbiter rules on facts; the human rules on deviations.** bjornstack's
practicality-beats-purity says a self-approved deviation is a
violation, so an agent cannot waive a tenet or rewrite a story. The
arbiter answers two questions from evidence: does the test assert what
the story says, and is green's impossibility claim true. Anything that
would change the story or a constraint returns `NEEDS_DECISION` with a
packet. Per bjornstack's strategy-editor skill, an escalation arrives
analysed with a recommendation; "where should this go?" is not
acceptable.

**Triage selects findings; not all are applied.** Order is spec, then
security, then quality. Every `must` is selected; a `should` is
selected when cheap and in the diff or flagged twice; the rest is
deferred with a reason in the story ledger. The coordinator triages
because findings are short and the judgement is the coordinator's job.
The user's CLAUDE.md says select findings, because rounds converge on
edge cases and an implementer handed twelve findings fixes the easy
nine.

**Per story, spec review; per feature, quality and security once.**
A story gets code checks and `workflow:reviewer-spec`, which asks
whether it delivered what it asked. After the feature's last story has
landed, follow-ups added to the chain included, one reviewer-quality
and one reviewer-security run over the whole feature diff. A feature is
the chain's stories sharing an epic; a story with no epic is its own.
Security is per feature, never per boundary story. Quality and
security defects are cheap to fix on main afterwards (a revert or a
follow-up story), and a lens over the whole diff sees what three
per-story slices miss, with fewer agents. Selected findings become a
story added to the chain; the fix-round limits apply. CLAUDE.md
tenets 2 and 3, per decision wf-jdc and epic wf-mid. A fix story from
feature-review findings is added to the chain with the user's go, gets
spec review plus only the lenses whose findings were selected, is not
the feature's last story, and counts its own rounds. The feature diff
is built from each story's recorded merge base and merge commit, so
other epics' stories landed between do not leak in. A feature closes
when its review was clean, or its fix story landed with a clean
review, or the user ruled on what is left. Close-out names any
feature whose review did not run (with its landed stories) and any
whose findings are still open.

**Implementer commits in its worktree; coordinator merges.** The user
prefers worktrees and wants the coordinator to merge as work finishes.
Commit-style is preloaded into the implementer so each commit follows
it. Landing is squash the fixups, rebase onto main, fast-forward
merge, full suite on main, then remove the worktree. A failing suite on
main is a stop, not an automatic revert.

**Fix rounds commit per commit-style; the coordinator squashes at
landing.** A fix that corrects an earlier commit is a fixup to it; a
fix that adds behaviour or proof is its own commit. Implementers never
squash; the coordinator loads commit-style and squashes after the last
re-review and before the rebase onto main, so reviewers see the fix
diff and main gets one commit per change. A conflict at the squash
stops per commit-style, then goes back to the implementer as a fix
round, because the coordinator does not fix code. The mechanics are commit-style's;
dispatch says only who and when. Decision wf-irj.

**Ledger at `.dispatch/<chain-slug>/`, one subdirectory per story,
excluded via `.git/info/exclude`.** A single story is a chain of one.
The ledger survives compaction and is readable from the worktree by
absolute path. Not under `.claude/` because that directory may be
tracked.

**Model and effort chosen per spawn, defaults in the agent
definitions.** Sonnet medium for the producers, opus high for arbiter
and reviewers. The coordinator overrides by situation: haiku for a
mechanical change; fable at xhigh for the story's reviewer-spec and
the feature's quality and security reviewers on auth, money,
deletion, or other users' data; opus for the implementer at round
four; xhigh for the arbiter on a story with a long epic. The arbiter
is never weaker than its default. Rule from bjornstack's layer
reviews: pick model and effort by what the role needs.

**Security is an unsourced lens.** bjornstack has no security
dimension; the closest material is scrub-on-entry and the sanitised-
errors line in the outside-in loop. The user asked for the angle. The
lens is written from general boundary reasoning.

**Rulings are raised at close-out, not recorded as they happen.**
During the work only the ledger is written. At close-out every
decision an agent made (arbiter rulings, triage, dropped approaches)
and every ruling the user gave during the work (on a packet, on
leftover findings, on a disputed finding) are listed in the final
report, each with a suggested record: story decision, project
decision, or none. Agent rulings also ask for agreement; the user's
own only ask which record. Nothing reaches the project's record before
the user's reply confirms the ruling and its record. The user's
rulings are written to the chain ledger when made, because the brief
that also holds them dies with `.dispatch/`; a chain stop for parked
packets is therefore not a chain end, and the ledgers wait for the
user to rule or decline. Forced by the first real run, which wrote
statuses to the project tracker as it went and left entries that were
noise historically, and by a `NEEDS_DECISION` ruling that survived
close-out only because an agent happened to restate it.

**Ledgers are deleted at close-out after promotion.** They are scratch
state for one delivery. Before deletion the coordinator keeps only
entries that change later work and writes each as the generic rule
with the incident as one line of evidence, because entries written as
the incident proved impossible to generalise from. Where the cause is
fixable the report names where the fix belongs. The user asked for
both: learnings reused, ledgers gone after delivery.

**Chains run serially and park on questions.** Several stories in one
dispatch run in dependency order, each landing before the next starts.
A `NEEDS_DECISION` parks the story and its dependents; independent
stories continue; the chain stops when nothing runnable is left and
reports every packet at once. The user's first real use was exactly
this: stories that were not parallelisable, dispatched together to
keep the main session small.

**A story added mid-chain waits for the user's go.** A story the
dispatch request did not name is filed and briefed, then shown to the
user in full with what the brief adds and any acceptance line an
implementer would have to interpret. Only it and its dependents wait;
independent stories keep running, and it is not shown again when the
chain stops. This holds when the user picked the option that created
it and for a small structural story: picking an option approves the
direction, not the text. A land-and-file follow-up does not join the
chain, since land and file means later work. Forced by wf-5gs.17
(wf-wcz).

**Pacing lives in the skill, driven by a script, fed by the status
line.** The usage window is readable nowhere but the status line's
stdin JSON, so a status line command writes `~/.claude/usage.json` and
`script/pace.sh` turns it into one of OFF, CONTINUE, PAUSE, or
PAUSE_WEEK. A script rather than prose because the rule has edges (a
stale file, a window dropped after its reset, the weekly window) that
prose gets wrong under compaction and a script gets right every time,
and because it can be tested with fake files. Not a hook: hooks see no
usage data and could only block, not schedule a resume. Not memory:
the coordinator must not have to remember a number. The gate runs
before every spawn and before each story starts, because within one
story the spends are the spawns. Default 95 at the user's request; a
spawn allowed just under it can still use more than the remaining
slice, which the user accepts. Wake-up is a one-shot session cron at
the reset plus a minute, with a background sleep as fallback; neither
survives closing the terminal, and the ledger is the recovery. The
coordinator is the session the human talks to, never a subagent
(decision wf-jdc), so the wake-up it schedules fires where it is
needed.

**The skill knows nothing about beads.** Where rulings and findings
land is the project's decision, found in the project's instructions.
The constant is that decisions flow to the human.

### Alternatives considered

- Adopting superpowers or compound-engineering whole. Rejected: each
  owns brainstorm-to-ship and would fight the workflow's other skills.
- Implementers forbidden from spawning anything, as both frameworks
  do. Rejected for red and green, which produce rather than judge;
  kept for reviewers.
- One red batch, then green. Rejected: the outside-in loop alternates
  layers, so red and green run per layer.
- Pacing as a hook or as memory. Rejected: hooks see no usage data and
  cannot schedule a resume; memory would make the coordinator carry a
  number across compaction.
- Recording rulings in the tracker as they happen. Rejected after the
  first real run: the entries were noise.

### Sources

- obra/superpowers, subagent-driven-development: brief and report
  files, status protocol, fix-round ladder with tier escalation at
  four and a stop at five, the git-ignored ledger for compaction
  recovery, diff packaging for the reviewer.
- EveryInc/compound-engineering-plugin, execution-strategy: worktree
  workers, coordinator inspects the tree before merging.
- anthropics/claude-code plugins/code-review: parallel single-lens
  reviewers, severity filter.
- bjornstack docs/WORKFLOW.md: coordinator does not load tenet content;
  review is heavily parallel; violations define the boundary, not the
  interior.
- bjornstack CLAUDE.md: select findings; layer-review roles with model
  and effort per role; re-review after the last substantive revision.
- bjornstack bead bs-2rf: review dimensions and priority; one builder
  owns TDD decomposition (reconciled above).
- bjornstack bead bs-b9n: strategies loaded as process, not as an
  after-the-fact checklist; informs preloading test-design into the
  producers rather than handing it to reviewers only.
- bjornstack tenets compute-or-coordinate, be-your-name, earned-
  abstraction, fail-early-and-loud, practicality-beats-purity, and
  strategies testing__outside-in-loop, testing__unit, tidy-or-change,
  say-it-once, scrub-on-entry: the green agent's rules and the quality
  lens's flag and skip lists.

Platform facts, confirmed by a throwaway plugin run headlessly with
`--plugin-dir` on Claude Code 2.1.308:

- The Agent tool accepts `plugin:agent` as `subagent_type`.
- `skills:` in agent frontmatter resolves a bare same-plugin name and a
  plugin-qualified name (`workflow:commit-style`).
- PreToolUse input carries `agent_type` as `plugin:agent` and the
  worktree `cwd`; SubagentStop carries the same.
- A worktree subagent's children run in the parent's worktree, and the
  Agent result includes `<worktree>` with path and branch
  (`.claude/worktrees/agent-<id>`, branch `worktree-agent-<id>`).
- Hooks shipped in the plugin's `hooks/hooks.json` fire and block: the
  green agent's write to `foo_test.go` was refused with the guard's
  message, and its write to `foo.go` went through.

## Acceptance (how we judge it)

The skill works if, on a real story in a real repo:

1. The main session's context after a landed story contains no file
   contents from the codebase, only the brief, statuses, findings,
   and packets.
2. The green agent never changes a test: the hook log and the
   implementer's diff checks show zero reverts, or every revert is
   recorded.
3. Every `NEEDS_DECISION` that reached the user carried options and a
   recommendation, and none could have been answered from the brief,
   the ledger, or the project's instructions.
4. Reviewers never see the implementer's reasoning as evidence; a
   finding cites file and line.
5. After compaction mid-story, the coordinator resumes from the ledger
   without asking the user what happened.
6. The merged branch's commits are each structural or behavioural,
   never both, and follow commit-style.

Method: run the skill on two or three stories produced by
story-definition in a small real repo, across the default models, then
inspect the ledger, the hook log, and the main-session transcript
against the six criteria. Count user questions and classify each as
necessary or avoidable. No eval suite exists yet. `script/pace.sh` is
checked against fake usage files for the high, low, just-reset,
weekly, stale, missing, and threshold-100 cases.

Last measured result: none scored. One real chain run, before
e27b987, was not scored against the criteria; it surfaced the two
defects that the close-out rules answer.

## Lessons

- Open, untested: a feature is scoped to the chain's stories sharing
  an epic, so an epic dispatched across several chains (one story per
  chain) gets a quality and security review per chain over that
  chain's slice, and dispatch never reviews the epic's diff as a
  whole. Whether a feature should span dispatches is the user's call.
- The feature-wide review is untested: it needs merges to reach, and
  an eval ends before a merge (CLAUDE.md SKILL TEXT CHANGES). Only the
  non-last story is checked, by majordomo's eval review-non-last-story
  (no quality or security reviewer is spawned). Real use is the check.
- Eval that last regressed: none; there is no eval suite, so the
  ladder's regression run is skipped for this skill.
- Learnings written as the incident cannot be generalised later; write
  the rule, then the incident as one line of evidence.
- Probing hooks: a `--plugin-dir` plugin that shares its name with the
  installed one registers no hooks, and a nested Claude inside the
  sandbox cannot create `~/.claude/plugins/data/<plugin>`, so the hook
  fails before running. Probe with a renamed copy, outside the
  sandbox.

## Open questions

- No eval suite. Rule changes are validated by one-off runs that are
  discarded, and the ladder has no regression run. The cheap suite is
  fixture-based, for the steps the coordinator performs alone: a fake
  project directory with a decision file and `.dispatch/` ledgers,
  one fixture per step (close-out with agent and user rulings, resume
  after compaction, a packet arriving, a chain stop with parked
  stories), each with a few pass checks on the report and on what was
  written to disk. No implementer is spawned. Build it the next time
  a dispatch rule changes.
- Whether `isolation: worktree` on the implementer should branch from
  `HEAD` (`worktree.baseRef: head`) when the user works on a feature
  branch, or always from the default branch. Currently default branch.
- Whether a chain should ever continue past a parked story whose
  dependents are the only ones left, by asking the user then and there
  instead of stopping. Currently it stops.
- Whether the coordinator should triage, or a small triage agent
  should, once findings per round are seen in practice.
- Parallel waves: how to express which stories can run together
  (story-definition already emits `Depends on`), and whether the
  coordinator or a wave agent merges.
- The story-review profile: reviewers run story-definition's handoff
  checklist as adversarial implementers, green is zero open questions,
  landing is filing. Chosen next because a bad story costs a whole
  implementer run. Open: which agent runs it, one reader or several
  lenses.
- Security lens: needs a source and an eval.
