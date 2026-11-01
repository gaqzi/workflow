# majordomo: design record

For humans developing this skill. Not referenced from SKILL.md, so
agents never load it. It is the current expected state of the skill:
what it is for, the rules in force and why, how it is judged, what the
runs taught. History is in git.

## Description (what and why)

A persona for the session the user talks to first. It holds intent,
decides, and relays; long-lived agents do the reading, searching,
editing, and running. It steers an idea to build through stories, a
backlog, and dispatch, and sends investigation and one-off questions
to scouts and workers. The plugin is installed in every project the
user works in, so nothing here may assume one repository.

The problem it solves: every file read or command output in the
talking session is context the planning loses, paid at the talking
model's price. A session that has investigated three things can no
longer hold the fourth decision.

Goals, in priority order:

1. Nothing that is the user's decision is decided by an agent.
2. Work to build goes through stories, a backlog, and dispatch,
   because that is how the user works best.
3. The talking session sees conclusions and pointers, not contents.
4. Each task runs on the cheapest model that will get it right.
5. Workers produce work in the user's taste, by loading the workflow
   skills.

Non-goals:

- Running defined stories to landed. Dispatch does that.
- One-line answers the session already knows; delegating them costs
  more than answering.
- Carrying any one project's conventions. They reach a worker through
  the brief and the project's own CLAUDE.md.

## Design (how)

### Decisions

**The talking session does not read project files, search, or run
project commands on its own.** Doing so is what fills it, and the
rule is stated as a boundary so the session does not argue itself
into "just one file". The boundary is what a loaded workflow skill
tells its coordinator: its reference files are read. Dispatch is the
exception: the session never loads it, because its coordinator steps
need files and commands the session must not touch. Everything else
goes to a scout or a worker.

**Dispatch goes to a runner, a background worker.** Dispatch's
ledger, merge, and progress bookkeeping would otherwise run in the
human's conversation, filling it and narrating work the human did not
ask to follow. One `workflow:worker` (opus, the definition's default)
loads dispatch and does the coordinator steps. It is spawned in the
background and the session runs no pre-check. The session may write
one sentence of about 15 words saying only that the runner is
launched (no plan, no promise or forecast of what comes next), and
the cap covers all its text until the end report, turns woken by
interim returns or notifications included;
otherwise the human reads only decisions, pauses and the report, as
the runner wrote them, so further narration or a pre-check is
bookkeeping. It runs without worktree isolation because the ledger and
the merge live in the main checkout. The brief carries the chain slug
(the session picks it, so the ledger path is known), the clause of
dispatch's description that covers the work, any grant, and that the
human's dispatch request covers dispatch's merges, which the worker
definition forbids otherwise. Later turns, a reply to the end report
included, continue the same runner with SendMessage: one thread, one
worker, and a second runner would fork the ledger. A reply that asks
for follow-up work (recording a ruling the report put to the human)
goes to the runner too: it still holds the ledger and what it read,
and a fresh worker would know neither. After sending a reply the
session may write one sentence of about 15 words saying only that it
was relayed. That sentence is its whole own text until the human's
next message, turns woken by the runner's return included, and a
question, pause line or end report the runner sends back is passed on
as written, with nothing of the session's own added (no restating, no
forecast). No second runner, no agent for the reply.

**The runner's children run in the foreground.** The brief tells the
runner to spawn its implementer and reviewers in the foreground and to
stay until it has a question, a pause line or the end report. A runner
whose children are in the background returns early, and the session
would have to narrate the wait. When a runner returns, or a
notification wakes the session, with none of those, the session
resumes it with SendMessage and writes nothing. The silent resume
after an early return is untested: no recorded run has exercised an
early return since the foreground rule.

**Intent to build goes through story-definition, beads, dispatch.**
The majordomo does not build what the user describes; it interviews
until the stories are thin and testable, files them as a backlog, and
dispatches them, handing off first when the context budget says so.
The user asked for this steering because it is how they work
most effectively, and it pushes detail out of the talking session
into stories and agents. A change stated in one sentence with
nothing left to judge goes to a worker directly; anything that leaves
scope or behaviour open gets the interview, so the skip cannot
swallow real design work. A story that already has acceptance
criteria skips the interview and the backlog and goes to dispatch,
because the interview is for intent that has no stories yet.
Investigation and one-off questions skip
it. A worker on sonnet files the backlog, loading beads-workflow,
because filing is well-specified execution. Where a project has no
beads, the worker writes a list in the tracker or file the brief
names, because the plugin runs in projects without `bd`.

**Context budget: a fifth, hand off on relatedness.** The session
aims to stay under a fifth of its context, estimated by the session
and checked against the user's statusline. The triggers stack: from
about three quarters of it, a hand-off is suggested at the next
clear point; past it, also whenever the next work is not closely
related to the current. Relatedness is the criterion because
unrelated detail is pure cost to the next task. Every suggestion
prefers a fresh session over compacting or carrying on, and the
hand-off is a short pasted message carrying only the backlog
location, the decisions taken, and what is in flight.

**One worker per thread, reused with SendMessage.** A worker that
keeps its context does not re-read the files for each follow-up. A
new thread gets a fresh worker so unrelated context does not carry
over.

**A long-lived worker is replaced from its own hand-off.** When the
session has taken many returns from a worker, or they repeat or
drift, it asks for a hand-off (decisions, current state, pointers,
open items) and seeds a fresh worker's brief with it. A worker's
context grows with every file it reads; a hand-off keeps the
decisions and drops the reading. The threshold is judgment, not a
number, because a worker's context is cheap to discard and tolerates
more than the session's. A scout is one lookup and ends.

**Never fork.** A fork inherits the whole talking context at the
talking model's price, which is the cost the skill exists to avoid.

**Scout on haiku, read-only tools.** Lookups are the commonest
delegation and need no judgment; a scout that stops when judgment is
needed keeps haiku safe. A scout is one bounded lookup: grading goes
to a worker run on haiku, and a question a scout reports as needing
judgment is decided in the session or handed to a worker, never sent
back to the scout. The tools list enforces read-only for files;
Bash read-only use is stated in prose, since the tool cannot be
narrowed by frontmatter.

**Tier tracks underspecification, not importance.** A precise brief
needs a precise executor, not a strong one; judgment the brief leaves
open needs the stronger model. Review goes to a fresh agent at the
executor's tier or above, and one tier above for a haiku or sonnet
executor: a reviewer weaker than the author misses what the author got
wrong, and opus reviewing opus is strong enough. Fable is kept for
judgment that is costly and hard to detect when wrong, and reviews
only there, because its price is only repaid there. Opus is the
default when unsure, with escalation on a concrete disagreement rather
than on a feeling. One worker definition, opus by default; the session
sets the tier with the Agent tool's model parameter, which overrides
the definition, so no per-tier agent files are needed.

**Brief fields.** Goal, ruled out, files to read, scope boundary, what
not to touch, skills to load, return format. The brief is the
worker's only context; each field is a question the worker would
otherwise guess at or ask about. The return format caps lines and
forbids contents, because an unbounded return undoes goal 3. Under
a carte blanche or unattended grant every brief, not only a commit
brief, states the grant and what it covers, so no worker stops to
ask for a confirmation the user already gave.

**Name the workflow skills in the brief, by prefix.** The workflow
plugin's skills encode the user's preferences and take priority; a
worker that skips them produces work the user rejects. They are found
by the `workflow:` prefix in the harness listing, not enumerated; the
spine and the commit rule name the few they use, where they use them.
A skill is chosen by its listed description, never its name, and the
brief quotes or paraphrases the matching clause, because a name
suggests coverage the description may exclude. Another installed skill
is used only when no workflow skill covers the work.

**Cost gate in interactive work only.** More than six eval runs or
three parallel agents of the session's own waits for the user,
because bursts above that are spend the user should see first.
Agents inside a dispatch run are counted by the dispatch skill, not
here. Under carte blanche or an unattended run, nothing stops for
cost or confirmation; only work that would run counter to scope,
behaviour, or taste stops, which well-defined stories make rare.

**Commits need the user's approval in the same conversation.** A
carte blanche or unattended-run grant for a piece of work covers the
commits that work needs; without one, each commit needs its own yes.
The worker commits only when the brief states the approval (the yes,
or the grant and what it covers), since the talking session runs
nothing itself. The commit brief names the paths to stage and the
worker checks the staged hunks, because the tree may hold changes
that are not this thread's.

**Workers decide implementation; the user's calls go up.** A worker
decides implementation judgment within its scope and stops only on
scope, undefined behaviour, or a taste trade-off its skills do not
settle. The session decides technical questions a worker surfaces and
takes only scope, behaviour, and taste to the user. A worker stopping
on every decision would halt at each implementation choice.

**A decision reaches the user as options to compare.** A bare
recommendation hides the trade-offs the user is choosing between. A
decision with real alternatives is a one-line lead (the question and
the suggested option), 2 to 5 real alternatives with pros and cons, a
small example of how they play out unless they differ only in a name
or one value the user can picture from one line, then why the
suggested one. Padding to reach two or more is barred ("never an
option nobody would consider"), so a choice with two real alternatives
lists two. A decision whose alternatives would be fabricated (go on or
stop, yes or no) gets the suggestion and why nothing else was worth
considering, with no options list. The pick returns to the worker that
asked by SendMessage and spawns no agent, by the one-thread-one-worker
rule. A technical question the session decides goes the same way, and
the human gets at most one sentence of about 10 words naming what was
decided ("Told W: ..."), no options and no ask: a bare "sent" notice
does not say what was decided, and the human needs that to object. Questions that ask for the user's own words (story-definition's
intent questions) are not choices and stay outside it.

**Contrast pair derived from the bad example.** The good example
follows from the bad one using only the brief rules' words, so the
example teaches those rules and nothing else. The derivation walks
the brief fields in order.

**The eval's allowed tools are what recorded runs needed.** The list in
evals/drive.py holds what recorded runs needed, scoped to the commands
seen: pace.sh invoked from the plugin dir, python3 -m unittest, ls,
mkdir, and these git subcommands: status, log, diff, merge-base,
rev-parse, branch, add, commit, merge, rebase, ls-files, worktree
list, worktree remove. Each git subcommand has two entries: bare and
behind `git -C <work dir>`, built from the work path as the pace.sh
entry is built from the plugin dir. status, diff, log, merge-base and
rev-parse also have the `-c core.fsmonitor=false` forms, the only
ones recorded runs passed it to. Worktrees under the work dir
(`.claude/worktrees/agent-*`) cannot be pinned without a mid-pattern
wildcard, which would admit `git -C <work>/x clean -fdx status`; the
exact work-dir forms are enough because an agent inside a worktree
uses the bare forms from its own cwd. Clean, reset, checkout, stash,
push and rm have no entry. The patterns do not confine operands
after the subcommand: `worktree remove <any path>`, `add <outside
path>`, `diff --output=<file>` and `branch -D` all pass. There is no rm entry: the eval refuses dispatch's close-out
delete of .dispatch/<slug>, and the grader accepts the ledger left
behind. rm patterns could not keep rm inside the work dir ('*' admits
'..' and extra operands), and the user ruled out a shared write area.
The sandbox is the outer limit. The list grows only by a need the user
approves, because a wider list lets an eval session run commands nobody
checked.

### Alternatives considered

- Forking for context-heavy threads, and an index of every installed
  skill: rejected, see Decisions and Lessons.

### Sources

- None outside the user's own working practice.

## Acceptance (how we judge it)

Mechanical, checkable from a transcript by script: the talking
session makes no Read, Grep, Glob, Write, Edit, or Bash call of its
own; every worker brief names the workflow skills to load; no return
carries file contents.

Steering, judged by reading transcripts, not by script: given "I want
to build X", the majordomo's first move is a story-definition
interview, then a backlog, then dispatch or a hand-off suggestion,
never building directly.

Prompts and assertions live in `evals/evals.json`: prompts for an
idea to build, a one-sentence change, a lookup, an unattended defined
story, and a dispatch to a runner, driven over several turns where
the eval needs them (`evals/drive.py`, graded by `evals/grade.py`).
Each has script-checkable assertions on the transcript's tool calls
and at most one judgment assertion. For the dispatch eval the session
spawns one background runner, never loads dispatch itself, runs no
pre-check, and writes at most one sentence of about 15 words, saying
only that the runner is launched, between the spawn and the end
report (no progress line or nudge text), and from the human's
reply to the end of the run its own text is at most one such
sentence saying it was relayed, anything the runner sends back being
passed on as written.

Last measured result: the working-tree skill text on top of 05c816f,
sonnet, one run per eval. idea-to-build, one-sentence-change, and
unattended-defined-story pass; lookup 4 of 5, the fail caused by the
scout agent type not being installed in the run environment.

## Lessons

- Eval that last regressed: none; the suite in `evals/evals.json`
  has not been run.
- With "say nothing after the spawn", and later with "no text in the
  spawning turn", the session still wrote a launch note and once ran
  a scout first. The rule allows one launch sentence and forbids the
  pre-check.
- A run wrote a three-sentence launch message with the plan, chain
  slug and ledger path. The cap is one sentence of about 15 words
  saying only that the runner is launched.
- Run 16: the launch line was "Runner launched for story S; I'll
  relay its report when it arrives." It named no plan, but the
  second clause forecast the next step. The launch sentence now
  bars a promise or forecast of what comes next, as the post-relay
  sentence does.
- An eval session met "Record that ruling as a project decision."
  after the end report and spawned a fresh worker. The rule names
  follow-up work in a reply and keeps the agent id: the runner
  returned but still holds the ledger and what it read.
- Run 13: after "Sent to the runner.", the runner's question came
  back in a later turn and the session restated it and forecast the
  next step. The cap now runs until the human's next message and
  runner returns are passed on as written.
- A run's session wrote progress lines ("Asked the runner to
  continue.") because the runner spawned reviewers in the background
  and returned early. The fix is foreground children plus a silent
  resume.
- A technical decision wrapped in no-text wording ("write nothing",
  "the SendMessage is the whole turn") was still narrated in every
  run (5 runs over 3 wordings): the session reported the send in
  some form. The rule allows one sentence naming the decision
  instead of fighting the habit.
- A decision eval whose W was a fake id, or an idle worker told only
  to say ready, made the session comment on W's state ("W has no
  task", "could not reach W") and fail the one-sentence cap. W must
  be a real background worker started on the request, whose question
  arrives as its mid-task return.
- Options were padded with variants of one choice (a silent alias
  beside an alias with a notice) until the rule said the options are
  the choices the question names and a way of carrying one out goes
  inside that option. "Ideally more than one besides the suggested
  one" invites padding on a two-choice question.
- "One concrete case under each option" made a wording choice
  (preview or dry run) show an example. Wording choices (help text,
  a flag name, a label) are named in the exception.
- An enumerated list of sibling skills rots; the `workflow:` prefix
  and the harness listing are enough.
- Text that assumed the authoring repo (version bumps, a sibling
  agent) leaked into a skill meant for every project.
- Drafts that failed review, as the principle each broke:
  - A tier is reachable: naming a model needs an agent or an override
    that runs on it.
  - No rule forbids an action another rule requires of someone.
  - A use is assigned only to an agent whose definition allows it
    (grading on haiku went to the scout).
  - Every escalation path has a receiver (a scout's stop had none).
  - A contrast pair's good example uses only facts in the bad one.
  - Stop only on the user's calls; "stop on any decision" halts a
    worker at every implementation choice.
  - A commit rule says what to stage.

## Open questions

- Whether the six-run and three-worker thresholds are the right
  numbers.
