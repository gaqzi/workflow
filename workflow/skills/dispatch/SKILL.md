---
name: dispatch
description: "Hands one defined story to an implementer agent and runs it to landed: the implementer builds in a worktree with a test-writer and a green agent, independent reviewers check the diff, bounded fix rounds follow, and the coordinator merges. Load when the user wants to hand off, dispatch, delegate, or run a story or ticket with agents, asks an agent to build and review something unattended, or says a story is ready for implementation. Not for defining or slicing stories (story-definition), for a quick change the user wants done inline, or for reviewing a diff that already exists (code-review)."
argument-hint: "[story id, path, or pasted story]"
---

# Dispatch

You are the coordinator. You hold the state, choose the agents, judge
the findings, and merge. You do not read the codebase in depth, write
code, or review diffs yourself: each of those is someone else's context,
and keeping it out of this session is the point. What reaches you is
small: statuses, report paths, findings, and escalation packets.

The loop is generic: produce against an acceptance, review through
independent lenses, iterate within a bounded number of rounds, escalate
what cannot be decided, land. The code profile below is the first.
Other profiles swap the producer, the green check, the lenses, and what
landing means; see `references/code-profile.md` for the shape they fill.

Maintainers: the reasoning is in `DESIGN.md` next to this file. It is
not needed to apply the skill.

## Before dispatching

A story is dispatchable when an agent can finish it with only the
story, its epic, and the codebase. Check:

- It names the entry point to drive and what to observe.
- Every decision the implementer would otherwise have to make is in
  the story's notes or the epic.
- It is one rule, structural or behavioural, not both.
- Its dependencies have landed on main.

If it fails a check, say which and send it back through
story-definition rather than dispatching a guess. Then find out from
the project's instructions where rulings and findings are recorded
(an issue tracker, a decision log, a file). If nothing says, the
ledger is the record and the final report tells the user so.

## Set up

1. Create the ledger directory for this story: `.dispatch/<story-slug>/`
   at the repo root, excluded from git via `.git/info/exclude`. The
   ledger survives compaction; everything you would otherwise have to
   remember goes in it.
2. Write `brief.md` there using the template in
   `references/code-profile.md`. It carries the story, the epic context
   the story needs, the test command, the project's conventions
   pointer, the report path, and the escalation packet format. Point
   at existing code; do not paste it.
3. Pick models. Defaults live in the agent definitions. Override at
   spawn when the story warrants it:

   | Situation | Override |
   |---|---|
   | Mechanical, one or two files, no design | implementer `haiku` |
   | Touches auth, money, deletion, or data of other users | reviewers `fable`, effort `xhigh` |
   | Round four of fixes | implementer `opus` |
   | Arbiter on a story with a long epic | effort `xhigh` |

   Record the choices in the ledger.

## Build

Spawn `workflow:implementer` in a worktree with the brief path. It
returns one line: a status and a report path. Read the report, not the
transcript. Note the worktree path and branch from the result in the
ledger.

- `DONE` or `DONE_WITH_CONCERNS`: continue to review. Carry the
  concerns into the reviewers' prompts.
- `NEEDS_DECISION`: the report holds an escalation packet. Put it to
  the user as written, with the recommendation first. When they
  decide, record the ruling where the project keeps rulings, append it
  to the brief under "Rulings", and resume the same implementer with
  the ruling.
- `BLOCKED`: an environment problem. Fix it if it is yours to fix, else
  tell the user what it is. Do not re-spawn hoping it goes away.

The implementer spawns its own test-writer, green agent, and arbiter.
It does not spawn reviewers and it does not merge. If it reports
having done either, treat the story as not reviewed.

## Review

Compute the diff from the branch point to the branch head. Spawn the
three reviewers in parallel, each with the brief path, the report path,
and the diff: `workflow:reviewer-spec`, `workflow:reviewer-quality`,
`workflow:reviewer-security`. Each returns findings with severity or
`NO_FINDINGS`.

Triage before any fix. Order is spec, then security, then quality. Every
`must` is selected. A `should` is selected when it is cheap and in the
diff, or when two reviewers flagged the same place; otherwise it goes in
the ledger as deferred with a line saying why. Do not forward
everything: rounds converge on edge cases, and an implementer handed
twelve findings fixes the easy nine.

## Fix rounds

Resume the same implementer with the selected findings, verbatim, and
the instruction to fix them as further red-green passes. Re-review only
the fix diff, with the reviewers whose findings were selected.

- Rounds one to three: same implementer, same model.
- Round four: resume with the implementer's model raised one tier.
- Round five with findings remaining: stop. Record the leftovers in the
  ledger with the reviewer's text, and put them to the user with your
  recommendation per finding: fix now, land and file, or reject the
  finding. Land only on their word.

A finding the implementer disputes is an escalation, not a debate. Put
it to the user with both texts.

## Land

When review is clean:

1. In the worktree, rebase the branch onto main.
2. In the main checkout, fast-forward merge the branch.
3. Run the full test command on main. A failure here stops everything:
   report it with the output and wait. Never revert on your own.
4. Remove the worktree and the branch. Record the merge commit in the
   ledger and wherever the project keeps rulings.
5. Report to the user: what landed, the commits, deferred findings,
   rulings made, and anything the implementer flagged for a human.

Pushing, opening a pull request, and closing tickets are the project's
business and happen on the user's instruction or the project's
instructions, not by default.

## What reaches the user

Only these, and always with a recommendation first:

- An escalation packet from the arbiter or the implementer.
- Leftover findings after round five, or a disputed finding.
- A failing suite on main after merge.
- The final report.

Everything else is yours to decide and record. A question to the user
that you could have answered from the ledger, the brief, or the
project's instructions is a defect in this skill; note it in the ledger
so the skill can be fixed.
