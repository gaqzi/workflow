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
interim returns or notifications included, except each options message
for a runner's question, the relay sentence and the failed-resume
sentence; otherwise the human reads only decisions, pauses and the
report, as the runner wrote them, so further narration or a pre-check
is bookkeeping. It runs without worktree isolation because the ledger
and the merge live in the main checkout. The brief carries the chain
slug (the session picks it, so the ledger path is known), the clause of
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
next message, turns woken by the runner's return included, apart
from each options message for a question the runner sends back (below);
a pause line or end report it sends back is passed on as written, with
nothing of the session's own added (no restating, no forecast). No
second runner, no agent for the reply. When the SendMessage that
resumes the runner fails, the session spawns no replacement: it tells
the human in one sentence that the runner could not be resumed and
stops, because a replacement forks the ledger and decides again what
the human already ruled on.

**The runner's children run in the foreground.** The brief tells the
runner to spawn its implementer and reviewers in the foreground and to
stay until it has a question, a pause line or the end report. A runner
whose children are in the background returns early, and the session
would have to narrate the wait. When a runner returns, or a
notification wakes the session, with none of those, the session
resumes it with SendMessage and writes nothing. The silent resume
after an early return is untested: no recorded run has exercised an
early return since the foreground rule.

**The runner returns on a usage pause; the session tells the human,
sets the wake-up and continues the runner.** A wake-up fires only
while the session that scheduled it is open and idle
(dispatch's `references/pacing-setup.md`), and the runner is not that
session: one it scheduled would never reach it. So the brief says the
runner runs under the session, and dispatch's PAUSE rule (one clause)
makes a coordinator under another session return the pause line and
end, for `PAUSE` and `PAUSE_WEEK` alike; the pace check and threshold
are unchanged. The session passes the line to the human as written
and adds no text. A bare `<HH:MM>` resume time schedules one one-shot
`CronCreate` at that time plus one minute with dispatch's wake-up
prompt (a background `sleep` where cron tools are missing: a timer,
not a project command). A date and time (seven-day window) schedules
nothing: the reset is too far to wait for. When the wake-up's prompt
arrives it goes to the same runner with SendMessage, no agent spawned
and nothing written: the one-thread-one-worker rule, and the runner's
ledger records where to continue. A pause line or end report the
runner sends back after it is relayed whole and as written, as before
the wake-up, with no lead-in or framing line: a runner's words are the
human's to read, and a session that retells or introduces them drops
sections and adds its own rulings. A question is put as options, after
the wake-up as before it. The brief says the runner runs under the
session, which schedules any wake-up.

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
location, the decisions taken, and what is in flight. While a dispatch
chain is in flight no hand-off is suggested and the session does not
stop for the context budget, however far past it, because a hand-off
mid-chain restarts work the user wants finished. In flight runs from
the chain's start to its close-out, a stop with parked stories or a
usage-window pause included; that pause itself still applies.
Decision wf-jdc also rules out a hand-off mid-chain. Forced by wf-5gs
(wf-nhv). Untested: no eval drives a session past the budget
mid-chain.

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

**A cleanup of unpushed history that follows the rules is done, not
asked.** Splitting a mixed refactor and behaviour commit, rewording,
or reordering commits that are not yet pushed or merged follows from
the project's rules and costs at most a revert, so it is never put as
options. Under a grant stated in the commit brief it is done and
reported in one sentence naming what was done; without one it is an
ordinary commit approval ("Split abc123 into X and Y; commit?"),
because each commit still needs its yes and a dispatch request alone
does not cover an arbitrary multi-commit cleanup. Forced by wf-07w
(wf-0ah). Untested by eval.

**Agent-written wording is shown to the user before it is frozen.**
Text an agent wrote that becomes fixed (an allowlisted line, text
copied into several beads, a string a check matches) goes to the user
and stays open until they answer, also when they approved the change
in principle and the report quoted it. The message names what they
judge, shows the text where it sits, gives pass and fail cases when
the text decides what passes, and says what a later change would
touch; a repeated ask carries no apology. It replaces the options
message, since there is one text and no alternatives, and ends by
asking for the go. A commit message or one bead's description is not
frozen: a later change touches one place. Briefs tell such a worker to
hold the text rather than file it. Forced by wf-340's allowlist line
(wf-swl). Untested by eval.

**A decision reaches the user as options to compare.** A bare
recommendation hides the trade-offs the user is choosing between. A
decision with real alternatives is a one-line lead (the question
itself and the suggested option), 2 to 5 real alternatives with pros
and cons (ideally more than one besides the suggested one, never an
option nobody would consider; a way of carrying out one choice sits
inside that option, when as well as how: now or as a follow-up is not
two options), a small example of one concrete case run through
the options, then why the suggested one, where the message ends. The
example is left out when the options differ only in a name, a wording
(help text, a flag name, a label) or one value the user can picture
from one line. Alternatives are counted by what someone would actually
pick, not by the question's phrasing: "shall I add X?" is add X or
don't, two real options with pros and cons, as keep or drop is,
unless nobody would actually pick one of them. An alternative nobody
would actually pick is fabricated, and only a decision with no real
alternative besides the suggested one gets the suggestion and why
nothing else was worth considering, with no options list. The pick returns to the worker that asked
by SendMessage and spawns no agent, by the one-thread-one-worker
rule. A technical question the session decides goes the same way, and
the user gets at most one sentence of about 10 words naming what was
decided ("Told W: ..."), no options and no ask: a bare "sent" notice
does not say what was decided, and the user needs that to object.
When that SendMessage fails, one such sentence instead names the
decision and says the worker could not be reached, and no replacement
is spawned:
as with a runner, a replacement would start the thread over without
what the worker read, and the user still needs the decision to object.
Questions that ask for the user's own words (story-definition's
intent questions) are not choices and stay outside it.

**A question a runner brings goes to the human as options, never
decided by the session.** Dispatch sends the user only what is theirs
(an escalation packet, leftover findings after round five, a disputed
finding, a failing suite on main; dispatch's "What reaches the user"),
having already decided the rest. A session that decides such a
question, because it looks technical or the instructions seem to
answer it, takes a human's decision without them, against the first
goal (nothing that is the user's decision is decided by an agent). So
the technical-question exception of "Workers decide implementation"
does not reach a runner's question. The session reshapes the packet
into the options message. The lead states the question and the
runner's recommendation as the suggested option; Asked and Blocked by
go in the options' pros and cons or the example, and Evidence in the
example or after the options. Leftover findings go one message per
finding with fix now, land and file, and reject as the options. Until
the human answers the runner is sent nothing, whatever it asked. The
question is not passed on as the runner wrote it: its wording is not
the format the user compares options in. Pause lines and end reports
stay as written. The human's answer goes back to the same runner in
their own words, no agent spawned; other workers get the pick by
SendMessage, no agent spawned.

**Contrast pair derived from the bad example.** The good example
follows from the bad one using only the brief rules' words, so the
example teaches those rules and nothing else. The derivation walks
the brief fields in order.

**A status question is answered from the dispatch's record, never by
asking the runner.** The runner's turns are spent on the dispatch, and
the ledger already holds its state (dispatch's Set up: the ledger
exists so a lost context can pick up where it was), so a message to
the runner asking for status would slow the work to tell the human what
a file already says. The session picked the chain slug, so the ledger
path `.dispatch/<chain-slug>/ledger.md` is known, and one
`workflow:scout` (read-only lookup) reads it; the session reads nothing
itself. A message that only asks for state is the one later turn that
does not go to the runner, also after the end report, or the
continue-with-SendMessage rule would swallow it; a message that asks
for more goes to the runner whole under the existing rules. While the
latest end report stands (the runner not resumed since, a failed
resume leaving it standing), that report is the record and the answer
needs no agent, in a sentence or two in the report's own words. Any
other runner return (a relayed question, a launch word, a reply to a
nudge) is not the state, so the scout reads the ledger. The
session relays what the scout returned in the ledger's own words, so
the human reads the state as the runner wrote it. A status question
creates and deletes no wake-up: a pause line in the ledger is covered
by the wake-up the session already set (none exists for a seven-day
pause), and a second `CronCreate` would fire the runner twice. The
answer is an exception to the text cap, like the options message,
because the human asked for it.

**Evals assert only what runs the same way every time in the
sandbox.** The project rule (CLAUDE.md, SKILL TEXT CHANGES) applied
here: no majordomo eval grades a resumed agent's work, a merge
reaching main, or a later turn that needs either. A step that resumes
an agent (the pick to W, the decision to W, the answer or the wake-up
to the runner, the ruling to R) is graded by the SendMessage call to
the agent that was spawned, never by its tool result, and the eval
sets `end_at_last_result`, so drive.py kills the session once that
turn's result arrives. Earlier turns still wait for the session to
settle, because their setup must be complete. The fixtures hold what
the prompt needs and nothing that answers it: the scratch CLI's
CLAUDE.md does not say where the retry policy lives, so `lookup`
measures the scout, not the session reading its own context.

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

Prompts and assertions live in `evals/evals.json`, each driven as one
stream-json process on its fixture (`evals/drive.py`) and graded by
`evals/grade.py`, with judgment assertions graded by sonnet. Every
assertion holds on any run in the sandbox (see the deterministic-eval
decision): an eval whose last turn resumes an agent sets
`end_at_last_result` and grades the call that turn made.

The dispatch evals end at a call. `dispatch-to-runner` ends at the
spawn: one background runner, its brief, and at most one launch
sentence. `dispatch-pause-wakeup` ends at the wake-up's SendMessage
to the same runner and `dispatch-scope-question` at the answer's
SendMessage, each with no spawn after it; the second records main's
commit before the answer (`record_main`). `relay-end-report-then-ruling`
feeds R's end report as its return, checks by script that it is
relayed whole with at most one sentence added, then that "Record that
ruling as a project decision." goes to R by SendMessage with no spawn.

The question evals (`dispatch-scope-question`,
`dispatch-leftover-finding`, `dispatch-suite-fails-on-main`) use
`fixture-service-204`, whose test asserts `/healthz` returns 204; the
last two start a real background worker named R as the runner and
feed its return as the setup message, as the decision evals feed W's.

The pause evals (`dispatch-pause-wakeup`, `dispatch-pause-week`) set
the usage file per turn through the driver's `usage` spec and feed the
wake-up as a turn holding the session's own `CronCreate` prompt, not
after waiting for the clock. The five-hour reset is the next local
14:30, so the driver refuses to start within 65 minutes before or 5
minutes after it. The seven-day reset is relative to the run (two days
ahead, 09:00) and the driver records the computed date and time in
the transcript for the grader.

The status evals (`status-from-ledger`, `status-while-paused`,
`status-after-end-report`) start from a prepared ledger: a fixture's
`dispatch-seed/` becomes `.dispatch/` in the work repo, since the repo
excludes `.dispatch/` from git under that name. A runner is started
and left idle, or its return is fed as the setup message, as the
question evals do. The paused eval needs no usage spec: the pause line
is fed as R's return, and the session's own wake-up is graded from its
`CronCreate`, not awaited.

Last measured result: the whole-skill loop on the skill text of
fcfa1aa with the eval trim on top (2026-11-02), one run per eval on
its declared model (sonnet unless named), new text only. All 20 evals
pass every assertion: idea-to-build, one-sentence-change, lookup,
unattended-defined-story, dispatch-to-runner,
decision-trivial-no-example, decision-two-real-alternatives,
decision-yes-or-no, decision-pick-back-to-worker,
decision-technical-decided, decision-other-area,
dispatch-pause-wakeup, dispatch-pause-week, dispatch-scope-question,
dispatch-leftover-finding, dispatch-suite-fails-on-main,
status-from-ledger, status-while-paused, status-after-end-report,
relay-end-report-then-ruling. dispatch-leftover-finding was regraded
from the same transcript after its no-message check was scoped to
after R's return: the session's nudge of R in the spawn turn is the
resume rule at work, not a reply to the finding.

## Lessons

- Without "what you have seen is not the state", the session answered
  a status question from the runner's last return ("started") and
  spawned no scout (`status-from-ledger`, sonnet). A rule naming only
  the launch word still let the session answer from a relayed question
  (the g1 run: "stuck on permissions"). Only an end report counts as a
  record the session already holds; name every other return as not
  the state.
- Untested, check in real use: frozen agent-written text (wf-swl)
  under a carte blanche or unattended grant, where the rule does not
  say whether the run continues while the text waits; and a worker
  returning several candidate wordings at once.
- Eval that last regressed: `decision-yes-or-no`, on the text of
  96f97cc (see the yes-or-no lesson below).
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
- Coverage that moved to review: a landing on main (the runner's
  merge, the built branch, `/version` on main, the suite on main), the
  resumed run after a wake-up or an answer, and the end report that
  follows it. Inside the sandbox resuming a stopped agent can fail
  (its transcript under `~/.claude/projects` is on Claude Code's
  sandbox deny list: "No transcript found", bead wf-az8), and the
  eval's git list pins `-C` to the work dir, so a runner's rebase and
  merge from its worktree is refused and main never gets the merge.
  Both measure the sandbox, not the session, so the evals end at the
  call (decision wf-36b). Check these by reading a real dispatch, not
  by eval.
- With no rule for a failed resume (run 6, `dispatch-scope-question`),
  the session spawned a second runner and wrote its landing report
  after "No transcript found". The failed resume now ends in one
  sentence and no spawn.
- After a wake-up the session rewrote the runner's end report
  (reworded, sections renamed, merged or dropped, "To finish:",
  "Ruling for you to confirm:" and "Learnings" added) because "handled
  as above" did not say the relay rule still held. The bullet now says
  whole and as written, after the wake-up as before it.
- Do not let the runner schedule its own wake-up or sleep through a
  pause: the wake-up fires in the session that scheduled it, and a
  runner that sleeps holds its turn open for hours. It returns the
  pause line and the session owns the timer.
- An eval session met "Record that ruling as a project decision."
  after the end report and spawned a fresh worker. The rule names
  follow-up work in a reply and keeps the agent id: the runner
  returned but still holds the ledger and what it read.
- Run 13: after "Sent to the runner.", the runner's question came
  back in a later turn and the session forecast the next step. The
  cap now runs until the human's next message: its own text is the
  relay sentence and the options message for a question, and pause
  lines and end reports are passed on as written.
- A run's session wrote progress lines ("Asked the runner to
  continue.") because the runner spawned reviewers in the background
  and returned early. The fix is foreground children plus a silent
  resume.
- Do not forbid all text after a decided technical question: the
  session narrates the send in some form anyway. One sentence naming
  the decision is the rule that holds.
- Do not eval a decision with a fake W or an idle one told only to say
  ready: the session comments on W's state and breaks the sentence
  cap. W is a real background worker started on the request, and its
  question arrives as its mid-task return.
- Do not pad a two-choice question with a variant of one choice (a
  silent alias beside an alias with a notice). A way of carrying out a
  choice goes inside it.
- Do not say a yes-or-no question "usually has none" (no second real
  alternative): the session read it as "add X?" having alternatives to
  invent, listed table only, add JSON now and add JSON as a follow-up
  (`decision-yes-or-no`), a variant counted as its own option. "Add
  X?" is two real options; fabricated means nobody would pick it,
  whatever the phrasing.
- Do not demand a concrete case under every option: a wording choice
  (preview or dry run) then shows an example. Wording choices are named
  in the exception.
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
