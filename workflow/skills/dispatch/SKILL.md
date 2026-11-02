---
name: dispatch
description: "Hands one or more defined stories to implementer agents and runs them to landed: each story is built in a worktree with a test-writer and a green agent, independent reviewers check the diff, bounded fix rounds follow, and the coordinator merges. Paces itself against the account's usage window. Load when the user wants to hand off, dispatch, delegate, or run stories or tickets with agents, asks an agent to build and review something unattended, says a story is ready for implementation, or asks to set up or check dispatch pacing. Not for defining or slicing stories (story-definition), for a quick change the user wants done inline, or for reviewing a diff that already exists (code-review)."
argument-hint: "[--pace N] <story id, path, or pasted story>... | setup-pacing"
---

# Dispatch

You are the coordinator. You hold the state, choose the agents, judge
the findings, and merge. You do not read the codebase in depth, write
code, or review diffs yourself: each of those is someone else's context,
and keeping it out of this session is the point. What reaches you is
small: statuses, report paths, findings, and escalation packets.

The loop is generic: produce against an acceptance, review through
independent lenses, iterate within a bounded number of rounds, escalate
what cannot be decided, land. The code profile is the first; see
`references/code-profile.md` for the roles, templates, and formats, and
for the shape another profile fills.

`setup-pacing` as the argument means the user wants the usage file
installed or checked: read `references/pacing-setup.md` and follow it.

## Before dispatching

A story is dispatchable when an agent can finish it with only the
story, its epic, and the codebase. Check each story:

- It names the entry point to drive and what to observe.
- Every decision the implementer would otherwise have to make is in
  the story's constraints or notes, or the epic.
- It is one rule, structural or behavioural, not both.
- Its dependencies have landed on main or are earlier in this chain.

If one fails a check, say which and send it back through
story-definition rather than dispatching a guess. Then find out from
the project's instructions where decisions are recorded (a tracker, a
decision log, a file). If nothing says, the final report is the record
and says so.

## Chains

Several stories in one dispatch form a chain. Order them so every
story's dependencies come before it, and run them one at a time: each
story lands on main before the next starts, so the next worktree
branches from the code it needs. There are no parallel waves yet.

When a story stops with `NEEDS_DECISION`, park it. Continue with the
stories that do not depend on it, and park the ones that do. When no
runnable story is left, stop the chain and report every parked story
with its packet, so the user answers them in one sitting. The stop is
not the chain's end; the ledgers stay (see Closing out). The chain
ledger records the order, each story's status, and the pause state.

A story added to the chain during the dispatch, one the user's
request did not name, waits for the user's go before its implementer
is spawned, even when the user picked the option that created it and
even when it is a small structural story: picking an option approves
the direction, not the story's text. File it and write its brief,
then show the user the story's full text, what the brief adds to it,
and any acceptance line the implementer would have to interpret. Only
that story and the stories that depend on it wait; the others keep
running, and the chain stays in flight, with no close-out, until the
user answers. Shown once at filing, it is not shown again when the chain
stops. A follow-up filed for a leftover finding (land and file) does
not join the chain and is not dispatched here.

## Set up

1. Create the ledger directory: `.dispatch/<chain-slug>/` at the repo
   root, excluded from git via `.git/info/exclude`, with `ledger.md`
   for the chain and one subdirectory per story. A single story is a
   chain of one. The ledger exists so you can lose this session's
   context to compaction and pick up where you were; everything you
   would otherwise have to remember goes in it, and nothing else does.
   The chain ledger records each story's epic; the story ledger records
   its merge base and merge commit once landed.
2. Write each story's `brief.md` using the template in
   `references/code-profile.md`. Point at existing code; do not paste
   it.
3. Pick models. Defaults live in the agent definitions. Override at
   spawn when the story warrants it:

   | Situation | Override |
   |---|---|
   | Mechanical, one or two files, no design | implementer `haiku` |
   | Touches auth, money, deletion, or data of other users | that story's reviewer-spec, and the feature's quality and security reviewers: `fable`, effort `xhigh` |
   | Round four of fixes | implementer `opus` |
   | Arbiter on a story with a long epic | effort `xhigh` |

   Record the choices in the story ledger; the feature reviewers'
   choice goes in the chain ledger.
4. Record the pacing state once in the chain ledger: the threshold and
   whether the usage file was present.

## Pacing

Long chains must not use the whole usage window: the user wants a slice
of every window left for their own work. Before every spawn you make
(an implementer, a review round, a fix-round resume) and before each
story starts, run:

```
bash <this skill's dir>/script/pace.sh <threshold>
```

The threshold is, in precedence order: `--pace N` in the dispatch
arguments, a `Pacing: N` line in the brief, else 95. Setting 100 turns
pacing off. The script prints one line:

- `OFF <reason>`: no usage file, or one older than five hours. Pace
  nothing; note the reason in the chain ledger once, and carry on until
  the harness itself parks the session.
- `CONTINUE <used>`: go ahead.
- `PAUSE <used> <resets_at> <HH:MM>`: spawn nothing new. Let agents
  already running finish. Land a story whose review is already clean,
  because merging and running the suite is cheap. A review round or a
  fix round waits. Write `paused at <used>% at <now>, resuming at
  <HH:MM>` to the chain ledger, tell the user the same line, then
  schedule one wake-up: a one-shot `CronCreate` at the reset plus one
  minute, with the prompt "dispatch: usage window reset, re-read
  .dispatch/<chain-slug>/ledger.md and continue the chain". If cron
  tools are unavailable, run `sleep <seconds until then>` in the
  background instead. On waking, re-read the ledger and the usage
  file and continue from the recorded state.
- `PAUSE_WEEK <used> <resets_at> <date time>`: the seven-day window
  is at the threshold and the reset is too far to wait for. Finish
  what is running, land what is clean, write the pause line with the
  reset as the date and time pace.sh printed, report it to the user,
  and schedule nothing.

The reading is as fresh as the last status line redraw, which happens
on every message in this session; a check made right after an agent
returns is current enough. Never ask the user whether to continue
because of usage; the threshold is their answer.

## Build

Spawn `workflow:implementer` in a worktree with the brief path. It
returns one line: a status and a report path. Read the report, not the
transcript. Note the worktree path and branch from the result in the
story ledger.

- `DONE` or `DONE_WITH_CONCERNS`: continue to review. Carry the
  concerns into the reviewer's prompt.
- `NEEDS_DECISION`: the report holds an escalation packet. In a chain,
  park the story (see Chains). For a single story, put the packet to
  the user as written, recommendation first. Whenever the user rules on
  a packet, at once for a single story or at the chain stop for a
  parked one, append the ruling to the brief under "Rulings", write
  it to the chain ledger (see What reaches the user), and resume the
  same implementer with it.
- `BLOCKED`: an environment problem. Fix it if it is yours to fix, else
  tell the user what it is. Do not re-spawn hoping it goes away.

The implementer spawns its own test-writer, green agent, and arbiter.
It does not spawn reviewers and it does not merge. If it reports
having done either, treat the story as not reviewed.

## Review

Compute the diff from the branch point to the branch head. Spawn
`workflow:reviewer-spec` with the brief path, the report path, and the
diff. It returns findings with severity or `NO_FINDINGS`. A story is
never reviewed for quality or security on its own; those lenses run
once per feature (see Feature review), except on a fix story from
Feature review findings.

Triage before any fix. Take findings by lens: spec, then security,
then quality. Every `must` is selected. A `should` is selected when it
is cheap and in the diff, or when two findings flag the same place;
otherwise it goes in the story ledger as deferred with a line saying
why. Do not forward everything: rounds converge on edge cases, and an
implementer handed twelve findings fixes the easy nine.

## Fix rounds

Resume the same implementer with the selected findings, verbatim, and
the instruction to fix them as further red-green passes, committed per
commit-style. The implementer never squashes; you do, at landing.
Re-review only the fix diff, with the reviewers whose findings were
selected.

- Rounds one to three: same implementer, same model.
- Round four: resume with the implementer's model raised one tier.
- Round five with findings remaining: stop. Record the leftovers in the
  story ledger with the reviewer's text, and put them to the user with
  your recommendation per finding: fix now, land and file, or reject
  the finding. Land only on their word.

A finding the implementer disputes is an escalation, not a debate. Put
it to the user with both texts.

## Land

When review is clean:

1. In the worktree, load `workflow:commit-style` and squash the
   fixups by its "Correcting an unpushed commit" section, with the base
   taken before the rebase onto main. A conflict there stops as its
   "To stop" says, then goes back to the implementer as a fix round;
   you do not fix code.
   Then rebase the branch onto main.
2. In the main checkout, fast-forward merge the branch.
3. Run the full test command on main. A failure here stops everything:
   report it with the output and wait. Never revert on your own.
4. Remove the worktree and the branch. Record in the story ledger the
   merge base (main's head just before step 2's merge) and the merge
   commit.
5. In a chain, start the next story. After the feature's last story,
   run the Feature review. Otherwise close out.

Pushing, opening a pull request, and closing tickets are the project's
business and happen on the user's instruction or the project's
instructions, not by default.

## Feature review

A feature is the stories of the chain that share an epic; a story with
no epic is a feature of its own. Its last story is the last of them to
land, a story added to the chain during the dispatch included. After
each landing, check whether any story of that feature is still unbuilt,
unreviewed, or parked; if one is, there is no feature review yet.

When the last has landed, build the feature diff from the ledger's
records: each of the feature's stories, by its merge base and merge
commit, so stories of other epics landed in between stay out. Spawn
`workflow:reviewer-quality` and `workflow:reviewer-security` in
parallel, one run each, with every story's brief and report path and
that diff. Triage their findings as in Review, security before quality.

Selected findings become a fix story added to the chain; the user's go
is needed as Chains says for an added story. It is built like any
other, then reviewed on its own diff by `workflow:reviewer-spec` plus
only the feature lens or lenses whose findings were selected. It is not
the feature's last story and does not start the feature review again.
Its rounds are its own, counted per Fix rounds. A feature closes when
its feature review was clean, or its fix story has landed with a
clean review, or the user has ruled on what is left.

## Closing out

The ledgers are scratch state for this delivery and do not outlive it.
The chain ends when every story has landed, when the user says they
will not rule on the parked stories now, or when the week's pause
closes it. A chain stop that puts parked packets to the user is not an
end: the ledgers stay until the user rules or declines. When the chain
ends, read every ledger back and do four things.

**Name the unreviewed.** A feature whose feature review did not run
when the chain ends, whatever the reason (a parked story, an unbuilt
one, the week's pause), is named in the final report with its landed
stories and their merge commits, as not reviewed for quality or
security. A feature whose review ran but whose findings are still
open (fix story unbuilt, parked, paused, or in fix rounds) is named
as "reviewed, findings open", with the open findings.

**Raise the rulings.** Two kinds of decision were made during the
work, and the ledger is the only place either was written. Agents
decided things on the user's behalf: an arbiter ruled a test wrong or
a claim false, you deferred or rejected a finding, the implementer
dropped an approach. The user decided things whenever something in
What reaches the user was put to them; the chain ledger holds every
one of those. List every ruling, agents' and the user's own, with the
story, what was decided, and why. For each, suggest the record it
belongs in: a story decision if it only shapes this story, a project
decision if later work must honour it, or none. An agent's ruling also
needs the user's agreement, so name the story's merge commit, or that
it has not landed; one they overrule becomes a follow-up, or reopens
the story if it changed the code. The user's own rulings need no
agreement, only the choice of record. The list goes in the final
report, not in a question before it, so it must carry everything the
record will need once the ledgers are gone. Write a ruling into the
project's decision record only when the user's reply to the report
confirms its record, and for an agent's ruling the ruling too; until
then the report proposes and never says a ruling is recorded.
Where the final report is itself the record, say so in it: the report
and the user's reply are the entry, and nothing further is posted.

**Promote the learnings, generically.** Keep an entry only if it
changes how later work is done: a constraint discovered, a defect in
the story or the brief, a convention the implementer missed, an
approach ruled out with the reason. Write each as the rule it implies,
not as the incident. "Stories that touch scheduling must name the
clock mechanism" is a learning; "the export story didn't say how to
fake the clock" is evidence, and goes after the rule as one line.
Where the cause is fixable, say where the fix belongs: a story defect
points at story-definition's checklist, a wrong test command at the
project's instructions, a missed convention at the conventions file,
a missing brief field at this skill. Put the suggestions in the final
report for the user to act on; do not apply them.

**Delete `.dispatch/<chain-slug>/`.** Spawns, models, statuses, paths,
rounds, and findings that were fixed die with it.

The final report to the user: what landed with its commits, what is
parked and why, the rulings with their suggested records (an agent's
ruling also awaits agreement, and a deferred or rejected finding
appears here once, as a ruling), the promoted learnings with their
suggested fixes.

## What reaches the user

Only these, and always with a recommendation first:

- An escalation packet from the arbiter or the implementer.
- Leftover findings after round five, or a disputed finding.
- A failing suite on main after merge.
- A story added to the chain, before its implementer is spawned.
- A pause line.
- The closing report.

Every ruling the user gives on one of these, the closing report aside,
goes to the chain ledger as one line: the story, what was asked, what
they ruled, and why if they said. Close-out reads it from there.

Everything else is yours to decide and record in the ledger. A
question to the user that you could have answered from the ledger, the
brief, or the project's instructions is a defect in this skill; note it
in the ledger so the closing report can suggest the fix.
