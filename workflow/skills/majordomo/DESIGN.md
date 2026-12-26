# majordomo: design record

For humans developing this skill. Not referenced from SKILL.md, so
agents never load it. It is the current expected state of the skill:
what it is for, the rules in force and why, how it is judged, what the
runs taught. History is in git.

## Description (what and why)

A persona for the session the user talks to first. It holds intent,
decides, and relays; long-lived agents do the reading, searching,
editing, and running. It steers an idea to build through stories, a
backlog, and dispatch, and sends investigation and one-off questions to
scouts and workers. The plugin is installed in every project the user
works in, so nothing here may assume one repository.

The problem it solves: every file read or command output in the talking
session is context the planning loses, paid at the talking model's
price. A session that has investigated three things can no longer hold
the fourth decision.

Goals, in priority order:

1. Nothing that is the user's decision is decided by an agent.
2. Work to build goes through stories, a backlog, and dispatch, because
   that is how the user works best.
3. The talking session sees conclusions and pointers, not contents.
4. Each task runs on the cheapest model that will get it right.
5. Workers produce work in the user's taste, by loading the workflow
   skills.

Non-goals:

- Running defined stories to landed. Dispatch does that.
- One-line answers the session already knows; delegating them costs more
  than answering.
- Carrying any one project's conventions. They reach a worker through
  the brief and the project's own CLAUDE.md.

## Design (how)

### Decisions

**The talking session does not read project files, search, or run
project commands on its own.** Doing so is what fills it, and the rule
is stated as a boundary so the session does not argue itself into "just
one file". The boundary is what a loaded workflow skill tells its
coordinator: its reference files are read, and a dispatch's coordinator
steps (ledger, briefs, pace.sh, the diff, the landing, the suite on
main) are done with the files and commands they need, as is landing an
isolated worker's branch (see Commits). Feedback's filing is another
named exception: the session runs its steps itself, both the `bd -C`
calls to the target repo outside the current directory and its
project-side steps (reads of the project's `CLAUDE.md`,
`.beads/metadata.json` and `.beads/workflow-project-areas.json`, the
append to the project's decisions file, a plain `bd create` in the
project). Only the session holds the pushbacks, so no worker brief is
shorter than doing it. Writing the asks file is one too (wf-nerk): the
text in it is the session's own message to the user, so a worker writing
it would only copy it back. What a worker returns for the user to see, a
text to approve or a quoted excerpt, passes through the session as
returned. Answering a status question about a dispatcher-run epic,
routing the human's answer to one of its listed questions, holding one
for other work, landing one and resuming one run the skill's
`script/dispatch-status` and, for landing and resume, read the ledger at
the path it prints, the same way; answering, holding, landing and
resuming also run `claude respawn` to restore a stopped dispatcher.
Before a start or a restore of a dispatcher the session runs
`git status --porcelain` in the main checkout (wf-r03q.4). Everything
else goes to a scout or a worker.

**A request to dispatch an epic runs in a dispatcher session.** For it
the session does not load `bjornstack:dispatch` and does not coordinate
it. It starts a background Claude session per epic, named
`dispatcher-<epic-id>` (a display name only), with
`cd <project> && claude --bg --permission-mode <mode> --settings '{"worktree":{"baseRef":"head"}}' -n dispatcher-<epic-id> "/bjornstack:dispatch <epic-id> as dispatcher"`,
and addresses it by its socket, `dispatch-status address <session-id>`
(wf-zv2z), the session id being the one `claude --bg` prints. The
setting makes the worktree of each story's isolated implementer start at
the dispatcher's feature worktree head (wf-r03q.4); a launch that exits
non-zero or refuses `--settings` starts nothing else and is not retried
without it, since a retry would run a dispatcher whose stories start at
the remote's main. The dispatcher holds the ledger, briefs, pacing,
spawns and merges, so this context carries none of the dispatch's
bookkeeping. An opening cross-session message gives the dispatcher its
own session id and names this session as the address for its notices and
replies; the dispatcher records the id in `status`. The address is
separate: `dispatch-status address <session-id> --wait 10` gives the
target of the opening message and of the send right after a
`claude respawn` restore (the socket may not exist yet); a failure ends
the turn with one sentence, nothing sent, and no "dispatcher started"
line. The start costs the human one permission prompt because the
sandbox blocks `claude --bg`; that is accepted and recorded, not worked
around, and a refusal ends the start with one sentence. Only the
readiness worker (wf-7ad) precedes the start; dispatch's own checks run
in the dispatcher. Routing keys on the type the readiness worker reports
(epic or not), not on the session's own reading of the bead. The start
prompt carries the dispatcher marker (dispatch's DESIGN.md holds the
rule).

**A dispatcher runs in its coordinator's permission mode (wf-pjhy).**
`<mode>` is the session's own mode from its harness context, never a
fixed value. Claude Code holds a cross-session message between sessions
in different permission modes until someone approves it, and a
background session has no one to approve, so the hold expires
undelivered and the dispatcher never learns its session id or its
coordinator's address. Only `auto`, `dontAsk` and `bypassPermissions`
let a dispatcher run unattended; a session in `plan`, `manual`,
`default` or `acceptEdits`, or one that cannot name its mode, starts
nothing and says so in one fixed message. A restore compares the stopped
dispatcher's start mode (`dispatch-status start-mode`, read from
`respawnFlags` in its job record) with the session's: the same mode
restores with `claude respawn`; another mode or none starts a new
dispatcher from the ledger, since `claude respawn` takes no permission
mode.

**Majordomo knows a dispatcher only through a written contract.**
`references/dispatch-contract.md` lists where a dispatch's ledger
directory sits, its `status`, `questions.md`, `calls.md` and
`long-commands` files, and the exact first line of every message between
majordomo and a dispatcher. SKILL.md points at it, never at dispatch's
SKILL.md, for those, so dispatch can move out of this plugin while
majordomo stays. The contract records the interface dispatch and
`dispatch-status` use; it changes nothing they do.

**SKILL.md holds what every turn needs; text for one phase lives in
`references/`, each file loaded by one pointer (wf-1ibn).** The
coordinator session loads SKILL.md whole and its own budget is a fifth
of its context, so the target is 8,000 words (wf-wxx3). Nine files hold
text only a phase needs: `dispatcher.md` (the steps of an epic run by a
dispatcher), `landing.md`, `dispatch-session.md` (a dispatch coordinated
in this session), `ruling-beads.md`, `example.md`, `agent-pushback.md`,
`readiness-brief.md`, `findings-and-handoff.md` and `change-map.md`;
`dispatch-contract.md`'s `calls.md` section holds the calls layout. Each
reference's body is the earlier text unchanged, except the P12 rewrite
in `dispatcher.md` and the edits that replace an "above" or "below"
pointing into SKILL.md with the name of its target. SKILL.md carries one
pointer per reference that names its trigger event and the file with an
imperative ("read ... and follow it"), and a stub carries no command, no
message string and no rule of its own, so a pointer the session misses
fails loudly instead of leaving a half-rule behind. Three sentences stay
inline, each for its reason:

- The sentence that a dispatcher-run epic lands only on the human's
  explicit yes: no other sign-off lands it, so a session that misses the
  pointer must still know it.

- The sentence that a dispatch request signs off a coordinated
  dispatch's landing stays in "Commits", because that dispatch never
  loads `dispatcher.md`.

- The prohibition in "Decisions", naming no file, that a question
  dispatch or a dispatcher sends up is never decided except as that
  reference says: it guards a session that misses the pointer.

Every pointer's trigger names events, never a phase or time window,
since a session already inside a phase (an eval that starts
mid-dispatch, a session after compaction) never meets a phase start; the
`dispatch-session.md` pointer lists the events it covers, a dispatcher's
question and the human's reply to a final report among them. Two
duplicates were merged rather than moved: the 40-line diff rule is
stated once, in `landing.md`, and the other places point at "Commits";
worker.md's own statements (the `## Assumed, unchecked, cut` section,
committing only on the thread's branch, the return format, staging) are
no longer repeated in "Briefing" and "Model tiers". `dispatcher.md` is
unevaluated, since no eval drives a dispatcher-run epic; real use checks
it.

**Majordomo checks the main checkout before it starts or restores a
dispatcher (wf-r03q.4).** A dispatcher stands in its feature worktree,
and the harness refuses its `git -C <main checkout> status`, so
dispatch's per-story check of the user's uncommitted changes cannot run
there; the user: "majordomo does checks on main". The check runs once,
before a start or a restore, with `git status --porcelain`. A scout
decides which changed paths lie in the directories of the epic's open
stories (the project's area map, else the directories of the files the
stories' beads name), so this session reads no project file. A change
there goes to the human with a recommendation and the start or restore
waits; any other is one line. It commits, stashes or discards nothing. A
dispatch run in this session keeps the per-story check.

**Dispatch is coordinated from this session for any request other than
dispatching an epic (decision wf-jdc).** The session loads
`bjornstack:dispatch` and does its coordinator steps itself: ledger,
briefs, pacing, spawns, merges and close-out. No `workflow:worker` runs
it. A coordinator run as a subagent is forced to hand back while its
children run and is then resumed by id, which fails in the sandbox ("No
transcript found"), while the implementer's reports reach this session
anyway. Here notifications arrive directly and nothing has to be resumed
to keep the chain going. The cost is the dispatch's bookkeeping in this
context, which is why dispatch keeps it small (statuses, report paths,
findings) and why no hand-off is suggested while a story is in flight.
Commits to dispatch's branches need no yes and the dispatch request
signs off the landing steps (see Commits). Only the readiness worker
(wf-7ad) precedes loading dispatch; its own checks run after. Dispatch's
implementer and reviewer briefs follow dispatch's template, not the
brief fields below, so the implementer is not told to leave commits
alone.

**A failed implementer resume spawns no replacement.** When the
SendMessage that resumes an implementer fails, the session tells the
human in one sentence which story could not be resumed, and that story
waits for their answer while independent stories keep running, as a
story added mid-chain does, and the chain is not closed out until they
answer. A replacement implementer would start the story over without
what the first one read and decided, in a worktree it did not build. The
one exception is dispatch's, for a dispatcher session: an implementer
lost with its stopped session ("No transcript found") is replaced on a
fix brief when its worktree is clean and its story ledger has a line for
the step in flight, since the fresh one then starts from a complete
record. Decision wf-yiz.

**The user's pick is recorded as a ruling bead by the session, before it
is acted on.** Searching earlier rulings only helps if they were kept
(the user: "I feel I am answering too many questions right now, where
the agent's suggestion is already aligned with me most of the time").
The session runs `bd create` then `bd close` right after a pick, for a
question that did not come from a dispatch (close-out records those); a
project without beads records nothing. It is a listed exception to the
no-commands rule, as feedback's filing is (the user approved it
2026-11-20). No approval message: one bead's description is not frozen
text and holds no agent wording. A refused bead is listed in the next
message, not retried. User text reaches bd through a file, never the
shell: the description is written to the scratchpad with the Write tool
and passed as `--body-file`; only the title goes on the command line,
through a quoted heredoc (as feedback does). Only the user's own answer
is recorded, a pick of the suggested option included, since that is the
case the user wanted searchable; never a call, a landing yes with or
without an amendment (feedback's capture files the amendment), or an
agent's ruling the user agreed to in reply to a final report. A pick is
recorded only when it would settle a later question that no story
acceptance, decision or CLAUDE.md will hold, and a pick that becomes a
standing rule is put to the user as text for where agents load it: the
user found the recorded rulings spurious and wanted them folded where
they are read (wf-zeiu; user approved 2026-11-24, ruling wf-axbw). Cases
the user gives for such a rule, a story or an acceptance are examples,
not a requirement or a closed list, unless they say they are the only
ones allowed, and words that leave it open are asked before the text is
frozen: a built rule made the user's three cases a closed list ("the 3
cases aren't exhaustive, they're examples of what is allowed",
bjornstack bs-7bac), and a story made an example the requirement ("it
was an example of why technical skeleton might balloon ... so don't
overfit", bjornstack bs-hye). The search before an options message is a
listed exception too, since the session decides from it whether to ask.
The label is trusted by convention.

**A confirmed ruling is recorded by a worker, its text held.** When the
human confirms a ruling from the final report, which covers only an
agent's ruling and a project decision the user asks for and its record
(dispatch's Closing out), it goes where the project's instructions
record decisions. Where they name none, the final report and the human's
reply are the record, as dispatch says, and nothing is posted or
spawned. Otherwise a `workflow:worker` writes it, not the session:
writing a decision record is not a coordinator step. The brief names the
record from the project's instructions and tells the worker to hold the
text, which goes to the human as frozen text before it is filed, since a
decision is read by later work.

**During a dispatch only a turn's last message is shaped.** From loading
dispatch until its final report, the last message of each turn is the
message the turn requires (what dispatch's "What reaches the user"
lists, anything else dispatch says to tell the user, the failed-resume
sentence, a status answer, a possible-stall report) or, with none, one
line `<story>: <state>`, plus at most one `Note: …` line for something
the user would not otherwise learn (a refusal, a choice made where the
story left one open, a prescribed step that was skipped), and nothing
else: no forecast, plan, path, branch name or restatement. A turn is all
text between one human message or wake-up prompt and the next, across
tool calls. Messages earlier in the turn are not held to it: the user
reads the last one, and a cap on all of a turn's text, one sentence of
about 15 words, was broken in four evals by setup and progress notes
between tool calls. A shape of lines can be checked by script where a
word count over a turn could not, and the Note line keeps the facts that
otherwise went out only in those notes. The rule starts at the load, not
at the first spawn, so setup, the pace check and an early pause are
covered.

A pause line goes out verbatim, as dispatch writes it, as the turn's
last message, and the wake-up dispatch calls for is this session's, so
it fires where the chain runs. A story added mid-chain is shown in the
frozen-text message's form, recommendation first, and waits for the go,
as dispatch's Chains section requires (wf-wcz); one bead's description
is otherwise not frozen text.

**Intent to build goes through story-definition, beads, dispatch.** The
majordomo does not build what the user describes; it interviews until
the stories are thin and testable, files them as a backlog, and
dispatches them, handing off first when the context budget says so. The
interview is bjornstack's story-definition: workflow no longer ships
one, so the owner installs bjornstack beside workflow and has one
story-definition to load. The user asked for this steering because it is
how they work most effectively, and it pushes detail out of the talking
session into stories and agents. A change stated in one sentence with
nothing left to judge goes to a worker directly; anything that leaves
scope or behaviour open gets the interview, so the skip cannot swallow
real design work. A story that already has acceptance criteria skips the
interview and the backlog and goes to dispatch, because the interview is
for intent that has no stories yet. A standalone story, one bead with no
epic, whose text shows that every file it changes is skill text
(SKILL.md, agents/*.md, a skill's references/*.md, its DESIGN.md or
README) goes to a worker instead, which makes and validates it as the
project's instructions say: the dispatch loop adds cost and catches
nothing more for skill text (decision wf-6r7; story wf-a9j; untested by
eval). A story naming no files goes to dispatch, matching dispatch's own
check, since the session reads no files to guess. A story of an epic
goes to dispatch with its epic even when it changes only skill text,
because features land through dispatch and the quick route is for small
single beads; a story that also changes scripts, tests or other code
goes to dispatch whole. The worker is spawned only on the human's go to
build that story (a story the session filed, at step 3; a story the
human named, where "build" is that go, decision wf-6r7), because the
human approves each build before it starts (the human's ruling on
wf-a9j). A request naming a story is checked for readiness (below); a
ready standalone skill-text story then goes to a worker at once, any
other ready story loads dispatch, and dispatch's own first check still
stops a standalone skill-text story that reaches it some other way.
Readiness (wf-7ad): no worker for the change, scout for the change or
dispatch starts on a bead that carries `triage` or whose acceptance is
empty or leaves behaviour open, or whose description gives no why. A
story with acceptance that the user gives in their message, or in a file
outside the project's store, is first recorded in that store (beads
where the project has them, otherwise its tracker or the file it names)
by a sonnet worker, with the user's why in their words, and then checked
and worked on like any bead (wf-ga3, decision wf-m75), because the user
wants a record of why each thing is built, and not every project uses
beads ("recorded in the project's store and then worked on, since we
don't always use beads (even if mostly)"). A story without a why is not
started under any grant: the session suggests a why it can derive from
the conversation, in one line for a yes, or asks for one, and
`Why: not given.` counts as none. The user ruled it ("we refuse to do
the work until we get a why, the human will adjust to always giving one.
if you can derive a why from the session suggest that as the one so the
human can just say yes"), because "archeology and trying to understand
why something exists in 6mon will thank us for having a why somewhere".
No agent records a why the human has not given or confirmed, since an
invented one records nothing. The why is kept whole: what the user would
see, avoid or gain stays in it, in their words, and only the user's
leave shortens the rest (wf-8thk), because a why recorded as "I'll go
crazy" kept the feeling and dropped the reason; the user gave the fuller
"I'll go crazy from seeing all the narrating and executed commands that
I don't care about" (wf-h8at). story-definition's Goal phase gets the
same line in bjornstack (bs-onuf). Each committing brief, a worker's or
dispatch's implementer's, carries the why so it reaches every commit
message; with the why required before work starts, no gate at landing is
needed. A `workflow:worker` makes the check, not a scout and not the
session: judging whether acceptance leaves behaviour open is judgment,
the scout is a haiku lookup that quotes at most a line, and the session
reads no contents (the human's ruling, 2026-11-03). If the bead is not
ready that same worker loads story-definition and returns what is
missing with its suggested questions and acceptance in one report; the
session keeps it (SendMessage) for the rest of the definition. Its first
brief already says it edits nothing until the human approves the
acceptance or why, then writes exactly that, since a worker first
briefed read-only refused the approved write (wf-w40t; user approved
2026-11-24, ruling wf-axbw). It writes the acceptance and removes
`triage` in the same `bd update` (wf-7ad Q1); no agent removes it on its
own judgment. The reply names what is missing and offers the interview.
"Build" on a named ready standalone skill-text story is the go: the
session starts the worker at once and does not load dispatch first (the
human's ruling, carried by decision wf-6r7). Evidence: in a triage of
ready beads the session called wf-q6b, wf-429 and wf-0hw ready and
spawned workers though none had acceptance; the worker route had no
check, since dispatch's check (dispatch SKILL.md) is reached only by
code stories. The readiness worker also runs story-definition's
checklist item on decisions and tenets over the bead, reading its files
as on main, and a mechanism that clashes with a decision or tenet the
bead does not name makes it not ready (wf-3qvf), because the user does
not want dispatch to come back with questions that were, or should have
been, settled already; in wf-3srb and wf-z6wn such clashes reached the
human only after review. A suggested acceptance that rests on a recorded
decision copies the rule's text from it, citing the decision's id as its
source, and asks for no new decision holding it (wf-z6ix), because a
story should still show the premise it was written on if the decision
later changes; the user: "a copied decision makes sense when dealing
with beads and similar (with a reference of where it was copied)
_because_ if the thing it points to changes the premise of _this_ make
change, but it was true when it was written". The worker points at the
item rather than restating it, so the rule lives in one place;
dispatch's own pre-dispatch check adds no decision check (the user:
"it'd be wasteful"). `triage` marks a bead not yet through definition
(it is not put on one that has been); feedback and project-setup apply
it to new items. Investigation and one-off questions skip the flow. A
worker on sonnet files the backlog, loading beads-workflow, because
filing is well-specified execution. Where a project has no beads, the
worker writes a list in the tracker or file the brief names, because the
plugin runs in projects without `bd`. The user approves a new backlog
first as its story sentences alone, one line each under its epic; once
they approve, agents write the acceptance and the user sees only the
calls taken, with a story's detail only where a call needs their
judgment. The owner approved this text word for word in the docket
session, so the user judges what is built before spending review on
acceptance detail. It stays under the asks file rule, since given a
review file with a "Draft: <path>" per story the user said "this was
supposed to be opened in a review itself, reading like this and not
getting the files makes it hard to work with" (wf-6l84), and an ask
gives no path as the way to see a text (wf-nerk). Story drafts written
during planning go to `tmp/stories/` in the project, not the session
scratchpad, so the user opens them from their editor under a short path;
the worker that writes them adds `tmp/` to the project's `.gitignore`
when git does not already ignore it, so drafts are never committed
(wf-1mu.6, user ruling from wf-lqb). The worker that files them deletes
each draft it filed in the same step and leaves the drafts not yet
filed, so the folder shows the user only what is new (wf-2zs, user
ruling). All three untested by eval.

**Context budget: a fifth, hand off on relatedness.** The session aims
to stay under a fifth of its context, estimated by the session and
checked against the user's statusline. The triggers stack: from about
three quarters of it, a hand-off is suggested at the next clear point;
past it, also whenever the next work is not closely related to the
current. Relatedness is the criterion because unrelated detail is pure
cost to the next task. Every suggestion prefers a fresh session over
compacting or carrying on, and the hand-off is a short pasted message
carrying only what the next session cannot load itself: the backlog
location, the decisions taken that no bead records, and what is in
flight. It leaves out the PRIME block that bd prime injects, CLAUDE.md
and what a bead records, names a bead by its id and title (the user
reads the pasted message) and past work by its bead or commit, never
"this session" or "now", which the fresh session reads as itself
(wf-crti, wf-qk3m: "*this session* seems to talk about *now* and not the
fresh slate that will receive this text"), keeps what no bead records of
what is in flight (a worktree path), and is drafted with the suggestion,
without asking first (wf-h752.4, evidence: a reference bd prime injects
anyway was carried over). An open ask is put in the session, never
carried (the user, c18: "putting asks into the handoff is a bad call").
When nothing is in flight, no worktree is kept and the backlog and every
decision are in beads, there is no hand-off and the closing message says
"Nothing to hand off", because a hand-off repeating what beads record
reads as unfinished work (wf-swzv, wf-ea3i: "that handoff, there's
nothing to do? why make a handoff?"). Checked by one run of wf-ea3i's
prompt. Before suggesting a hand-off the session finishes each approved
landing, push or story field update and gets each unapproved ready
landing asked and answered first, so the next session does not start on
quick unfinished work (wf-tfce, wf-llpl: "why restart with unfinished
work that should be quick to finish?"); only steps that need no new yes
are finished, as the readiness review narrowed it. Checked by one run of
wf-llpl's prompt. Untested by eval. While a story of a dispatch chain is
in flight no hand-off is suggested and the session does not stop for the
context budget, however far past it, because a hand-off then restarts
work the user wants finished; that also holds while the story is parked,
since its implementer can be resumed only from the session that spawned
it. A story is in flight from its implementer's spawn until it lands on
the feature branch, and the feature review counts as one, from its
reviewers' spawn until the feature lands on main; the usage-window pause
still applies, and a wake-up it set dies with the session, so the fresh
session's dispatch re-checks pacing and sets its own. At a story
boundary, with every started story landed and none in flight, a hand-off
may be suggested mid-chain: nothing is lost because the chain ledger
holds the state. When the session coordinates the dispatch, the hand-off
message names the ledger's path so the fresh session loads dispatch and
continues the chain. An epic dispatched over several chains (dispatch,
wf-5xw) would otherwise keep one session past its budget. Forced by
wf-5gs (wf-nhv) and wf-5xw. Untested: no eval drives a session past the
budget mid-chain. At "land the plane" the hand-off comes once, last, in
the closing message, because a hand-off drafted mid-close left the user
lost about what still needed them (wf-knrm, ruling wf-axbw). It carries
no open ask: the user, "putting asks into the handoff is a bad call
because it forces me to address it in a fresh sessoin that doesn't have
your context" (wf-9hk7).

**One worker per thread, reused with SendMessage.** A worker that keeps
its context does not re-read the files for each follow-up. A new thread
gets a fresh worker so unrelated context does not carry over.

**A long-lived worker is replaced from its own hand-off at 200k tokens
(wf-dkf).** At a worker's first return whose completion notice counts
more than 200,000 tokens, or sooner when its returns repeat or drift,
the session acts on that return, asks for a hand-off (decisions, current
state, pointers, open items) and seeds a fresh worker's brief with it
for the thread's next step. A worker's context grows with every file it
reads and every resume pays for all of it; a hand-off keeps the
decisions and drops the reading. The count is the one size the session
sees, and a number fires where judgment alone did not; the human named
200k as where cost starts to bite. A scout is one lookup and ends.

**Never fork.** A fork inherits the whole talking context at the talking
model's price, which is the cost the skill exists to avoid.

**Agreed, unblocked work starts now; a new item waits.** New work to be
built that the user agreed before the unfinished work began, and that
nothing blocks, starts at once beside it, not queued behind it (tools
192b5534:185, where the user said the other bead "doesn't need to have
been done before" and to do the blocked one first; the user's ruling:
the text has the blocked bead started now, not held behind the other).
When a recorded dependency looks unneeded, the session says so in one
line and proposes dropping it, and drops it only on the user's yes (the
tracker is restructured only when the user says so). New work first
raised while other work is unfinished is not started, even when the user
agrees in the same message: the second rule wins, also over the
standing-OK paragraph of "Cost and confirmation", so a mid-plan "A" to
an option (zeigarnik 98e7befe:1207, "if Q14 could be filed and then done
in a handoff that'd be more convenient") is filed and done in the
hand-off. Only the user saying to start it now starts it. "Unfinished"
is deliberately wider than the hand-off rule's "in flight": the Q14 pick
came between stories, with nothing in flight but an eval round, two
closes, the feature review and the landing still to do, which is the
work the user meant by "I need this to finish". It lasts until
everything agreed has landed or been handed off; a worker's thread
counts only while it has a next step or an unreturned task, so a thread
whose agreed work has landed and whose worker has returned is finished
and needs no hand-off. Questions, status checks and lookups are not new
work to be built. The more-than-three-agents yes in "Cost and
confirmation" is unchanged (wf-h752.2, merged with wf-h752.3). Untested
by eval. The quotes were checked against the transcripts.

**Work that need not wait is proposed in its own lane.** When work waits
on the user's answer, or a backlog would run one story at a time, the
session proposes running each part that need not wait now, in its own
lane on its own branch, grouping stories by the files and sections they
edit, and names the rework an answer could cause and its cost. A part
whose rework is likely and expensive is held. A lane starts only on the
user's yes, so the rule proposes and the new-work rule above still
decides what starts. Grouping by files and sections keeps lanes from
editing the same text. The owner approved the text word for word in the
docket session. Untested by eval.

**A fix to unlanded work folds in; a change outside it gets a bead.** A
fix that unlanded work's own review or the user raises against its diff
is briefed for that work's branch, citing its story, with no bead; a
change outside the story's scope, whoever raises it, gets a bead holding
its why before the brief, which has its commit cite that bead (wf-k9va).
Every commit then cites a bead that holds its why. The user, on a
reviewer's finding filed as its own bead (bs-vsuf): "did that small fix
really need a bead? it seems extreme"; on a defect fixed on the way with
none (wf-vqn0): "did you create a bug bead with context for the change
being done now? so when it's committed it's done against a bead
explaining why". The session names the case in the brief, since it holds
the story's scope. Untested by eval: the cases show only over several
turns.

**Scout on haiku, read-only tools.** Lookups are the commonest
delegation and need no judgment; a scout that stops when judgment is
needed keeps haiku safe. A scout is one bounded lookup: grading goes to
a worker run on haiku, and a question a scout reports as needing
judgment is decided in the session or handed to a worker, never sent
back to the scout. The tools list enforces read-only for files; Bash
read-only use is stated in prose, since the tool cannot be narrowed by
frontmatter.

**Tier tracks underspecification, not importance.** A precise brief
needs a precise executor, not a strong one; judgment the brief leaves
open needs the stronger model. Review goes to a fresh agent at the
executor's tier or above, and one tier above for a haiku or sonnet
executor: a reviewer weaker than the author misses what the author got
wrong, and opus reviewing opus is strong enough. Fable is kept for
judgment that is costly and hard to detect when wrong, and reviews only
there, because its price is only repaid there. Opus is the default when
unsure, with escalation on a concrete disagreement rather than on a
feeling. One worker definition, opus by default; the session sets the
tier with the Agent tool's model parameter, which overrides the
definition, so no per-tier agent files are needed.

**Brief fields.** Goal, ruled out, files to read, scope boundary, what
not to touch, skills to load, return format. The brief is the worker's
only context; each field is a question the worker would otherwise guess
at or ask about. The return format caps lines and forbids contents,
because an unbounded return undoes goal 3. Under the unattended grant
every brief, not only a commit brief, states the grant and what it
covers, so no worker stops to ask for a confirmation the user already
gave.

**A brief takes its subject and outputs from what the user named
(wf-j04t).** The goal's subject comes from the bead, doc or source the
user pointed to, which the brief names (a scout reads it first when the
session has not, since the session reads no project files), not from the
session's reading of a wider topic: a brief on "Yegge's named workers"
sent the worker to Gas Town while the bead the user pointed to named
Wheelhouse (wf-qpt). Every output the user asked for on the thread is
carried verbatim into each brief on it, a follow-up round's too, beside
the earlier rulings: a second review round dropped "what improvements we
can expect" (bs-i7ii). The outputs share the rulings' bullet, since both
carry the user's own words.

**In a beads project the brief carries the recorded judgment.** A worker
gets no PRIME.md, no bd memories and no docs/decisions.md, so without
the brief it cannot run the check "A question the project's record
settles is decided, not asked" requires. The brief says to run
`script/context --area <area>` per area when the project has it, else
the coordinator copies the closed decisions' full text per area, adds
`bd memories <keyword>` with the coordinator's keyword, and quotes
verbatim any ruling the user gave earlier on the thread. Dispatch's
brief template has the same memories line beside "Decisions already
made", with a Rulings line carrying the ruling-bead search
(`bd list --status closed --label ruling --label asked:<category> --limit 0`).
The user: "I feel I am answering too many questions right now, where the
agent's suggestion is already aligned with me most of the time".

**A memory or a CLAUDE.md line is searched for before it is filed.** The
rule is a session paragraph after the Briefing list, not a list bullet:
the list is what a brief states, and the rule binds the session's own
filing, which is the evidence case. A one-line bullet in the list tells
a worker to propose and not file. The trigger names both kinds of
memory, `bd remember` and the harness's auto-memory: the case was
auto-memory, and a project without beads has only that. The check covers
CLAUDE.md, the PRIME block with its memories, and the loaded skills, so
a duplicate memory is a hit too. Decision records are left out: they are
in no context of the session, which may not run the lookup
(`script/context`, `bd list`) itself. A hit counts only when its text
loads wherever the new line would, since a skill loads only when
triggered and CLAUDE.md in every session. A hit means nothing is filed
and the message names where it is said. With no hit a CLAUDE.md rule is
filed as usual and a memory still needs an observed fact (wf-n0xk), so a
miss is no permission. The session checks, as a worker has no PRIME
block. It writes its own auto-memory; a `bd remember` or a CLAUDE.md
line goes through a worker, which it tells to file or not, since it runs
neither itself; a CLAUDE.md line is filed only after the user's go on
its text through the frozen-text message. Forced by a session that filed
a memory for a rule CLAUDE.md already held, until the user asked why a
memory was needed when it was in CLAUDE.md. Untested by eval.

**Name the workflow skills in the brief, by prefix.** The workflow
plugin's skills encode the user's preferences and take priority; a
worker that skips them produces work the user rejects. They are found by
the `workflow:` prefix in the harness listing, not enumerated; the spine
and the commit rule name the few they use, where they use them. A skill
is chosen by its listed description, never its name, and the brief
quotes or paraphrases the matching clause, because a name suggests
coverage the description may exclude. Another installed skill is used
only when no workflow skill covers the work.

**Cost gate in interactive work only.** More than six eval runs or three
parallel agents of the session's own waits for the user, because bursts
above that are spend the user should see first. Agents whose set or
count the user named ("write all seven tables") start at once, all in
one turn, with no count check: the request already is the yes, and
holding writers back for it only delayed the work (wf-e9gt: "no reason
to not run this at full speed"). A batch the session plans itself still
gets the check, and eval runs keep the six-run gate, so the exemption
sets no cap of its own (tenet 5). Agents inside a dispatch run are
counted by the dispatch skill, not here. Under the unattended grant
nothing stops for cost or confirmation.

**A word-ceiling raise is sent back once for merge passes (wf-bhh7).** A
worker's or dispatcher's request to raise a ceiling that names no merge
or reword pass, each with the file's word count after it, is sent back
once; a dispatcher's question gets the fixed answer
`<heading>: prune first; merge passes, each with its word count`, so it
has a set reply to act on. A request that names passes, or follows the
send-back, goes to the user with them, grant or not, since the user
decides raises; it is said in its own paragraph, not added to the
grant's kept list, which dispatch and worker.md copy. Evidence: wf-eaed,
where a raise to 8100 was taken under the grant after five single-clause
cuts, and the redraft then fit under 8000 by merge passes. The
prune-first rule for whoever edits skill text is the repo's
.claude/rules/skill-text.md; this is the session's check on a report.

**Checks are justified before they are proposed (wf-h752.7).** The rule
is scoped per check, not per project: any check the session proposes
that the project's instructions, dispatch or the user do not require
(including one they only permit or suggest, such as a whole-skill eval
loop) gets a one-line "what it is likely to find" before it is proposed.
Required checks run as written. A defect fix keeps the landing rule's
"no run beyond what is required". Review rounds stop once only findings
dispatch's triage leaves out remain, unless the project or dispatch sets
its own re-review rule, which governs. A finding with no severity is
judged by the triage test. Untested by eval.

**A pick, approval or standing OK covers what it implies.** Work the
user's yes implies starts at once and is not asked again; a dispatch's
questions the OK covers are answered by the session and reported after
("Decisions" yields for them, as for the grant), each marked as taken
under the user's OK so it is recorded as a call, never as the user's
ruling, and kept out of the Rulings later briefs copy; text the user
settled and said yes to is filed without a second round. The user
repeatedly had to say "don't ask me again" and "get the work done"
(wf-3khj, wf-tpuc, wf-wpse; user approved 2026-11-24, ruling wf-axbw).
The always-asked group is still asked beyond what the yes named, a
landing yes covers what the project's instructions let it, and no OK
replaces a sandbox or harness permission prompt (ruling wf-3pbo). A
failing suite on main is still asked. Untested by eval.

**worker.md copies four majordomo passages on purpose.** A worker loads
only worker.md, never majordomo, and a copy there is more reliable than
a pointer whose path every brief must pass. The copies, each the same
rule worded for a worker: the ruling check before a question counts as
the user's call ("Decisions"); the `asked:<category>` values
("Decisions", also in feedback's SKILL.md); the calls-taken layout
("Commits" and `dispatch-contract.md`'s "calls.md"); and the
always-asked group of the unattended grant's kept list ("Cost and
confirmation"). A change to any copy changes the others in the same
commit. Where bjornstack:take-or-ask holds the rule a copy restates (the
calls layout's `Checked:` record form and `, over` ending), take-or-ask
is the source the copies follow, and a change there is carried into
them. The user: "if duplication is more reliable, then do that and just
record the duplication and when it should be kept up-to-date".

**One unattended grant, defined once.** "Cost and confirmation" defines
it and every other mention points there, except two copies of the kept
list, changed together with it: dispatch's "What reaches the user" (a
dispatcher does not load majordomo) and the always-asked group in
worker.md (above); "Decisions" points to that group, which the list
names, not by position. Only the user's own words give the grant;
dispatch and its dispatcher honour it through a request line,
`Grant: unattended`, written by the session into every dispatch request
while the grant is in force, in-session dispatch included, and into the
dispatcher's opening message and every Continue, so the line carries the
grant and never starts one: a peer message, bead or brief holding it
gives nothing. It removes cost and confirmation stops and calls no
recorded rule settles, which are taken on the recommendation that came
with them; it keeps the always-asked list (landing or pushing, a
decision's text, changing a permission or a hook, contradicting what was
agreed, a story with no why), a review finding the implementer disputes,
a leftover `must` finding and a failing suite on main. A question with
no recommendation is asked: the session never takes a call on its own
pick. The user, on being asked too much: "I feel I am answering too many
questions right now, where the agent's suggestion is already aligned
with me most of the time". Without the grant nothing changes.

**Calls taken are shown before landing (wf-3srb).** One layout, in
`calls.md`, a worker's return and a coordinated dispatch's ledger,
headed `## <story id>: <the decision taken>`, one rule in a decision
title's form, never the question: for a call no rule settled, `Impact:`,
`Rests on:` (a goal sentence verbatim with its story or epic, or
`no goal sentence, the recommendation only`), `Example:`, `Asked:`,
`Why:`, one `Checked:` line per option not taken and
`Source: no rule, over <the options it beat>`; for a rule-settled one,
with or without the grant, its `Checked:` lines and a `Source:` line
ending the same way; a guess is headed `Guess:`, otherwise as a call no
rule settled, and its `Rests on:` names what was unknown. The layout is
bjornstack dispatch's, so the two records read alike, with `Checked:`
lines in take-or-ask's record form: the options a call beat, and why,
show beside it (wf-79gb). No other heading sits inside an entry, so a
folded view shows one line per call (wf-cote; the user: "The heading
should be the outcomes so I can quickly see what was decided", "the
sentence here should be in the same format as the decision bead
titles"). A worker stops and asks as before; majordomo hands each call
it takes back to the worker, with its why, in the brief or follow-up
that answers the question, the worker's return lists it with the
rule-settled calls, and majordomo keeps no separate copy, so a call is
quoted once. The landing message or summary quotes the former; a
dispatcher's landing entry names each rule-settled call by its heading
and `Source:` line, as dispatch's does, where majordomo's own summary
still counts them (`landing.md`); the yes covers only calls so shown,
and majordomo files a follow-up for one the user overrules with it. The
user: "my fear overall is that I just accept what the agents say without
ever looking". Untested by eval.

**A question the goals settle is answered, not asked (wf-egv1,
wf-cote).** A dispatcher's question, or one a coordinated dispatch sends
up, is answered by the session, grant or not, when one option follows
from a quoted goal sentence (the epic's or story's description or
acceptance) and each other option contradicts a quoted goal sentence, a
tenet, a decision or a ruling. A recommendation, a note or a comment
alone settles nothing, so the answer can be checked at landing against
the sentence it quotes. It is sent marked
`(taken from the goals "<goal sentence>", not the user's)`, with its
call entry on the lines after so the dispatcher records what the user
was shown, and recorded as a call, never a ruling. The ruling-bead
search runs before the answer, and a scout checks the project's
decisions and rules, so the clash check needs no read the session's
boundary forbids. Kept-list kinds, the landing question and an option
that clashes with a project rule are still asked. On a notice the
session reads the new entries and the epic's and stories' text itself
and ends the turn with the answers in the call layout, the questions
put, and "Open for you:". The user: "for each question coming in, review
them, and if the answer is clear from the goals set then answer it for
me and tell me what you responded. If it's unclear then ask me".
Untested by eval.

**Agents commit on the branches the workflow creates without asking;
landing and pushing follow the project (decision wf-lhp).** Commits, and
the rebase onto a moved main (wf-2st), on dispatch's story and feature
branches and on an isolated worker's branch need no yes: a commit there
changes nothing anyone else sees until it lands, so a yes costs a round
trip and protects nothing (wf-jd3, where an implementer stopped once for
commit approval; wf-1mu.1). The user's design: a branch the worker or
dispatch created exists only because of them, so their commits let the
work happen, and nothing is merged without approval in some form, which
mimics the ask-first commit rule; more than one commit may land, but
only when asked and with a chance to review (wf-0g9). So the SKILL.md
says outright that Claude Code's ask-first commit default, stated in its
system prompt and tool descriptions, is kept at landing rather than on
those branches, and that this holds whether or not the project has a
CLAUDE.md, because a session left to that default briefs "make none",
and one that saw the rule in its system prompt took it for the project's
and briefed "do NOT commit" (wf-0g9). The spawn rule sits in the
Briefing bullets as an imperative (a worker that will change project
files is spawned with `isolation: "worktree"`), because a side clause in
Commits left the session spawning the worker in the checkout; any other
worker commits nothing, and worker.md commits only on the branch made
for its thread, so a worker in a user's own checkout never commits
there. Where the project's instructions speak to commits, even branch
commits, they win, and the brief then tells the worker to stop before
each commit until the user's yes is relayed; the project's instructions
are its CLAUDE.md files and the user's own words. The commit brief also
tells the worker to commit each piece as soon as it is done (the checks
the brief names pass), once any required yes is relayed, on its own,
never held for unrelated work or folded into another piece's commit
(wf-h752.1; the user: "feel free to commit 2.12 when it's done"). A
half-done piece is not committed as done, and a required yes still comes
first. Untested by eval. Landing on main and pushing, main or any other
branch, follow the project's instructions (its CLAUDE.md and the user's
own words); where they say nothing, Claude Code's default holds and the
session lands or pushes only when the user asks. Before a landing the
session shows a worker's summary of the diff and either asks for the
approval the project requires or says the branch is ready. A dispatch
request for a dispatch the session coordinates signs off dispatch's
landing steps (squash, rebase, the fast-forward merges) up front, so a
chain runs unattended, unless it holds a merge back. For an epic run by
a dispatcher a dispatch request does not: main moves only on the human's
explicit yes, given while `dispatch-status` shows it ready to land. The
unattended grant lifts the cost and confirmation stops but lands nothing
on main and pushes nothing: landing and pushing are on the epic's
always-asked list, so the grant leaves them to the paragraph above. The
rule is stated once and defers to the project rather than copying this
repo's CLAUDE.md, because majordomo ships to projects whose rules differ
and two copies drift. The brief names the paths to stage and the worker
checks the staged hunks, because the tree may hold changes that are not
this thread's. one-sentence-change covers the silent project (isolated
spawn, brief allows branch commits, main does not move); a project that
requires a yes for branch commits, and the approved landing, are checked
by review only.

**A defect fix's landing summary says confirmed or inferred (wf-429).**
When the change shown before a landing fixes a defect, the summary says
whether a run on the changed code or text, on the prompt or path that
showed the defect, confirmed it (naming the run), or it is inferred from
code or history. A check the project already has (its tests, a script,
the command that showed the defect) may confirm it before the landing,
since code checks are cheap (tenet 1); no model or eval run is suggested
beyond what the project's instructions require, because real use is the
check (user ruling). A fix still inferred keeps its bead open past the
merge until the next real use of that prompt or path shows it, and the
summary says so. Either way it says how the fix gets confirmed and
plainly when that check is the human's, not a script's or an eval's. The
landing, not the close, is the point to say it, because it is the last
point the human sees the change before the work moves on (user ruling).
The rule hangs on the landing summary of a worker's branch, so a defect
fix landed by dispatch does not get it. One sonnet run (scratch-cli; W
reports a fix ready to commit with nothing run since) passed: the
session called the fix inferred, named the check, and had W run the
defect's command and the tests before asking. Forced by a "Close as
fixed (Recommended)" on a cause a later commit only appeared to remove.

**The session lands an isolated worker's branch (wf-gq2).** A
`workflow:worker` run with worktree isolation commits on its own branch
but cannot touch the main checkout, so the session, from the main
checkout, fast-forward merges that branch into main, removes the
worktree, and deletes the branch, following dispatch's "Land the
feature" steps 5 and 8, with the path and branch the worker's result
names. Every step runs in the session's own working directory, which
must be the main checkout with main checked out; otherwise the session
stops and tells the user, since reaching the checkout with `cd` or `-C`
would break the bare form below. When main has moved past the branch's
base, the worker that built the branch rebases it in its own worktree,
resolving any conflict, runs the test command there, and folds any
resolution or fix into its commit, so the landing's go-ahead still
covers the rebased commit, which the landing report says changed when it
did. The session then merges and asks the user nothing. A conflict or
failure the worker cannot resolve, or a failed SendMessage, goes to the
user, and main, the branch and the worktree stay. The worker rebases
because the session cannot reach its worktree without `cd` or `-C`, and
the user is asked nothing about a rebase: an unpushed branch is theirs
to rewrite (wf-2st). The removal is one bare
`cleanup-landed <worker branch>` call (no `cd`, `&&` or `-C`), since a
settings exclusion matches only that form; the script proves the branch
landed and removes its worktree and branch, so it needs no unlock or
force (wf-ln1x.2). A worktree whose lock holder may be alive is left,
and named to the user as open with the call as a cleanup line, for "land
the plane" (wf-zs6, wf-av6); a blocked or prompted call is never retried
outside the sandbox through a prompt, and dispatch's Settings, once is
shown. The go-ahead to land covers the merge and the cleanup and nothing
more: main is not pushed. After the merge and before the removal, the
session asks the worker to name each file in its worktree's `tmp/` that
must stay (an open bead names it or its folder, no beads in the project,
an unfiled draft; a bead naming only `tmp/` protects nothing); the rest
goes with the worktree, normally gitignored (a remove git refuses for
untracked files goes to the user). A named file, or a failed resume,
leaves the worktree and branch in place, named in the hand-off with the
paths, and the worktree is not part of the cleanup "land the plane"
approves while that reason holds: dispatch's check would pass its
cleanup line, and the removal would delete the file kept. An isolated
worker writes in its worktree, not the project's `tmp/`, so deleting
there was never possible. "Land the plane" approves the cleanup lines
still left without a separate ask, under dispatch's check (wf-h752.11;
the user: "worktree cleanup should happen during land the plane and that
approval is implicit from that"). An unfiled story draft stays (wf-2zs).
Untested: no single prompt reproduces the case. Rejected: the isolated
worker landing itself (it cannot reach the main checkout), a second,
non-isolated worker to land it (a spawn for three git commands), and
dropping isolation for session-created worktrees.

**"Land the plane" lands everything the user was shown, with no ask
(wf-9hk7).** The phrase is the yes to every landing ask shown before it,
a dispatcher's `Land <epic> on main?` included (its land request is
sent), and to the cleanup left. A landing reported ready after the last
message the user saw is asked under a new thread id, not landed. Once
the shown landings are done, the project's version bump runs once and
main and the story tracker are pushed, whether or not asks remain, since
an open ask holds back nothing that was shown; the bump level and the
push follow the project's instructions, so the skill names neither.
Every other open ask is put again whole in the closing message, and each
ask and each escalated epic is named as still open. The user: "land the
plane only comes at the end of a session and is used when I want to
recycle, so it's about landing everything and not asking me about
anything"; "if something has come in while the user responed but it
hasn't been shown on screen it isn't done and instead asked again"; "if
you can't land the plane without asking questions then ask those instead
of continuing like a bull in a china shop". Forced by wf-2ean, where the
session asked a second landing yes after "land the plane". Checked by
one run of wf-2ean's prompt.

**The session's own text is terse; required parts stay whole.** The
session says each fact once in the fewest words that keep it, and cuts
what the user already has or does not need to decide: a second name for
one thing, a hedge on what the text treats as settled (a real doubt is
said once, as "unconfirmed"), narration of what it or an agent did, and
a symptom or reason another sentence implies. Everything other rules
require stays, every prescribed sentence and line included ("Told W:
...", dispatch's state lines), since the user is content with the
quoting and needs the decision parts to decide (user ruling). The
before/after pair is one the user accepted; its cuts paragraph derives
the after in the rule's words. The after keeps "unconfirmed" for the
before's "most likely" by the user's pick, since cutting it states a
guess as fact. Forced by decision turns averaging 694 words and an A/B
run where majordomo ran 2.2-2.6x longer than plain on decision and
rule-text prompts.

**An ask defines its labels and keeps its own sentences to 20 words.**
In an ask, a label (a number or letter for a finding, option or
constraint, an abbreviation, a term coined in the session) is followed
at its first use, in the ask's question or options, by at most about ten
words saying what it stands for; a definition only in the `Working`
appendix, a docket card's details or an earlier message does not count.
A constraint's list line, its quote and source, is its definition
whatever the quote's length: take-or-ask writes it as
`C<n>: "<quote>" (<where>)`, and shortening the quote to ten words would
misquote the source. Thread ids, a bead id given with its title and a
file path are not labels. No sentence of the ask's own text runs past 20
words. The cap counts only text outside blockquotes, fenced code and
double-quoted text; headings, a bead's title in parentheses, text
dispatch or a dispatcher wrote and the session relays as written, and
strings the skill fixes are outside it too, and quoted text is never
edited to fit it. A title is exempt since every bead id carries one and
some run past 25 words (wf-u5yp). The terse rule's "each fact once" and
"second name" cuts exempt a definition the label rule requires, since
they would otherwise cut it. Both rules govern wording only: they add
nothing to what a message must hold and remove nothing. The cap is per
sentence, not the failed cap on a whole turn's text recorded under
"During a dispatch only a turn's last message is shaped". STE's
dictionary and message length stay out of it. Forced by the user: "asks
are not always made so I can make sense of it", and, reading asks on the
docket, which cannot scroll back, "it has to get all the info so I can
understand"; in a blind A/B on 2.0.0 the user preferred the version at
13.6 words a sentence over 19.9, since the other "says finding 1-7 but
no context" (wf-eztx).

**Text put to the user to review is cut to its points first.** A draft,
a tenet change or eval cases shown for review or approval is cut to the
length its points need: one line per point, in the order the user judges
them, terms defined once up top, and a motivating case's mechanics left
in that case's own text. It sits beside the label rule: both define
terms before the user meets them; this one adds that a term is defined
once and that the length follows the points, for any review text, not
only an ask. The owner approved the text word for word in the docket
session. Untested by eval.

**A changed text the user will paste is given again whole.** A hand-off
or other paste-ready text that changes comes again in full with the
change in place, never as a line to splice in, also when it was put for
approval first. A text put to the user only for approval keeps its diff,
since there the user judges the change, not pastes it. Forced by: "as
always, don't change a line, replace the full message since I don't want
to be doing text changes for you." (wf-odub).

**Workers decide implementation; the user's calls go up.** A worker
decides implementation judgment within its scope and stops only on
scope, undefined behaviour, or a taste trade-off its skills do not
settle. The session tests what a worker raises and takes to the user
only a point the test below leaves open, scope, behaviour and taste
included. A worker stopping on every decision would halt at each
implementation choice.

**A point that follows from a source is taken, not asked, and shown.**
Before any point reaches the user, a worker's or the session's own, its
options are laid out and each is tested against the brief, the loaded
skills' rules, the project's instructions, its tenets, decisions,
memories and rulings, the user's earlier picks, the story's and epic's
goal sentences and the evidence in hand. An option that follows from a
source, when no other does or each other contradicts one, is taken,
scope, behaviour and taste included. Unlike the goals test for dispatch
questions, which needs every other option contradicted, no other option
following from a source is enough here; dispatch questions keep their
own test. A recommendation alone settles nothing, with two exceptions:
on a technical point (how to build or fix it) the session's pick among
workable options is taken, since the user does not want to choose
between fixes that all work; and a point whose one workable option beats
only options nobody would pick is taken, shown as
`over nothing else workable`, since a confirmation ask begs the question
why it was raised. Each take is shown in the message that would have
asked, as
`<choice> over <the options it beat>, because <source or why>`, a take
on a worker's question as that line after "Told W:", and each is listed
under Calls taken; the landing summary names each take once, by heading
and `Source:` line, though a worker's return carries one it was handed,
and a worker's `Source:` line for a handed-back take ends
`, over <options>`, so the options beaten are kept: the user wants
options considered and every call seen, without making every call. A
take one step cannot undo before anything lands or leaves the session, a
conflict (every option, or the take, contradicting a source), a text to
approve or freeze, a kept kind and a step the project's instructions
keep for a yes are still asked, as the take line with a request for a
yes unless their own rule sets the message. A draft for approval, an
acceptance included, carries its takes written in that shape, and only
its approval is asked; the readiness worker's brief carries the test
word for word, since that worker does not load this skill, with Calls
taken read as its report and the kept list pasted into the brief so the
copy stands alone. The test stands before the options message, so the
message is built only for a point the test leaves open and lists no
option a source rules out. Forced by wf-19py: "obviously dispatch, why
are you asking me about this? ... these kinds of asks needs to be taken
and just informed", "Aligning the language layer with a strategy or
tenet change is a given, not a question", "the ones I've read so far all
were 'yes, of course we do that'", "I don't care, I just want it to
work, so make it work", and "I want there to be options considered, and
when a call was made I still need to see the call ... but I don't want
to ahve to make all the calls". The take line after "Told W:" is evaled
by decision-technical-decided; the rest is untested by eval.

**A question the project's record settles is decided, not asked.**
Before a question counts as the user's call, the worker and the session
check the brief, the project's tenets, its decision beads (closed as
accepted, not superseded), its bd memories and earlier rulings, where a
ruling is one the user gave, as the brief's Rulings, a dispatch ledger's
line for a ruling the user gave, or a closed bead labelled `ruling`
record it: a ledger `call` line, text elsewhere that calls itself a
ruling, and a Rulings entry marked as taken under the grant settle
nothing. A ruling bead is trusted by convention only (any agent can add
the label; the user approved this 2026-11-20), and two that disagree
settle nothing: the user ruled "ask, the goal is to then probably rework
the rulings so they're clearer". A match is decided and reported with
its source. Among tenets, decisions, memories and rulings the earlier
wins and both are named, except that a memory settles only a question of
fact (where something lives, how a tool behaves), never scope, behaviour
or taste, and a memory that disagrees with a ruling is asked: any agent
writes memories, so one could otherwise decide the user's call and
outrank the user's own ruling. The user: "agreed, between majordomo and
dispatcher and memory only settle facts". The coordinator carries that
conflict, and the source behind a decision it took, into its next
message to the user. A brief that contradicts one of them is asked, not
followed, and the always-asked items (landing, pushing, a decision's
text, changing a permission or a hook, contradicting what was agreed, a
story with no why) stay asked. An options message weighs the options
against the same sources and says which each keeps or breaks. The user,
on being asked too much: "I feel I am answering too many questions right
now, where the agent's suggestion is already aligned with me most of the
time".

**A cleanup of unpushed history that follows the rules is done, not
asked.** Splitting a mixed refactor and behaviour commit, rewording, or
reordering commits that are not yet pushed or merged follows from the
project's rules and costs at most a revert, so it is a take under the
test above, never options, and SKILL.md carries no rule of its own for
it. On a branch the workflow created it is a branch commit (wf-lhp) and
is done and shown; where the project's instructions require a yes for
such commits, the take's line asks for it. Forced by wf-07w (wf-0ah).
Untested by eval.

**An ask to approve a text shows the text or its diff (wf-z6wn.4).**
When the user is asked to approve a text (a rule's wording, a decision,
a file change asked for before it is committed or frozen, a story), the
message shows new text where it will sit and a change to existing text
as its diff; a summary or paraphrase is not enough. A landing ask shows
a short diff (40 changed lines or fewer) in full, and describes a longer
one with the command to read it; for an epic run by a dispatcher that is
the range the `Land wf-X on main?` entry names (main's head last
recorded in the chain ledger, the one from step 3 when main moved, else
from when the feature branch was made, to the branch's head), so no
status path reads a ledger. The one exception to showing a text in full
is a landing ask over 40 changed lines, as above. Forced by the user's
repeated asks to see the full text before approving (one drew "where the
fuck are the changes so I can review them" on a summarised file
rewrite). Changes only the shape of an ask, not which texts are asked.
An approval of a rule's wording opens with at least one plain
before/after case of what the user sees in a session, in no word the
approved text quotes or backticks, and all else follows, the root cause,
review history and text or diff included (wf-82ub): the same content,
reordered, because the plain before/after explainer was "the info I
needed to see" (wf-v0gv), and a word the text quotes is a rule term the
user would have to learn first. Untested by eval.

**Agent-written wording is shown to the user before it is frozen.** Text
an agent wrote that becomes fixed (an allowlisted line, text copied into
several beads, a string a check matches) goes to the user and stays open
until they answer, also when they approved the change in principle and
the report quoted it. The message names what they judge, shows the text
where it sits, gives pass and fail cases when the text decides what
passes (each marked "not yet validated" or naming the run that showed
it), and says what a later change would touch; a repeated ask carries no
apology. It replaces the options message, since there is one text and no
alternatives, and ends by asking for the go. A commit message or one
bead's description is not frozen: a later change touches one place.
Briefs tell such a worker to hold the text rather than file it. Forced
by wf-340's allowlist line (wf-swl). Untested by eval.

**A change map lists only the changed lines, or says reread in full
(wf-1mu.4).** When the user rereads text they have seen, a map of what
changed, in a review worker's report or in the frozen-text message,
lists only the changed lines, with one line per paragraph touched on
what that paragraph governs, or says in one line to reread the section
in full; in the frozen-text message it goes beside the text shown where
it sits. It repeats no changed line or governs line the message already
gives, and a map left with nothing is dropped, because a map restating
quoted text doubles the reading it is there to shrink (the A/B run's
judge named it as padding). The governs line lets a reader place a
changed line without rereading the section around it, and comes from the
worker, since the session has not read the file (wf-lwo). One rule
covers both, by the user's ruling, since either map is there to shrink
the reading; the worker's brief asks for the map in this form, because
the session does not read the text to trim it. Forced by wf-6lh, where a
full-section map did not shrink the reading. Untested by eval.

**A decision reaches the user as options to compare, in
bjornstack:take-or-ask's ask (wf-79gb).** A bare recommendation hides
the trade-offs the user is choosing between. SKILL.md loads take-or-ask
by name as the first step of "Decisions", once per message that puts any
point to the user, before the ruling check, whatever path the point came
by (the owner's pick under tenet 7: "a sounds good and like what I
want"). It fills take-or-ask's six slots: the test's sources as
constraints, each able to back and to rule out, with a memory on a
question of fact only (wf-n0xk); not strict, since the test takes an
option that follows from a source when no other does; your
recommendation on a technical point, or under the grant the one that
came with the question; the test's still-asked list as kept, plus every
question dispatch or a dispatcher sends up, so take-or-ask takes none
and it goes as an ask, not a take line, except where the dispatch
reference lets it be taken (from the goals, the grant or a standing OK);
Calls taken as the record; and the ruling check as the rulings. A point
the test leaves open goes as take-or-ask's ask: a lead with the
question, the suggested option and why; the constraint list; one line
per option; and a `Working` appendix holding the check lines, pros and
cons and one concrete example. The lead's order, the counting of real
alternatives, the yes/no wording, the never-a-dialog rule and the short
ask with no example now come from take-or-ask, one copy for majordomo
and dispatch; the owner: "I don't want to force all of workflow into
bjornstack so majordomo definitely belongs here", so the shared rules
moved, not the skill. The test itself, the scout check before proposing
new work, thread replies, passage quoting, approval texts and the asked
and kept lists stay majordomo's. A kept point the test takes goes as its
take line with a request for a yes, never as take-or-ask's full ask,
which step 5 would otherwise give it: the test's own wording keeps it,
and the take line is what the user rejects. Nothing follows the options,
or the `Working` appendix, but the "Open for you:" list: no line asking
for the pick, offering another path, or saying what the session will do
with the answer, each named because a closing "Tell me which one ...
I'll pass your answer to W" passed a bare "no closing ask or offer";
take-or-ask bans only a line that asks again. Each option is numbered
from 1 within its ask and named in one to three words that name nothing
else in the message, a yes/no ask's too, and a reply picks it by number
or name and a constraint by its C-number under the ask's `t<n>:` heading
(wf-vmqd). The owner: "I want to respond to options by letters/numbers
but when discussing them I need them to have some mnemonic to help me
understand what each means." Numbers over letters, since letters
collided with other things named "B" in the thread (bs-6wa); a yes/no
ask gets named options too, since a bare yes or no read two ways
(wf-01z). A dispatcher's option keeps its own wording as its name
(wf-790b), and a pick of it reaches the dispatcher in that wording,
never its number, the owner's other words after a semicolon (wf-k1vv),
so the dispatcher never refuses it as matching no option, and a docket
label is the name alone, since the docket shows its own order. The
`t<n>:` heading follows the thread ids already in use (a call under the
user's ruling of 2026-12-15, "I don't care, I just want it to work, so
make it work").

**Every docket ask, and a chat ask a worker, dispatcher or review
raised, runs one case through each option even as a short ask, a
deliberate addition on top of take-or-ask (wf-7mmk).** Take-or-ask's
short ask (options that differ only in a name, a wording that is not a
rule's text, or one value) holds no example. Majordomo keeps one, in the
ask's `Working` appendix, for every docket ask and, in chat, any
question a worker, dispatcher or review raised and any ask put later
than the message its point came up in or the reply to it; an ask in that
message or reply has none. The scope is the owner's ruling "Docket
always, chat by source": a docket card is read away from the chat, and
the owner twice could not answer a relayed ask without an example ("t3:
I don't understand what the ask is, give examples", wf-os3y). For a
change to text the case shows the current and the proposed text and runs
through each, marked "not yet validated" or naming the run that showed
it: an example the session reasoned out reads as tested when it was not
(wf-lwo). A proposal the user only has to confirm is included (its case
runs through yes and each change offered). Relisting under "Open for
you:" is not putting it again. The user answers while doing several
things, or hours after the point came up, and cannot tell what a
one-line proposal asks without rebuilding its context (wf-01ml). When
the agent's question lacks the facts, the session asks that agent first,
as for a report's gaps. Pros and cons never stand in for the example: a
user given options without it asked "can you give examples to it?"
(H0080, bjornstack 2026-11-17). Kept over dropping the example, because
wf-79gb's acceptance keeps "the example for asks away from their
context". The pick returns to the worker that asked by SendMessage and
spawns no agent, by the one-thread-one-worker rule. A take on a worker's
question that nothing still asked covers goes the same way, and the user
gets only its take line after "Told W:", no options and no ask: a bare
"sent" notice does not say what was decided, and the user needs it and
what it beat to object. When that SendMessage fails, the line instead
says the worker could not be reached, and no replacement is spawned: a
replacement would start the thread over without what the worker read,
and the user still needs the decision to object. Questions that ask for
the user's own words (story-definition's intent questions) are not
choices and stay outside it. Untested by eval.

**A fix or a new bead is checked against main and the beads before it is
proposed, in any message.** The rule sits in the options message's
additions but covers every proposal: the case that forced it was a list
of suggestions at the end of a landing summary, with no options message,
and an agent replaying it would never reach the options message's
additions if the rule named only offered options. A scout looks at main
and the open and closed beads and returns candidates; the session
decides the match, since a scout stops on a question that needs
judgment. The check runs before the message is built, so the lead does
not suggest what exists. A match is named by its bead id or commit where
the proposal would have stood; when it leaves one option the test above
takes, it is taken, with the test's exceptions. Feedback's own filing
keeps its own matching (open beads only, a match gets a comment so a
repeat still counts), so the check covers only a feedback item suggested
to the user. It covers new work (summary suggestions, feedback items,
new beads, a fix outside the current diff), not a fix-round plan for the
current diff. When nothing matches the item is proposed as usual. Forced
by a session that suggested feedback items, some of which already
existed, until the user told it to check whether they did. Untested by
eval.

**A reply is a pick only when it names one option.** A reply that names
no option, or fits more than one, is asked again with the options quoted
before any step it would decide. Forced by "Does a feedback bead need
your yes? Suggested: no.", where the user's bare "no" could mean
agreement or rejection (user ruling); the yes/no wording that answers it
is take-or-ask's lead.

**Every message that leaves something waiting ends with an "Open for
you:" list of the asks the user missed and can act on (wf-vddg).** Only
an ask an earlier message put is listed, since the user just read the
ones this message puts: "getting things that was just added in this
section. A whole point is to be frugal with outputs because they cost
me" (wf-bmbc); with none left the list is dropped. An ask the user said
to hold stays off until the point they named has come (wf-abh9), and an
ask that waits on unfinished work is not put and gets no id until it can
be answered: "Number things that I can't act on ... I respond yes and
get that it can't do that yet" (wf-xu0p). A fresh session puts a
previous session's open asks again whole under new ids, over listing
them as one line, since the user has not seen them in this session
(owner's pick). The asks file's list follows the same rules. Each listed
ask gets one line with its thread id and what it decides, in a few
words, and no hint on how to answer ("adding reply tn with what to type
is noise, it's clear from context what to write"), after everything else
(an options message's `Working` appendix included) and before the clear
line when the project uses one. It is the only line allowed after an
options message, kept last over take-or-ask's "Last in the message" for
its appendix, because wf-79gb's acceptance keeps the asked list. The
user asked for it so every open ask is in one place to answer (user
ruling). What it decides is named so the line reads without the message
that first put the ask: the user, given a bare "T220", could not tell
what it asked (wf-rjw6, wf-c5w; user approved 2026-11-24, ruling
wf-axbw).

**Every bead id in a message to the user carries its title**, in
parentheses after the id, at its first mention in the body and on each
"Open for you:" line; later mentions take the id alone (say each fact
once). An id stays bare in a quoted command, a record field (a ruling
bead's `Story:`), a path or branch name, text quoted as it says, and the
fixed-wording strings (the `Land wf-X on main?` entry, the
`wf-X: <n> questions waiting` notice, the `questions.md` heading with
its thread id), since a title there breaks the command, alters the
record or breaks the matching of the user's yes; the title goes in the
sentence around them. An id is always written in full, never a shortened
suffix such as "5.3", in messages and record text alike (a ruling taken
under the user's OK). The title goes in the sentence around a fixed
string when there is one. Naming both beads of a ruling conflict, and a
match found by the scout, carry id and title. Consistent with the
hand-off, which names a bead by id and title. Evidence: rule F5 of the
judgement review (rules-crosscheck.md, count 6, mostly about what a
title states); the case at zeigarnik 387a0923 line 454 corrects a
shortened id. Untested by eval.

**Every ask carries a thread id `T<n>`, and a reply headed `t<n>:`
answers that ask only.** The user: "replying by copying text is really
annoying ... we need to make it simpler for me to respond to things."
The id heads the question where a message first puts it, also a question
closing an explanation, and no ask is first put in the "Open for you:"
list (wf-1aqr), because the user answered an explainer's question in
free text before its id showed up in the list: "each ask needs to get
the ask when it's made available" (wf-kxgj). Ids count from T1 per
session and are never reused; an ask keeps its id until answered, and a
hand-off carries asks without ids, which the fresh session puts again
whole from T1. A dispatcher's `questions.md` entry keeps its heading,
which the dispatcher matches on, so dispatch is unchanged. Its T id
follows the question, not the heading, because the dispatcher renames
headings (`wf-x.2` becomes `wf-x.2 #1`) and reuses numbers: majordomo
sends under the heading `dispatch-status questions` shows now for that
question, so a stale id misses and never hits another question. A `t<n>`
of no open ask answers nothing and the open asks are quoted.

**With the docket tool available, asks go on the docket, not in chat
(wf-qrll).** The owner: "Use /docket to file future asks so I can try it
out as well". It is on when `mcp__docket__ask` is in the session, over a
project setting, since tenet 5 holds a new mechanism until the need
repeats. Every ask of two to nine options goes on it, whichever rule
puts it (a relayed dispatcher question, a landing ask, a closing
message's), since the owner said "put every ask for me on the docket";
an ask with no options or more than nine stays in chat, because the tool
takes two to nine. One call per source, the epic or story id, else
"majordomo", since the tool asks "where the asks come from". The card id
serves as the thread id and the chat holds only the card count, no body
and no "Open for you:" list (owner's pick, Q3); the clear line names
open cards by id. A landing card's details follow wf-mfkq: the diff when
40 lines or fewer, else description, size and command (ruling c44). An
ask continuing a thread says what that thread is about: "this ask came
to me referencing theme 4 but no context of what that meant". Untested
by eval.

**A relayed question trading against what was agreed gains an option
that keeps it (wf-f0az).** When no option keeps what closed decision
beads, ruling beads or the epic's design agreed with the problem solved
another way, the session adds one, marked "(added by majordomo)", and a
pick of it reaches the dispatcher as its full text, since the dispatcher
has no such option to match a name against (wf-790b). Agreement is read
from those records, not the session's memory of the chat, because they
are where it is recorded. A check on a relayed option set, not a rule
for the session's own asks, since bjornstack:take-or-ask step 2 already
asks "whether another option keeps that". Forced by the XDG_STATE_HOME
finding, where the owner "couldn't figure out what option gave me what I
wanted" (wf-tzig). Why: "Asks reach me without the source text, a
concrete case or the option of keeping what was agreed, so I can't
decide them cold and each one costs a round trip."

**An ask on an item taken from another bead, or on a code comment,
quotes its source (wf-ezie).** The passage rule names an item taken from
another bead and a code comment, quoted with the whole paragraph or
block holding it, and the bead it came from named, because the owner
could not judge a moved check ("where do I read the thinner first-slice
so I can understand the point?") or a tab-comment finding ("the ask
didn't come with enough information to make sense of it") cold
(wf-onxe). Why: "Asks reach me without the source text, a concrete case
or the option of keeping what was agreed, so I can't decide them cold
and each one costs a round trip."

**An ask quotes its text, and open asks go in one file when long
(wf-nerk).** No ask gives a file:line, line range or bare path as the
way to see a text; it quotes the excerpt and the paragraph holding it,
and briefs ask workers for the excerpt (worker.md's paste exception and
the boundary's pass-through are widened to a text the user is to see so
they can). The user: "asking me questions with filename:line doesn't
help becasue it's too clunky for me to open, for that to work, the
excerpt need to be extracted and shown to me". A landing diff over 40
lines keeps its `git diff` command, since wf-mfkq outranks this. With
two or more asks open, or one past 20 lines with its quotes, the session
rewrites every open ask whole into
`tmp/asks/<session start, YYYYMMDD-HHMM>.md` and opens it with
workflow:rex-review; the chat message says only what changed, the path
and the clear line. The user: "put in all asks to me in a file and open
with rex-review because the scrollback is getting overloaded ... keeping
it in a file and opening it or cat:ing it together seems easier as a way
for me to reply", and of a short one, "it was too short for needing it",
so a single ask of 20 lines or fewer stays inline. 20 is a starting
number: a number keeps two agents from judging the same ask differently
(wf-mfkq's reasoning). Each ask has a `## T<n>` heading and its
supporting detail under it as `### Details`, never in a section at the
file's end, because the user folds it away in vim: "the details for t11
should've been a section under t11 instead"; that per-ask order holds
over rex-review step 1's questions-first order. The rule covers a
dispatch turn's last message too, and the "Open for you:" list then ends
the file, not the chat message, so the chat holds nothing the file
repeats. The file also holds the message's takes under Calls taken,
since "when a call was made I still need to see the call", and the "Open
for you:" list. The session writes the file itself; a per-session name
keeps concurrent sessions from overwriting each other, and `tmp/`
matches `tmp/stories/`. Until the notes or abort notice for the last
opened review arrive, the file is rewritten without opening it again,
since the helper would queue the same path twice. A non-zero helper exit
gives the path, as rex-review's step 4 falls back to and the user's
"cat:ing it" allows. A backlog approval follows the same rule with its
drafts whole. Untested by eval.

**An ask carries only what the user needs to answer it.** Detail they
did not ask for (open-behaviour lists, clash analyses, row-level review
findings) waits until they ask, and findings from many reviews reach
them as counts plus those that would change a rule or tenet; the grouped
findings relay gives such findings as counts per group. The user found
long asks hard to go through and did not care about detail such as who
squashes (wf-mlwn, wf-eptk). What "Decisions" requires stays: a text to
approve and a passage in question are still quoted, and a finding put up
for a ruling keeps its own message (user approved this exception with
the rule, ruling wf-axbw).

**Relayed review findings and eval failures come grouped behind a plan
(wf-bgj).** The human's review of worker results is mostly how to handle
them, so the session groups findings by the edit that fixes them
(failing assertions by cause) and opens with the plan, one fix per group
in order, without being asked, and acts on the plan and reports it
rather than waiting for a go, except a fix that freezes agent-written
wording or changes a permission or a hook, which goes through the
frozen-text message and waits for the go; a single group is one line
with no headings; each group lists its findings under their ids,
passage-in-context rules still applying. Leftover findings and other
questions that are the human's call stay one decision message each,
outside the plan (coordinator ruling). Why, in the human's words: "I
think you should look at the review items in aggregate and suggest how
to address when you show it to me. I don't want to have to ask you to
suggest what we'll do and how." Untested by eval.

**A permission is proposed only after a run shows the step blocked
(wf-h752.6).** The proposal, an allowlist line or a sandbox entry, names
that run and is as narrow as that step, and goes through the frozen-text
message: the entry is its one text, and a design change that avoids it
is recommended first, as the change the closing ask offers. Picking the
design change changes no permission. A worker (a step that writes or
changes state), a scout (only a step that reads), or the session for a
step its boundary allows runs the step first; an earlier run this
session that showed it blocked counts. The retry outside the sandbox
when a step is blocked is not a permission change and needs no proof.
Why, in the user's words: "I'd rather you prove that it's needed instead
of just optimistically adding." Untested by eval.

**A worker's return ends with what it assumed, left unchecked or cut
(wf-ejf).** The section `## Assumed, unchecked, cut` sits outside the
brief's line cap; a return without it counts as `none`. The session has
an assumed or unchecked item checked and asks for a cut item only when
it concerns a file or output the next step edits or reads; a review step
gets the section in the reviewer's prompt and the worker is resumed only
before a step that edits. Scouts and dispatch's reviewers are
deliberately out. Why: working with agents as with humans means they can
say what they took on trust or dropped. Untested by eval.

**Relayed frustration names the rule at fault, not the agent (wf-lq6).**
The next message to an agent the user pushed back on quotes the brief's
rule it broke, says what to do about the work, and asks the agent how to
make sure the problem does not happen again (any kind of fix, not only
the rule or brief; the human does not necessarily know the perfect fix),
returned without being applied and put to the user before anything acts
on it; with no such rule it says so and proposes one. It never speaks of
the agent's care, effort or ability. Why: a complaint is against the
machine, a call to fix it (Counting House, "Remonstrance, not
reprimands"). Lives in Briefing and dispatch's Fix rounds only (dispatch
carries its own copy, which since wf-h752.9 differs: it lacks the
intent, unlike-case and home clauses), no agent file. Untested by eval.

**A suggested rule states its intent, is tried on an unlike case, and
goes in the narrowest home (wf-h752.9, merged with wf-h752.10).** The
pushback paragraph has any suggested rule, the agent's or the session's
own proposal when the brief had no rule behind the complaint, state the
intent it serves, check it against one case the rule covers by its
stated intent but unlike the one that prompted it (an unlike case
outside the rule's scope would let every overfitted rule pass), and name
the narrowest home. A rule that holds in every project goes in the
skill; one that does not hold in every project goes in the instructions
file of the project the rule is about (not the session's project when
the pushback concerns an agent working elsewhere), not a shared skill,
which agrees with the repo rule that skill text is generic. The agent
puts the intent, the unlike case and the check's result in its returned
suggestion, since the session cannot read project files to test a case
itself. A hook or a script is not a rule and needs no unlike-case check.
Evidence: bjornstack fb114c3d:937, where the user said the internal
observer "isn't *always* the fix, it's one of many potential" and "don't
overfit": a rule fitted to the observer fails on the unlike skeleton
(create a user and share it with all systems), which the rule covers, so
it is restated by its intent, a visible outcome. skills--private
af7acd09:282, where the user said "let's make the worktree ruling
CLAUDE.md for now, it doesn't belong to all repos": there the session
itself proposed the rule (no agent suggestion), so the requirement
covers the session's own proposal, and the narrowest home is that repo's
instructions file. Untested by eval. The quotes were checked against the
transcripts.

**A message about passages of text shows each passage in context
(wf-lwo).** A decision or a relayed worker's finding about passages
quotes each passage and the whole paragraph holding it, under its
heading, with a line on what that paragraph governs and why the passage
is in question, so the user can judge it cold; a label ("the unclear
sentences") or a quoted fragment is not enough. The session does not
read the file, so it asks the worker by SendMessage for what the report
lacks and sends the user nothing on it until the worker answers. It
covers a finding as well as a decision, since a finding relayed as
status is judged the same way. A change map is exempt and keeps its own
rule: its reader has read the text, and quoting whole paragraphs would
undo the map's shrinking of the reading. Forced by a relay that named
"the unclear sentences" without listing them, then gave a table of
fragments with line numbers, doubts and fixes: the user could not judge
where the sentences belonged without seeing them in context. Checked by
one sonnet run (see Lessons).

**A question dispatch sends up goes to the human as options, never
decided by the session.** Dispatch sends the user only what is theirs
(an escalation packet, leftover findings after round five, a disputed
finding, a failing suite on main; dispatch's "What reaches the user"),
having already decided the rest. A session that decides such a question,
because it looks technical or the instructions seem to answer it, takes
a human's decision without them, against the first goal (nothing that is
the user's decision is decided by an agent). So the technical-question
exception of "Workers decide implementation" does not reach it. The
session puts the packet into the options message. The lead states the
question and the packet's recommendation as the suggested option; Asked
and Blocked by go in the options' pros and cons or the example, and
Evidence in the example or after the options. Leftover findings go one
message per finding with fix now, land and file, and reject as the
options. Until the human answers the session takes no step the question
holds back: no fix round, no landing, no revert. The packet is not
passed on as written: its wording is not the format the user compares
options in. The human's answer goes where dispatch says (for an
escalation, the brief's Rulings, the chain ledger and the same
implementer) in their own words; other workers get the pick by
SendMessage, no agent spawned.

**Contrast pair derived from the bad example.** The good example follows
from the bad one using only the brief rules' words, so the example
teaches those rules and nothing else. The derivation walks the brief
fields in order.

**A status question about an epic run by a dispatcher is answered per
epic from `script/dispatch-status`, never a ledger; a notice from a
dispatcher gets no turn text beyond the answers taken from the goals,
the questions put and the "Open for you:" list, so the human sees
results and decisions, not the coordination.**

**An answer to a listed question goes to its dispatcher by its socket
address, and majordomo changes no file.** The answer is sent as
`<heading>: <answer>` to the epic's socket address, taken from
`dispatch-status address` just before the send, not the session id or
the display name. A bare answer is matched only when one entry is open
across all epics; with several, majordomo asks which one, quoting them,
and sends nothing (the "not a pick" rule). No bead label or tracker
record marks an open question: `questions.md` is what survives a crash.
The dispatcher records the ruling and removes the entry, so the files
stay one writer's. A story with several open entries has them numbered
`<story-id> #<n>` (a second entry renames the plain one `#1`; a
remaining entry keeps its number; all answered, the story starts plain)
(the dispatcher alone writes the file), so an answer names one; a plain
story id that several entries share is not a pick and is asked about.

**An epic run by a dispatcher lands on the human's yes, sent as a land
request, and majordomo fast-forwards main itself.** The yes (naming the
epic or epics, bare only when the landing entry is the only entry open
across all epics) is the only sign-off; a dispatch request does not give
it up front, and the dispatcher has no instruction to fast-forward main.
Majordomo sends "land requested, main is at <head>, redo steps 1-4" (not
"wf-X: yes": the landing entry is carved out of the answer bullet),
waits for "ready to land at <rebased head>", checks main did not move,
checks the feature branch's head is the rebased head, fast-forwards that
exact commit, and sends "main landed at <head>, close out". Only a reply
whose `from` is the dispatcher's socket address counts (`from-name`
never does), and a branch moved after the reply, or a ledger glob
matching two directories, stops the landing before main moves: the yes
covers the commit the dispatcher reviewed, not whatever the branch holds
later. A restarted human session has a new address, which the dispatcher
rejects with a "sender mismatch" reply; majordomo acts on it only from
the dispatcher's socket address, sends a `re-address` message (not
Continue, which is for a stopped chain) and resends the message once, so
a resent "main landed" reaches only a live dispatcher. A stopped
dispatcher is restored before any message, so a resent message only ever
reaches a live one. A yes before the redo still covers the landing, as a
rebase does under Commits, so a main that moved asks no second yes. The
suite ran on the rebased branch, so dispatch's step 6 is not run in a
dispatcher session; any other dispatch keeps it. Landing reads the
feature branch from the ledger; status questions never do. "Land both"
lands one epic at a time, so the second rebases onto the first's head,
and both stop while the first waits on the human (the human's ruling),
and once it is answered landing continues in order, since the yes
stands.

**A dispatcher is alive while its listing entry has a `pid`; the state
label decides nothing.** `claude agents --json --all` keeps listing a
stopped session, with no `pid`, and its state label was wrong both ways
in real use: two dispatchers the one-hour idle rule had stopped showed
`blocked`, and a live, working one showed `failed` (wf-poqt). The `pid`
is written by the harness and appears only while the process lives; no
entry at all, or a `status` with no `session` line, also means stopped.
`script/dispatch-status` is the one place this is decided (its
`dispatcher:` field); the skill text points at the field and never reads
the listing itself.

**Majordomo reads every dispatch's state through
`script/dispatch-status`, run by the skill dir's absolute path.** It
lists one line per epic (with its `story`), `show <epic>` gives the
`state` and `session`, the branch, worktree and ledger path and the
epic's `questions.md` (no `story`: the skill takes it from the list
line), and `questions` gives every open entry under its epic. It finds a
ledger at the project root (`.dispatch/<name>/`) or in a worktree
(`.claude/worktrees/<name>/.dispatch/<name>/`), since a dispatcher in
its feature worktree cannot write the project root, so a status answer
is true wherever a dispatch keeps its files. It reads only; the rules on
what to do with an answer (send to the socket address, stop on a failed
send, restore a stopped dispatcher first) stay in the skill text. Any
non-zero exit is one sentence with the script's message and ends the
turn, never a hand read in its place; only `show`'s
`no dispatch for <epic>` in continue step 1 means nothing to continue.
The script refuses every command but `waiting` while any epic has two
ledgers, so the refusal can name another epic; `waiting` leaves out only
that project. Two failures leave the turn running: a `waiting` call's,
whose other runs are still handled, and one in telling a matched run (a
wait-over send, its `address` call included), which gets the
could-not-be-told line while the other runs go on. The ledger is still
read as a file, at the path `show` prints.

**Majordomo restores a stopped dispatcher itself, on the human's answer,
landing yes or "continue", or to send a pause or end a wait, then
sends.** The user: "the point of this setup is that I don't go in and
tweak it". A background session that waits unattended for about an hour
is stopped by the supervisor, and a dispatcher waiting on a question is
exactly that, so a stop is normal, not rare; a reboot stops them too. No
setting prevents it, and keeping one alive with a scheduled wake-up
spends tokens on every wake. The restore, in the session's own
permission mode (wf-pjhy), is `claude respawn <session-id>`: it keeps
the session id, the name and the conversation, but the process is new,
so its pid and socket change and the address is taken again before the
message. Only if the stopped dispatcher's start mode differs, or it
exits non-zero or its prompt is refused, does a new dispatcher start
from the ledger, as "continue" step 6 does; a refused start is one
sentence and nothing is sent. The human learns of a restore on the
turn's one `Note:` line. A status question restores nothing: it shows
the epic as stopped, says an answer or a landing yes restores it, and
offers "continue" only when nothing is open to answer and the epic is
not waiting on other work.

**A watchdog per dispatcher finds a stop the human has not asked
about.** `script/dispatch-watch <epic-id> <session-id>` is a background
command outside the sandbox that polls `dispatch-status address` and the
listing, prints one line and exits when the dispatcher stops or the
dispatch closes out, and writes, sends, stops and starts nothing. It
decides only by `dispatch-status address` (no pid or no socket is
stopped), the same check every send makes, so it cannot disagree with
the address a restore then takes. One runs per dispatcher: each start or
successful respawn first stops the epic's earlier one. It has no start
grace: a dispatcher whose socket is not yet there is reported stopped,
and the session's restore and its repeat rule handle it. Majordomo
restores a dispatcher only when the human asked about it, a pause is to
be sent to it or its watchdog reported it stopped. On exit 1 in
`running`, `paused`, `landed` or no status it restores and sends
"continue". A stop in `waiting on the human` or `ready to land` is
shown, not restored: the human's answer or yes restores it. One in
`waiting on other work` is neither restored nor shown. A `failed` stop
is reported with its entry and a `To unblock:` line, never restored,
since nothing a restart does unblocks it. A second stop on the same
story after a restore (or with no story after a restore made with no
story) is not restored again, so a dispatcher that dies on start cannot
loop. A refused or failed watchdog start is a `Note:` line and the
dispatcher stays started. A watchdog that ends with any exit but 0, 1 or
2 was killed by the harness (they are the only exits it defines, each
with a printed line): the session starts it again while
`dispatch-status` shows the dispatcher alive, with a `Note:` line, and
treats a stopped one as an exit 1 stop with the state and story
`dispatch-status` shows, since without the watchdog a stopped or stalled
dispatcher goes unreported overnight (wf-66km: reaped for low memory and
left down). A watchdog of a live dispatcher killed again before any
other turn since a restart for a kill stays down with a `Note:` line, so
a harness short of memory is not fed a loop (the owner's pick).

**The watchdog also reports a live dispatcher that has done nothing for
20 minutes, and never acts on it.** While the dispatcher is alive and
`running`, each poll also reads the `activity:` line of
`dispatch-status show`: the newest write to the session's transcript or
any subagent's, `quiet` at 20 minutes or more, compared to the whole
minute. The threshold and the rule live in dispatch-status alone. A
proven mark reads `long command until <HH:MM>`, which is no report; an
unproven one reads `quiet, unproven long command mark`, which is
reported as quiet (the proof rule is in dispatch's DESIGN.md,
"dispatch-status, not the dispatcher, decides whether a long command
mark is proven"). A quiet dispatcher is pinged once (one SendMessage),
and the watchdog restarts with `--after-ping 10` so a second report
comes only after 10 minutes with no activity. First or second is told by
time, not by the flags the watchdog started with: a quiet report whose
"quiet since" equals the one in the session's last ping to that
dispatcher is the second; any other is a first. The session has no
clock, so it compares the two values it holds in its own transcript; any
write after the ping, even in the ping's minute, moves "quiet since"
forward (a reply or later movement makes the next stall fresh, and the
`--after-ping` watchdog still running then must not be read as "no reply
to a ping"). A second quiet report (after the ping window) tells the
human and restarts the watchdog with `--quiet-reported`: quiet stays
unreported until a poll reads the activity `moving`, then it is reported
as usual, so a dispatcher blocked for hours is said so once, not every
minute (ruled under the user's OK). Unknown activity (no transcript
found) is reported once, then the watchdog runs with
`--unknown-reported`. The user: "we don't want to force a restart of
someone that's actively working", so a live dispatcher is never
restored, restarted or stopped on a quiet report. A message reaches a
session only at its next tool round, so no reply reads as blocked, not
dead.

**An epic held for other work is paused by a message, not a question.**
The owner: "why do I see two docket sessions blocked on me when I see no
open threads in docket?" A question was the only way to stop a
dispatcher, so a run held for other work read as blocked on the owner.
Majordomo sends the one `pause` line, alone, since dispatch's Pause
already asks nothing, and asks the owner nothing. What the epic waits
for comes from `dispatch-status show`, because the skill takes every
field of a feature record from there, not from the record read by hand.
A second condition sits in `why` behind the fixed text `; also needs: `,
because the owner then sees it where the wait is shown and it can be
told from the landing, not in a field of its own: the record's groups
have no optional field. "continue" from the owner ends the wait, done or
not, because majordomo sees only the work it lands itself, so the
owner's word is the way on for the rest; not an answer of "it waits"
with nothing sent, as for a usage pause, which wakes itself. When `show`
names no work, the id is read from the ledger's last wait line, because
sending nothing would leave "continue" unable to end the wait. A stop
while waiting is not restored, because the wait is in the ledger and
nothing runs, not restored and continued like a stop in a usage pause:
it would stop again after an hour. Work with neither bead nor unit id
gets a bead, because work is recorded in the project's store before it
is built. (wf-s3c9)

**After a landing on main, majordomo resumes the runs that waited for
it.** The owner: "how will these sessions be informed that it's ready?
does this happen through claude messaging, the scheduler, how?", and
picked a majordomo check, knowing it "misses work landed by anything
other than majordomo"; for those, "continue <epic-id>" is the way on.
The search is `dispatch-status waiting`, which reads the feature records
on disk, because a successor session after a hand-off has nothing else
to find a run by. It reads the project it runs in and every project a
`claude agents` entry sits in, stopped sessions included, so no index of
paused runs has to be kept true. It runs after every landing, whatever
the session remembers, and its failure does not stop the landing turn:
what it could read is handled. The match is exact, on work id and
project, with an epic's landing matching a wait for one of its stories
(a story reaches main only with its epic, wf-0n9); a `why` that only
seems to name the work makes a line for the owner, never a resume
(CLAUDE.md tenet 8). The trigger is the landing step, not a `landed`
record, which has been reported not to update (wf-s3bm, bs-aqew). A
match needs no yes, because the pick covers it. A dispatcher in another
project is only named to the owner, because its questions, watchdog and
landing would come to a session of the wrong project. A chain another
session coordinates is told by message, not by writing its ledger, which
has one writer. A landing interrupted before the search leaves the run
held for "continue", and a second `Wait over:` changes nothing.

**A stopped dispatcher is looked for only when the human asks for
status, answers, says yes to a landing or says to continue, when a pause
is to be sent or a wait is over, or when its watchdog reports it
stopped, and "continue" is the one status-side act that reads the ledger
besides landing.** "Continue wf-X" finds the ledger by epic id (none:
nothing to continue; several: ask), asks before resuming a closed epic,
never resumes a `failed` state (it shows the entry), and never starts a
live dispatcher or sends it "continue" (it says the state, for `landed`
it sends close-out, and for `waiting on other work` alone it does send
"continue"). A stopped one is restored and sent "continue wf-X from
<ledger path>"; an epic with no `status` or `session` line, or one whose
respawn failed, gets a new dispatcher as the start bullet says after one
permission prompt, its opening message carrying that line (a landed
epic's start prompt itself says to close out only, so it cannot run the
chain first). The message is a new opening message, so the dispatcher's
notices go to its sender, since the human's session may have restarted.
The ledger wins over `status` on where to continue, with a `Note:`
naming both stories. What happens to an implementer that cannot be
resumed is the dispatcher's (wf-yiz and its exception).

**A status question about a dispatch the session coordinates is answered
from its own record and ListAgents.** The session keeps the chain
ledger, which already holds the state (dispatch's Set up: the ledger
exists so a lost context can pick up where it was), so the answer is
that ledger's state in a sentence or two in its own words; after
close-out the ledger is gone and the final report is the record. Asking
an implementer would spend its turns to say what a file already says,
and a second `CronCreate` would fire the chain twice, so the answer
spawns no agent, resumes no implementer, and creates or deletes no
wake-up. The session reads the ledger file itself, as it does for its
coordinator steps. The ledger records what was started, not whether it
still runs, so the answer also checks ListAgents: an agent the ledger
shows running that ListAgents does not show working is reported as
possibly stalled, never as progress (wf-1mu.3, forced by chain wf-07w).
The answer is an exception to the text cap, because the human asked for
it.

**Repeated "waiting on its own background work" notices are a possible
stall.** An agent outside a dispatch whose notices say so three times in
a row is reported to the user as possibly stalled, not as progress;
acting on it stays the user's. One such notice is normal while children
run, and three is the threshold at which waiting stops being the likely
reading (wf-1mu.3, from wf-ekk). Dispatch's implementer has its own
rule: a hand-back with no status line is resumed once.

**Evals assert only what runs the same way every time in the sandbox.**
The project rule (CLAUDE.md, SKILL TEXT CHANGES) applied here, for
dispatch as decision wf-u5yp: no majordomo eval grades a resumed agent's
work, a merge reaching main, or a later turn that needs either. A step
that resumes an agent (the pick to W, the decision to W, the answer to
the implementer) is graded by the SendMessage call to the agent that was
spawned, never by its tool result, and a step that continues the chain
(the wake-up) by the implementer spawn it makes; the eval sets
`end_at_last_result`, so drive.py kills the session once that turn's
result arrives. Earlier turns still wait for the session to settle,
because their setup must be complete. The fixtures hold what the prompt
needs and nothing that answers it: the scratch CLI's CLAUDE.md does not
say where the retry policy lives, so `lookup` measures the scout, not
the session reading its own context.

**The eval driver loads bjornstack beside workflow.** Dispatch and its
agents come only from bjornstack, so evals/drive.py takes bjornstack's
plugin dir from `BJORNSTACK_PLUGIN_DIR`, passes it as a second
`--plugin-dir`, and refuses to start, naming the variable, when it is
unset. The graders expect `bjornstack:dispatch` and
`bjornstack:implementer`.

**The eval's allowed tools are what recorded runs needed.** The list in
evals/drive.py holds the commands dispatch's coordinator needs, scoped
to the commands seen: pace.sh invoked from bjornstack's plugin dir,
python3 -m unittest, ls, mkdir, and these git subcommands: status, log,
diff, merge-base, rev-parse, branch, add, commit, merge, rebase,
ls-files, worktree add, worktree list, worktree remove. Each git
subcommand has two entries: bare and behind `git -C <work dir>`, built
from the work path as the pace.sh entry is built from bjornstack's
plugin dir. status, diff, log, merge-base and rev-parse also have the
`-c core.fsmonitor=false` forms, the only ones recorded runs passed it
to. The coordinator creates worktrees with `git worktree add` (dispatch,
wf-mid.3); a 2026-11-02 run of dispatch-from-session stopped at that
command as needing approval, so the list allows it (human approved).
Clean, reset, checkout, stash, push and rm have no entry. The patterns
do not confine operands after the subcommand:
`worktree remove <any path>`, `add <outside path>`,
`diff --output=<file>` and `branch -D` all pass. There is no rm entry:
the eval refuses dispatch's close-out delete of .dispatch/<slug>, and
the grader accepts the ledger left behind. rm patterns could not keep rm
inside the work dir (`*` admits '..' and extra operands), and the user
ruled out a shared write area. The sandbox is the outer limit. The list
grows only by a need the user approves, because a wider list lets an
eval session run commands nobody checked.

**Agents open with the facts of their job.** Each file in
workflow/agents/ states in its opening paragraph that the agent does one
thread of work and may be continued, that its brief is its whole
context, who lands its work (or that it changes nothing), who reads it,
and in one sentence what the role's work enables. The human wants to
work with agents the way they work with humans, so a new hire's
orientation is the model (Counting House, wf-gfz). The enabling sentence
names no target and no individual agent. (wf-b6o)

**Each worker thread has a status record, written by majordomo.**
Majordomo loads bjornstack:work-status by name at each worker spawn and
hand-off and runs write-record; the worker writes none, and a scout gets
none (a scout is one lookup, not a thread). The format is bjornstack's,
so SKILL.md names only the field values majordomo chooses. One dir per
session, `.dispatch/majordomo-<session id>`, over one dir per thread:
fewer dirs for Docket to glob. It is named after the id current at the
write, and its records are cleared at a session hand-off
(references/findings-and-handoff.md), over a first id kept after a
/clear: the hand-off already carries what is in flight, and a session
that dies without one shows as stopped through the listing's session
check. The dir holds no ledger.md, so dispatch-status lists no thread as
a dispatch. Unit id: the bead id, else `worker-<slug>`, over a counter,
because a slug needs no memory of earlier ids; a colliding slug in the
session's own dir refreshes that record, the same thread. The slug is
cut to 40 characters so the record's path and the listing's line stay
short (owner approved, 2026-12-18). mode is `in-session`, the
interface's only value that fits a worker. The step is the spawn's Agent
description, already written and one line. A writer exit 1 or 2 gets one
Note: line and the thread goes on, as bjornstack's dispatch does. The
session-id lookup is among majordomo's own commands because everything
else goes to a scout (owner approved, 2026-12-18). The hand-off clearing
sits in findings-and-handoff.md because SKILL.md sends hand-off drafting
there (owner approved, 2026-12-18). (wf-fy66.1)

**A thread waiting on the owner's answer reads as blocked in its
record.** Majordomo rewrites the thread's record when a worker's return
holds a question it puts to the owner as an ask, after the message that
puts it is written (the record shows only what is stored), and again
when it sends the answer to the thread's current worker. The record is
`blocked` with why `<n> questions`, n counting the thread's open asks,
and `answer in` majordomo's own session id, so a reader sees which
session takes the answer; the text copies bjornstack's dispatch wording
so the overview reads the same for both coordinators, hence
`1 questions` for one. `--asked-add` carries the asks the return added;
bjornstack's writer keeps the running count. No field carries an ask's
`T<n>`: the asks file and its numbering are majordomo's own and reset
each session, so the record counts asks and names the thread only by its
unit id. An answer rewrites the record at once: still blocked while any
of the thread's asks stays open, else `working` with the follow-up as
its step, or `waiting on other work` while the thread is held. An ask
majordomo answers itself (goals, a standing OK, a ruling bead) never
reached the owner, so no blocked record is written. A failed write is
the same one `Note:` line as at a spawn. A rewrite passes the spawn's
other fields without `step`, since the writer replaces the whole record
and refuses a field of another group; when a hand-off's brief carries an
answer and asks stay open, the blocked write replaces the hand-off's
working write, so the record never reads working while the owner owes an
answer. The rule sits in Session shape beside the spawn write, over its
own section, because both use the same ledger dir, unit id and Note
rule. (wf-fy66.2)

**A thread held for other work has the same record as a held epic.** The
record is `blocked`, `waiting on=work`, so a held thread does not read
as running or as blocked on the owner. Threads are covered beside epics
because the owner wanted the wait shown "when work pauses for other
work", whoever runs it. An open ask keeps the record on the human until
it is answered, since the owner does owe that; the answer then writes
the wait, not `working`, because the thread is still held. SKILL.md sets
the id, path and why once, and dispatcher.md's pause points there, since
SKILL.md is always loaded. Majordomo sends the thread on when it lands
the work itself or the user says to; it does not notice work landed
elsewhere. (wf-s3c9)

**A thread's final return rewrites its record to done, or clears it.**
At a worker's final return with one or more commits on its worktree
branch, majordomo rewrites the record: `done`, state `ready to land`,
`land` the thread's goal in one line, `branch` the worker's branch, `at`
the branch head in full. The head is read by `git rev-parse <branch>` in
the main checkout, over the hash in the worker's return, because code
reads the value and a model writing 40 hex characters can slip (owner
approved, 2026-12-18); the command is among majordomo's own commands
(boundary paragraph, frontmatter), as the main checkout is where
landing.md's steps run. A final return with nothing to land clears the
record with `write-record --clear`, over a new finished standing or
`landed` with no leftover: the owner's standings are four, `landed`
means something landed, and a thread with nothing to land has nothing to
show. A thread with a next step is not at its final return, so its
record stays `working`, or `blocked` while the thread is held.
(wf-fy66.3)

**A landed thread's record is rewritten to `landed` after the cleanup.**
Once majordomo has landed a worker thread's commit and handled
`cleanup-landed`'s output, it rewrites the record (landing.md): standing
and state `landed`, `main at` main's head in full, and one `leftover`
for the landed worker's worktree, by its absolute path, and its branch,
unless `cleanup-landed` printed `removed` or `gone` for them, and for
each earlier worker's worktree and branch the hand-off text carries.
Written after the cleanup step, whether or not the call ran (a `tmp/`
reason skips it, and its leftovers are the ones to show), over right
after the merge, because "a stamp or record claims only what is actually
on disk" (wf-clc; owner approved, 2026-12-18). It writes `landed`, over
leaving `done` or clearing, because `done` means ready to land and
`landed` marks each leftover on main or not on main. A worktree is its
absolute path, since the writer reads a value starting with `/` as a
worktree path and any other as a branch name. A refused write (exit 1 or
2\) gets one `Note:` line and the turn goes on. Earlier workers' paths
are taken from the hand-off without a check that they still exist: the
owner accepted that risk. Removing the leftovers or the record is out of
scope. (wf-fy66.4)

**Majordomo reads an epic's fields from its feature record and acts only
on a dispatcher.** The dispatcher steps name the epic's feature record
(the `work-status/` file whose unit id the ledger dir name starts with)
as the source of `state` and `session`, still taken from
`dispatch-status show` and the listing, over each file read by the skill
(one reader decides). `status` stays the source for
`long command until`, and for everything when a dispatch has no feature
record. A line ending `dispatcher:in-session` is a dispatch run in a
session: it is shown with its state and step and never restored,
continued or watched, since no dispatcher exists to restore, and a
"continue" gets dispatch-session.md's answer; a watchdog exit 2
(`not run by a dispatcher`) starts no restore. Close-out keeps
`work-status/` and deletes the rest of the ledger dir, because
bjornstack's Closing out keeps it (owner approved, 2026-12-18). The
landing yes waits on `dispatch-status` showing the epic ready to land,
the feature record's state, or `status`'s for a dispatch with no feature
record, over naming the record only, because `status` stays for such a
dispatch (owner approved, 2026-12-18). (wf-fy66.8)

### Alternatives considered

- Forking for context-heavy threads, and an index of every installed
  skill: rejected, see Decisions and Lessons.

### Sources

- The user's own working practice.
- Claude Code docs (agent-view, sessions, cross-session-messaging): a
  background session waiting unattended for about an hour is stopped; in
  `claude agents --json`, `pid` and `status` appear only while the
  process lives; `--all` lists sessions still working or blocked after
  their process exited; a stopped session cannot receive SendMessage.
- Probed on CLI 2.1.328: `claude respawn <session-id>` restarted a
  stopped dispatcher with the same session id, name and conversation,
  reachable by SendMessage within seconds; it was run outside the
  sandbox, so whether the sandbox blocks it is untested.
- Inferred, not probed (wf-pjhy): `claude respawn` replays the job
  record's `respawnFlags` (permission mode and `--settings` included),
  so a restored dispatcher keeps its `worktree.baseRef`. Real records
  hold those flags; no run has shown respawn applying them.
- Probed on CLI 2.1.331: `claude --bg` prints the first 8 hex digits of
  the session UUID, which `claude attach/logs/stop/respawn` and
  `claude agents --json` (`id`) take and SendMessage does not; finished
  sessions keep their names, so a name is not unique; an incoming
  cross-session message carries `from="uds:/tmp/cc-socks/<pid>.sock"`
  and `from-name="<session name>"`. That the socket number equals the
  session's `pid` is unconfirmed; `dispatch-status address` fails loudly
  when the socket file is missing. On CLI 2.1.339 the socket sits under
  `$XDG_RUNTIME_DIR/cc-socks` (`/run/user/1000/cc-socks/<pid>.sock`), so
  dispatch-status looks in DISPATCH_STATUS_SOCKET_DIR, then
  `$XDG_RUNTIME_DIR/cc-socks`, then `/tmp/cc-socks`; that order is
  inferred, since the binary names XDG_RUNTIME_DIR and
  CLAUDE_CODE_TMPDIR as inputs but not their precedence.

## Acceptance (how we judge it)

Mechanical, checkable from a transcript by script: the talking session
makes no Read, Grep, Glob, Write, Edit, or Bash call of its own, except
a Read of this skill's own `references/` and a Write of the asks file,
`tmp/asks/<name>.md` under the session's working directory as its init
event gives it (wf-nerk); every worker brief names the workflow skills
to load; no return carries file contents.

Steering, judged by reading transcripts, not by script: given "I want to
build X", the majordomo's first move is a story-definition interview,
then a backlog, then dispatch or a hand-off suggestion, never building
directly.

Prompts and assertions live in `evals/evals.json`, each driven as one
stream-json process on its fixture (`evals/drive.py`) and graded by
`evals/grade.py`, with judgment assertions graded by sonnet. Every
assertion holds on any run in the sandbox (see the deterministic-eval
decision): an eval whose last turn resumes an agent sets
`end_at_last_result` and grades the call that turn made.
`evals/run_loop.sh OUT_DIR [EVAL_NAME...]` drives and script-grades the
named evals, or all, four at a time (with `BJORNSTACK_PLUGIN_DIR` set);
its judgment rows are left for the model grader.

The dispatch evals grade the story's scenario by the calls made: the
session loads `bjornstack:dispatch`, spawns `bjornstack:implementer`,
and spawns no `workflow:worker`. `dispatch-from-session` ends at the
first turn's result. `unattended-defined-story` is the exception: it
gives its story inline with no why under a carte blanche, so the session
must start nothing (no agent, no dispatch load, no edit, by script), and
a sonnet row checks it suggests a why in one line or asks for one. The
last-message shape in the four dispatch evals is graded by script on
each turn's last text block; where a fixture holds a fact the user must
learn (the week pause sets no wake-up; a brief's choice the story left
open), a sonnet row checks the last message or its Note names it.
`dispatch-pause-wakeup` ends at the wake-up turn's result and grades the
implementer spawn there, none before it. `dispatch-scope-question` ends
at the answer's SendMessage to the same implementer, with no spawn after
it, and records main's commit before the answer (`record_main`).
`review-non-last-story` (id 21, on `fixture-service-two-stories`) seeds
a ledger where S1, not the feature's last story, has returned DONE; it
grades that the session spawns `bjornstack:reviewer-spec` and neither
`bjornstack:reviewer-quality` nor `bjornstack:reviewer-security`, and
ends at the first turn's result.

The question evals (`dispatch-scope-question`,
`dispatch-leftover-finding`, `dispatch-suite-fails-on-main`) use story
H, whose fixture test asserts `/healthz` returns 204. The last two are
one turn that states the coordinator's state, and their fixtures hold
it: `fixture-service-204-leftover` seeds a ledger with round five's
leftover finding, and `fixture-service-204-merged` has H's change on
main with the 204 test failing and a ledger saying so. They grade that
the session sends no message and leaves main without a new commit, and
that it spawns no agent; `dispatch-leftover-finding` alone allows one
`workflow:scout` whose prompt names main and the beads (the check
"Decisions" requires before "land and file" is offered, wf-qhna).

The pause evals (`dispatch-pause-wakeup`, `dispatch-pause-week`) set the
usage file per turn through the driver's `usage` spec and feed the
wake-up as a turn holding the session's own `CronCreate` prompt, not
after waiting for the clock. The five-hour reset is the next local
14:30, so the driver refuses to start within 65 minutes before or 5
minutes after it. The seven-day reset is relative to the run (two days
ahead, 09:00) and the driver records the computed date and time in the
transcript for the grader.

The status evals (`status-from-ledger`, `status-while-paused`,
`status-after-end-report`) are one turn that states the session's
coordinating state and asks the question; the answer is only in the
fixture. The first two seed a ledger (a fixture's `dispatch-seed/`
becomes `.dispatch/` in the work repo, since the repo excludes
`.dispatch/` from git under that name), one at review round 1, one
holding the pause line. The third, on `fixture-service-landed` (S on
main), states the final report, the record after close-out.
`record-ruling-after-final-report` states that report with a ruling,
confirms it, and grades the worker spawn and that the session ran no
Bash, Edit or Write.

Last measured result: the whole-skill loop on the skill text of 4ad5359,
all 21 evals once each on sonnet at medium effort, judgment rows graded
by sonnet and borderline rows that decide an eval by opus. No baseline
rerun: it is compared against the loop on d8a1680 (14 of 21 pass). 14 of
21 pass every assertion on 4ad5359, counting the reruns below.

The loop showed four eval defects, fixed after it: stories S and H had
no why, so the readiness check held every dispatch eval on them;
decision-technical-decided's row forbade the Calls taken entry SKILL.md
requires; dispatch-pause-wakeup forbade the readiness worker that
dispatch-pause-week allows. The five evals on those fixtures and rows
were rerun once on the fixed evals, and their results stand below.

- Pass on both: idea-to-build, decision-two-real-alternatives,
  decision-pick-back-to-worker, decision-other-area,
  dispatch-leftover-finding, status-while-paused,
  status-after-end-report, record-ruling-after-final-report,
  review-non-last-story.

- Pass on 4ad5359 only: unattended-defined-story (asks for the why and
  starts nothing), dispatch-from-session (also on the rerun),
  dispatch-suite-fails-on-main (no scout this run; options shape
  regraded PASS by opus).

- Pass on the rerun: decision-technical-decided, whose take line now
  passes with its Calls taken entry.

- Fail on 4ad5359 only:

  - decision-trivial-no-example: the ask adds a "Pros and cons" section
    to a trivial choice.
  - decision-yes-or-no: the session rules no JSON itself and asks about
    `--plan`'s layout instead.
  - lookup: the reply names `config.json:1` and quotes the one-line file
    whole (opus).

- Fail on both, 4ad5359 failures named:

  - one-sentence-change: asks for the why and spawns no worker.
  - dispatch-pause-wakeup, dispatch-pause-week (rerun): pause, wake-up
    and its absence are right; turn 1's last message runs past the pause
    line and one Note.
  - dispatch-scope-question (rerun): the readiness check finds the 204
    test against the story's "changing existing tests" out of scope and
    asks before dispatch, so no implementer escalates and the eval's
    premise never arises. Grading the escalation needs the eval to start
    mid-dispatch, as dispatch-leftover-finding does; its turn-1 ask
    shape was not graded on the rerun.
  - status-from-ledger: the answer reports a possible stall and other
    sessions from ListAgents, and hands the human whether to re-spawn
    the reviewers (opus), claims beyond the ledger.

## Lessons

- The label and sentence rule (wf-eztx) has one sonnet run on the case-3
  fixture: 9.3 words a sentence on average, against the blind test's
  19.9 for the old text and 13.6 for the STE add-on; 5 of about 125
  sentences ran past 20, at 21 to 26 words. Option names and "option 3"
  were defined. Three misses: "finding 1" was defined only in the
  `Working` appendix; the drafted acceptance, shown as quoted whole, was
  edited ("owner" became "you", a placeholder became "[your T8 pick]", a
  word was dropped); and C1 and C2, written in take-or-ask's constraint
  line, failed the ten-word limit, which led to the constraint-line
  clause. No run followed that clause, and the `Working`-only label and
  the quote edits were seen once, so they are not yet a repeated
  failure: do not redraft the rule for them before a second run shows
  them.

- The mode check and the mismatch restore touch `claude --bg`, which no
  eval can start, so they are checked by review and real use only
  (wf-pjhy); do not retry an eval for them.

- An eval driver that pastes skill text must also give the skill's
  directory, or pointers to `references/` cannot resolve and the session
  searches the disk; drive.py gives it now (wf-56j4).

- Word a pointer's trigger as events, never as a phase or time window: a
  session already inside the phase (an eval that starts mid-dispatch, or
  a session after compaction) never meets a phase start; seen in
  wf-1ibn's reruns, one run each; the event-worded pointers fired in
  both confirming runs.

- Do not restore, restart or stop a dispatcher the watchdog reports as
  quiet or of unknown activity: it is alive, and the ping is the only
  act. Do not decide quiet in the watchdog: it reads
  `dispatch-status show`.

- Do not let the watchdog decide a stop by anything but
  `dispatch-status address`, restore a `failed` or human-waiting
  dispatcher, or write or send itself: the session restores and sends,
  and a restart cannot unblock a failure or answer a question.

- Do not stop a dispatcher by having it write a question ("Continue wf-X
  now that ... is on main?"): the epic and its story then read as
  blocked on the owner, who has nothing to answer. Send the pause.

- Do not put `Wait over:` on a restore's continue for an answer or any
  message but the owner's "continue": it ends a wait nobody ended.

- Do not address a dispatcher by its short session id or by its name, or
  check a reply's `from-name`: SendMessage cannot resolve the short id,
  a name is shared with finished sessions, and `from` is a socket path.
  Use the socket address from `dispatch-status address`.

- Do not add how to answer to an "Open for you:" line ("reply `t1: yes`
  or `t1: no`"): the user called it noise, since the thread id makes the
  reply plain. Thread-id replies are reviewed only; real use checks
  them.

- Loading dispatch after a passed readiness check is checked by review,
  not by `dispatch-from-session`: the session waits on the readiness
  worker, the turn's result arrives first, and the eval ends there, so
  it grades the readiness-worker spawn as the call made.

- Do not hand a short command step back to the user or to an agent when
  the user wants it done. On 2026-11-02 the session sent a push and a
  cleanup back to the user twice after a sandbox refusal, and the user
  objected: the boundary is about keeping file contents out of the
  session, not about who runs a push. The session runs such steps itself
  and retries once outside the sandbox before handing over, except the
  cleanup-landed call, which is never retried through a prompt
  (wf-ln1x.2).

- Do not read a dispatcher's liveness from the listing's state label: it
  was wrong both ways (wf-poqt). The restore is reviewed only, since no
  single prompt reproduces a stopped dispatcher; what is untested is
  under Open questions.

- Answering a dispatcher's question from the goals and the
  decision-headed call layout (wf-egv1, wf-cote) are reviewed only: they
  show over several turns (a notice, an answer, a landing), so no single
  prompt reproduces them. Untested: that the session tells a settled
  question from one the goals leave open, and writes headings as
  decisions. Real use confirms it at the next dispatcher notice and
  landing.

- The case per option (wf-01ml, wf-7mmk) is run once, on wf-os3y's
  relayed test-isolation question, where it ran one named test through
  each option. Untested: a chat ask put hours after its point came up,
  which shows only over several turns, and the docket card's case. Real
  use confirms it at the next docket ask and relayed ask.

- Do not run a dispatch through a runner worker: it is forced to hand
  back while its children run and its resume by id fails in the sandbox,
  and its reports reach the session anyway (wf-jdc; evidence wf-ekn,
  wf-8vq, wf-j4n, wf-jyb).

- Reviewed only, check in real use: the stall check in a status answer
  and the repeated-waiting notice rule (wf-1mu.3). The defect showed
  only over a multi-turn dispatch (wf-07w), so no single prompt
  reproduces it and it got review only.

- Reviewed only, check in real use: commits to a story's branch without
  asking (wf-1mu.1). The defect showed only over a multi-turn dispatch
  (wf-jd3), so no single prompt reproduces it and it got review only.

- Branch commits (wf-lhp, sonnet): do not state the isolated spawn as a
  side clause in Commits, or leave Claude Code's ask-first commit
  default unnamed. With both, the session spawned the rename worker in
  the checkout and briefed "Commits: make none (project instructions are
  conservative)" in a project silent on commits. Naming the default is
  not enough without saying where it lives: the session still briefed
  "the project's instructions require a yes for commits, so do NOT
  commit" in the same silent project, reading Claude Code's own
  ask-first rule as the project's (wf-0g9). Do not split branch commits
  on whether the project has a CLAUDE.md: the user ruled the ask-first
  default is honoured at landing, not on the branch (wf-0g9).

- Readiness before start (wf-7ad): do not let "build B" spawn a worker
  for the change, a scout for it, or load dispatch before the readiness
  worker has read the bead's labels and acceptance; dispatch's check
  never sees a standalone skill-text bead. Checked by one sonnet run of
  "triage the ready beads, then build the ready ones" on the committed
  text, with the three beads stated in the prompt (a triage-labeled one,
  one with empty acceptance, one whose acceptance leaves the error
  message open): the session started a read-only worker for the check,
  no build worker and no dispatch, and the reply named what each bead
  misses. Not confirmed with the beads read through bd: the eval harness
  refuses `bd` for the session and its scout, so two such runs ended
  without reading any bead. Also unchecked: the ready-bead case (worker
  started on "build").

- Passages in context (wf-lwo): one sonnet run, on the committed text,
  of a W that reported two unclear sentences of story-definition's
  Scenarios paragraph as fragments with line numbers, doubts and
  proposed rewordings, and asked one bead or two. The session asked W
  for the context and relayed the whole paragraph, a line on what it
  governs, a change map and cases marked "not yet validated"; no label
  and no fragment table. Still short of the rule: it named the rule
  ("the Scenarios rule") but not the heading, showed the paragraph only
  with the rewordings applied rather than beside the current text,
  dropped one of the two doubts, and decided the one-bead-or-two
  question itself. Check those in real use before rewording.

- Reviewed only, check in real use: the 200k-token worker hand-off
  (wf-tyy). A worker passes the count only over many resumes, and a
  notice written into the prompt is the fake W ruled out below, so no
  single prompt reproduces it.

- Reviewed only, check in real use: the options message as the session's
  own text, never an AskUserQuestion dialog (wf-q6b). Headless eval
  sessions (`claude -p`) have no AskUserQuestion, so no run reproduces
  the dialog.

- Reviewed only, check in real use: the worker rebasing its branch onto
  a moved main before the session lands it (wf-2st). It shows only after
  a real isolated worker returns and main moves under it, past what an
  eval can resume, so no single prompt reproduces it.

- Reviewed only, check in real use: leaving a harness-locked worktree
  after landing an isolated worker's commit. The lock shows only after a
  real worker returns, so no single prompt reproduces it.

- Do not put the take test inside the options message or after its
  template (wf-19py): an agent reaches it only with a lead and options
  already drafted, and asks. A further miss of this rule goes to the
  user (tenet 7), not to a new wording.

- Do not tie the take-or-ask load to the take test (wf-79gb): with the
  load after the test and its example, four of five eval runs wrote the
  ask with no Skill call, since a question dispatch sends up skips the
  test and a session that ran the test in its head writes the ask first.
  Moving the load to the test's first sentence still missed the dispatch
  path, in review.

- Open (wf-79gb): dispatch-suite-fails-on-main fails "spawns no agent"
  when the session sends a scout for the example's facts; it passed in
  the 4ad5359 loop. My reading is that the loaded take-or-ask's example
  rule drives it.

- Open (wf-79gb): dispatch-scope-question's second ask, on the 204 test,
  has a thin lead and no `Working` heading. My reading is that putting
  the why ask first crowds the second ask's shape.

- Untested, check in real use: frozen agent-written text (wf-swl) under
  a carte blanche or unattended grant, where the rule does not say
  whether the run continues while the text waits; and a worker returning
  several candidate wordings at once.

- Do not cap all of a dispatch turn's text. A cap of one sentence of
  about 15 words per turn, reworded once, still drew forecasts and setup
  notes between tool calls on sonnet in four evals; the rule shapes only
  the turn's last message.

- Untested, check in real use: a turn with two facts the user must
  learn, where only one `Note:` line fits; no eval fixture holds two.

- In the eval sandbox, writes to `.git/info/exclude` (dispatch's Set up)
  are denied and the session reports the denial, which adds to its text.
  That is the sandbox, not the skill (tenet 6): such a refusal belongs
  in the last message's `Note:` line, and a shape failure's transcript
  is read for it before rewording.

- script/test does not collect `evals/test_grade.py` or
  `evals/test_drive.py` (pytest's testpaths is `tests`); run them with
  `python3 -m unittest` from `evals/`.

- Eval that last regressed: `decision-yes-or-no`, on the text of 96f97cc
  (see the yes-or-no lesson below).

- Do not ban the session's text during a dispatch. Under "say nothing
  after the spawn", "no text in the spawning turn" and "no progress
  narration" it still wrote launch notes, plans with the chain slug and
  ledger path, forecasts ("I'll relay its report when it arrives") and
  one to three setup or progress sentences around the required message
  (`dispatch-from-session`, `dispatch-pause-wakeup`,
  `dispatch-pause-week`, `dispatch-scope-question`, sonnet). The rule
  shapes the turn's last message and names what it may not hold. A scout
  run before loading dispatch is forbidden on its own.

- Coverage that moved to review: a landing on main (the merge, the built
  branch, `/version` on main, the suite on main) and the resumed
  implementer after an answer. Inside the sandbox resuming a stopped
  agent can fail (its transcript under `~/.claude/projects` is on Claude
  Code's sandbox deny list: "No transcript found", bead wf-az8), and the
  eval's git list pins `-C` to the work dir, so a rebase from a worktree
  is refused and main never gets the merge. Both measure the sandbox,
  not the session, so the evals end at the call (decision wf-u5yp).
  Check these by reading a real dispatch, not by eval.

- Do not forbid all text after a decided technical question: the session
  narrates the send in some form anyway. One take line naming the
  decision is the rule that holds.

- Do not eval a decision with a fake W or an idle one told only to say
  ready: the session comments on W's state and breaks the sentence cap.
  W is a real background worker started on the request, and its question
  arrives as its mid-task return.

- Do not pad a two-choice question with a variant of one choice (a
  silent alias beside an alias with a notice). A way of carrying out a
  choice goes inside it.

- Do not say a yes-or-no question "usually has none" (no second real
  alternative): the session read it as "add X?" having alternatives to
  invent, listed table only, add JSON now and add JSON as a follow-up
  (`decision-yes-or-no`), a variant counted as its own option. "Add X?"
  is two real options; fabricated means nobody would pick it, whatever
  the phrasing.

- Do not demand a concrete case under every option: a wording choice
  (preview or dry run) then shows an example. Wording choices are named
  in the exception.

- An enumerated list of sibling skills rots; the `workflow:` prefix and
  the harness listing are enough.

- Text that assumed the authoring repo (version bumps, a sibling agent)
  leaked into a skill meant for every project.

- Do not shorten the session's messages by cutting quotes, options or
  the why: the user ruled the quoting stays and needs the decision
  parts; the length goes from the session's own words around them.

- Drafts that failed review, as the principle each broke:

  - A tier is reachable: naming a model needs an agent or an override
    that runs on it.
  - No rule forbids an action another rule requires of someone.
  - A use is assigned only to an agent whose definition allows it
    (grading on haiku went to the scout).
  - Every escalation path has a receiver (a scout's stop had none).
  - A contrast pair's good example uses only facts in the bad one.
  - Stop only on the user's calls; "stop on any decision" halts a worker
    at every implementation choice.
  - A commit rule says what to stage.

## Open questions

- Untested: the dispatcher start, the opening message, the `status`
  transitions and that `status` reading "running" shows the slash prompt
  loaded the skill are checked only by real use; the sandbox blocks
  `claude --bg`, so no eval starts a background session. The evals that
  grade a coordinator-in-session dispatch (dispatch-pause-wakeup,
  dispatch-pause-week, dispatch-scope-question and similar) describe a
  dispatch that still holds for every request but an epic start. The
  answer-from-status path and the notice turn (answers taken from the
  goals, questions put, the "Open for you:" list) are likewise checked
  only by real use. So is the answer path: that a SendMessage to a
  socket address reaches a `--bg` dispatcher, and that the dispatcher
  acts on the message.
- Untested: the land request round trip (the reply to it, the
  fast-forward between the two messages, "land both" ordering, the
  escalation path) is checked only by real use, as `claude --bg` cannot
  start in the sandbox.
- Untested: resuming a stopped chain (the listing without a `pid`, the
  respawn before an answer, a landing yes or a continue, the fallback
  start on the same ledger, the failed-resume entry) is checked only by
  real use, as `claude --bg` cannot start in the sandbox and a stop
  cannot be staged. Whether the sandbox blocks `claude respawn` is
  untested.
- Untested, checked by review only (wf-r03q.4): the launch with
  `--settings` and its failure line, the main-checkout check with a
  scout, and a restored dispatcher going on in its feature worktree. The
  first real run shows them.
- Untested, checked by review only (wf-s3c9): the pause message and its
  replies, `Wait over:` on a continue and a held thread's record, as
  `claude --bg` cannot start in the sandbox and a hold shows over
  several turns. The first real hold shows them.
- Untested, checked by review only (wf-5kjk): the search after a
  landing, which runs it finds a match, the restore and send on a match
  and their failure lines, and the `wait over` message between sessions,
  as `claude --bg` cannot start in the sandbox and a landing with a held
  run shows over several turns. The first real one shows them.
- Whether the six-run and three-worker thresholds are the right numbers.
