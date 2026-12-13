# Dispatch contract

What majordomo and a dispatcher know of each other: the files a
dispatcher writes, which majordomo and `dispatch-status` read, and the
messages that pass between majordomo and the dispatcher. A dispatcher
is a background session running dispatch for one epic, started with
the prompt `/bjornstack:dispatch <epic-id> as dispatcher`. Anything not
listed here is the dispatcher's own and majordomo relies on none of it.

## Where the files sit

Each dispatch has one ledger directory, `<name>` being the epic id
followed by a slug:

- `.claude/worktrees/<name>/.dispatch/<name>/`, inside the feature
  worktree the dispatcher works in, its directory name the same as the
  worktree's; or
- `.dispatch/<name>/` at the project root, for a dispatch started
  before dispatchers had worktrees.

The directory holds `ledger.md`, and beside it `status`, `questions.md`,
`calls.md` and `long-commands`. The ledger path is the absolute path of
`ledger.md`. Majordomo reads `ledger.md` only to find the feature branch
when landing and the first story not recorded as landed when
continuing; its format is otherwise the dispatcher's. Close-out deletes
`status`, `questions.md`, `calls.md` and `long-commands` with the
ledger.

## status

Small, and rewritten whole on every change to any field, so it never
shows a state the chain has left. It is absent until the dispatcher's
first write; `dispatch-status` then shows the directory as
`<dir> no-status`. One field per line, `<field>: <value>`,
in this order:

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
- `session`: the dispatcher's own session id, 8 hex characters or a
  UUID; `dispatch-status` refuses any other. Absent until majordomo's
  opening message has arrived.
- `state`: one of the states below.
- `story`: the story in flight; absent when none runs.
- `questions`: the number of entries in `questions.md`, 0 when it is
  absent.
- `written`: the local time the file was written, to the minute.
- `long command until`: present only just before a command that
  `long-commands` records as running 20 minutes or more; `<HH:MM>` is
  the start time plus the longest recorded run of that command, then a
  space and the command. Dropped at the next write after the command
  ends.

The six states:

- `running`
- `paused until <time>`; `<date time>` for a week's pause
- `waiting on the human`: no story can run and entries are open
- `ready to land`: the feature passed its checks; `Land <epic> on
  main?` is normally open
- `landed`: main holds the feature; close-out follows
- `failed`: the dispatcher stopped; the reason is a `questions.md`
  entry

## questions.md

Exists only while a question is open. The dispatcher is its only
writer. One entry per question, in this shape:

```
## <heading>: <question>
Category: <category>
<the recommendation and why>
<the alternatives>
```

The heading is the story id, or `<story-id> #<n>` when that story has
several open entries; the epic id for the landing entry and for a
landing escalation. A story's lone entry keeps the plain id. Each entry
starts at a line beginning `## `; `dispatch-status` splits and counts
entries by those lines.

The landing entry is `## <epic>: Land <epic> on main?`, category
`commit-land`. Its recommendation is yes, with the review and suite
result as the why; its alternative is not now. It names the path of
`calls.md`, quotes each call no rule settled with all its lines, and
gives the count of the rest, or says there are none. It names the diff
to show as `<main head>..<branch head>`, both as commit hashes.

## calls.md

Every call the dispatcher took without asking. One entry per call, a
`## ` heading with its lines as plain text below it and no other
heading inside it:

```
## <story id>: <the decision taken>
Impact: <what the decision is meant to bring about>
Rests on: "<the goal sentence, verbatim>" (<the story or epic it is quoted from>)
Example: <one concrete case and how it goes under the decision>
Asked: <the question as asked>
Why: <the recommendation's why and who gave it>
Source: no rule
```

`Rests on:` reads `Rests on: no goal sentence, the recommendation only`
when no goal sentence backs the call. A call a rule settled has one
line under its heading instead, `Source: <the rule's file:line or bead
id>`. A call is never counted in `questions` and is never answered.

## long-commands

One line per run of a command that took 20 minutes or more by the
clock: `<whole minutes> <command>`, the minutes in digits only, one
space, then the command. Any other line counts as no recorded run.

## Messages majordomo sends

Each goes by SendMessage to the dispatcher's address (`uds:<socket
path>`, from `dispatch-status address <session-id>`), except the start
prompts. Each is named by its exact first line.

- Start prompt: `/bjornstack:dispatch <epic-id> as dispatcher`.
- Close-out start prompt, for an epic already landed:
  `/bjornstack:dispatch <epic-id> as dispatcher, close out after main
  landed at <head>`.
- Opening message: no fixed first line. It carries the dispatcher's
  own session id and says the sender is the human's session, the
  address for notices and replies. It may also carry the line
  `continue <epic-id> from <ledger path>` and the line `Grant:
  unattended`. The dispatcher replies nothing.
- Continue: `continue <epic-id> from <ledger path>`, with the line
  `Grant: unattended` when the grant is in force; without it the chain
  is under no grant.
- Answer: `<heading>: <answer>`, the heading as `questions.md` shows it.
  The answer is the rest of the first line. An answer majordomo took
  rather than the user ends `(taken under the user's OK "<their words>",
  not the user's)` or `(taken from the goals "<goal sentence>", not the
  user's)`, and the second may be followed by a `calls.md` entry.
- Land request: `land requested, main is at <head>, redo steps 1-4`.
- Main landed: `main landed at <head>, close out`.
- Re-address: `re-address <epic-id> from <ledger path>`.
- Quiet ping: `<epic-id>: quiet since <time>; what are you doing?`

The sender of the latest opening message, Continue or Re-address is
the recorded address of the human's session. The dispatcher acts on an
Answer, Land request, Main landed or quiet ping only from that address. Continue
and Re-address are acted on only when `<ledger path>` is the
dispatcher's own.

## Messages majordomo receives

- Notice: `<epic>: <n> questions waiting`, sent after each `status`
  write that changes `questions`, with the new count, 0 included. A
  hint: a lost one loses nothing. When a notice cannot be sent, the
  dispatcher writes `failed` with an entry saying so, and that write
  sends no notice. The dispatcher sends nothing else unasked.

Replies to majordomo's messages:

- `ready to land at <rebased head>`, to a Land request. When its fix
  round escalates, no reply: an entry headed with the epic id and its
  notice come instead, and the request stays pending.
- The final report, to Main landed.
- `re-addressed`, to a Re-address.
- A reply beginning `sender mismatch`, to an Answer, Land request or
  Main landed from an address that is not the recorded one.
- A reply saying the message does not match, for an Answer whose
  heading is no single entry's, a Main landed whose head main does not
  match, or a Continue or Re-address whose ledger path is not the
  dispatcher's own.
- One line naming the step in hand and what it waits on, to a quiet
  ping.
