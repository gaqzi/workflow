# Dispatch contract

What majordomo and a dispatcher know of each other: the files a
dispatcher writes for majordomo and `dispatch-status`, and their
messages. Anything not listed here is the dispatcher's own and majordomo
relies on none of it.

## Where the files sit

Each dispatch has one ledger directory, `<name>` being
`<epic-id>-<slug>`:

- `.claude/worktrees/<name>/.dispatch/<name>/`, inside the dispatcher's
  feature worktree, named as the worktree is; or
- `.dispatch/<name>/` at the project root, for a dispatch started before
  dispatchers had worktrees.

It holds `ledger.md`, `status`, `questions.md`, `calls.md`,
`long-commands` and `work-status/`; close-out deletes all but
`work-status/`. The ledger path is the absolute path of `ledger.md`.
Majordomo reads `ledger.md` only to find the feature branch when landing
and, when continuing, the first story not recorded as landed and, when
`show` names no work, the last `waits for <work id> in <project>:` line.

## status

Rewritten whole on every change, and absent until the dispatcher's first
write. The feature record is the `work-status/` file whose unit id the
directory name starts with (format: `bjornstack:work-status`); `status`
is still read for `long command until` and, without a feature record,
for everything. One `<field>: <value>` per line, in order:

```
epic: <epic-id>
session: <session id>
state: running
story: <story-id>
questions: 0
written: 2026-11-16T14:03
long command until: 14:45 <command>
```

- `epic`: the epic id, matching `[A-Za-z0-9][A-Za-z0-9._-]*`.
- `session`: the dispatcher's session id, 8 hex characters or a UUID
  (`dispatch-status` refuses others); absent until majordomo's opening
  message arrives.
- `state`: one of the seven below.
- `story`: the story in flight; absent when none runs.
- `questions`: entries in `questions.md`, 0 when absent.
- `written`: local time of the write, to the minute.
- `long command until`: present only just before a command that
  `long-commands` records as running 20 minutes or more; `<HH:MM>` is
  the start time plus the longest recorded run of that command. Dropped
  at the next write after the command ends.

The states:

- `running`
- `paused until <time>`; `<date time>` for a week's pause
- `waiting on the human`: no story can run and entries are open
- `waiting on other work`: told to wait for it; asks nothing
- `ready to land`: the feature passed its checks; `Land <epic> on main?`
  is normally open
- `landed`: main holds the feature; close-out follows
- `failed`: the dispatcher stopped; the reason is a `questions.md` entry

## questions.md

Exists only while a question is open; only the dispatcher writes it. One
entry per question:

```
## <heading>: <question>
Category: <category>
<the recommendation and why>
<the alternatives>
```

The heading is the story id (`<story-id> #<n>` when it has several open
entries), or the epic id for a landing or its escalation.
`dispatch-status` splits and counts entries by lines beginning `## `.

The landing entry is `## <epic>: Land <epic> on main?`, category
`commit-land`. It recommends yes, with the review and suite result as
the why, over not now. It names the `calls.md` path, quotes each call no
rule settled with all its lines, names each rule-settled call by heading
and `Source:` line (or says there are none), and names the diff as
`<main head>..<branch head>` commit hashes.

## calls.md

Every call the dispatcher took without asking, one `## ` heading each,
plain text below, no other heading inside:

```
## <story id>: <the decision taken>
Impact: <what the decision is meant to bring about>
Rests on: "<the goal sentence, verbatim>" (<the story or epic it is quoted from>)
Example: <one concrete case and how it goes under the decision>
Asked: <the question as asked>
Why: <the recommendation's why and who gave it>
Checked: <an option not taken>: contradicts "<quote>" (<where>)
Source: no rule, over <the options it beat>
```

With no goal sentence behind it,
`Rests on: no goal sentence, the recommendation only`. `Checked:` lines,
one per option not taken, are in take-or-ask's record form. A call a
rule settled has only `Checked:` lines and
`Source: <the rule's file:line or bead id>, over <the options it beat>`.
`, over nothing else workable` ends a `Source:` line when nothing else
was listed. A guess is headed
`## <story id>: Guess: <the decision taken>`, with
`Rests on: no goal sentence, a best guess; unknown: <what was lacking>`.
A call is never counted in `questions` or answered.

## long-commands

One line per run of a command that took 20 minutes or more by the clock:
`<whole minutes> <command>`, the minutes in digits only, one space, then
the command. Any other line counts as no recorded run.

## Messages majordomo sends

All but the start prompts go by SendMessage to the dispatcher's address,
each named by its exact first line.

- Start prompt: `/bjornstack:dispatch <epic-id> as dispatcher`.
- Close-out start prompt, for an epic already landed:
  `/bjornstack:dispatch <epic-id> as dispatcher, close out after main landed at <head>`.
- Opening message: no fixed first line. It carries the dispatcher's
  session id and says the sender, the human's session, is the address
  for notices and replies. It may also carry the lines of a Continue, or
  `Grant: unattended` alone. The dispatcher replies nothing.
- Continue: `continue <epic-id> from <ledger path>`, with the line
  `Grant: unattended` when the grant is in force (without it the chain
  has none), and `Wait over: <work id>` to end that wait.
- Answer: `<heading>: <answer>`, the heading as `questions.md` shows it.
  The answer is the rest of the first line. One majordomo took rather
  than the user ends
  `(taken under the user's OK "<their words>", not the user's)` or
  `(taken from the goals "<goal sentence>", not the user's)`, and the
  second may be followed by a `calls.md` entry.
- Pause: `pause <epic-id> for <work id> in <project path>: <why>`,
  without ` in <project path>` for work in the same project.
- Land request: `land requested, main is at <head>, redo steps 1-4`.
- Main landed: `main landed at <head>, close out`.
- Re-address: `re-address <epic-id> from <ledger path>`.
- Quiet ping: `<epic-id>: quiet since <time>; what are you doing?`

The sender of the latest opening message, Continue or Re-address is the
recorded address of the human's session. The dispatcher acts on every
other SendMessage above only from that address.

## Messages majordomo receives

- Notice: `<epic>: <n> questions waiting`, sent after each `status`
  write that changes `questions`, with the new count, 0 included. A lost
  one loses nothing. When one cannot be sent, the dispatcher writes
  `failed` with an entry saying so, and sends none for that write. The
  dispatcher sends nothing else unasked.

Replies to majordomo's messages:

- `ready to land at <rebased head>`, to a Land request. When its fix
  round escalates, no reply: an entry headed with the epic id and its
  notice come instead, and the request stays pending.
- `<epic-id> not held: <state>`, to a Pause; one it takes gets no reply.
- The final report, to Main landed.
- `re-addressed`, to a Re-address.
- A reply beginning `sender mismatch`, to an Answer, Pause, Land request
  or Main landed from another address.
- A reply saying the message does not match: an Answer whose heading is
  no single entry's, a Main landed whose head main does not match, a
  Continue or Re-address with another ledger path, a `Wait over:` naming
  no standing wait, or a Pause with another epic or a refused value.
- One line naming the step in hand and what it waits on, to a quiet
  ping.
