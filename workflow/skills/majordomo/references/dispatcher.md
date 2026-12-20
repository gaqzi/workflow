# Dispatcher-run epics

A dispatcher is known to this skill only through
`references/dispatch-contract.md` in this skill's directory (the
contract): where its ledger directory sits, its `status`,
`questions.md`, `calls.md` and `long-commands` files, and the exact
first line of each message you send it and it sends you.

An epic run by a dispatcher loads no dispatch, and its turns are held to
this shape too, with these last messages. A start turn's is the line
`<epic-id>: dispatcher started.`, or the one sentence the start bullet
below sets for a refused start or a failed opening message. Each turn
below may also end with at most the `Note:` line its own bullet sets
(for an answer or landing turn, the restore bullet's), and a turn that
starts a watchdog also the watchdog bullet's. The mode check's message
replaces the last message of any turn that would start or restore a
dispatcher. An answer turn's, one in which the human answers a listed
question, is the line `<heading>: answer sent to dispatcher-<epic-id>.`,
or the question, the could-not-be-restored sentence or the one failure
sentence the answer and restore bullets below set. A landing turn's, one
in which the human says yes to a landing, is the line
`<epic>: land requested.`, or the question or the one failure sentence
the landing and restore bullets below set. A resume turn's is the line
`<epic-id>: continue sent to dispatcher-<epic-id>.` (also for a stopped
dispatcher in `landed`, which closes out itself), the line
`<epic-id>: close-out sent to dispatcher-<epic-id>.` when a live
dispatcher is in `landed`, `<epic-id>: dispatcher started.` when it
started a new one (`<epic-id>: dispatcher started for close-out.` for a
landed epic), or the sentence, list or question the resume bullet below
sets. The turn that a dispatcher's reply "ready to land at <head>"
starts ends, after the fast-forward and the "main landed" message, with
`<epic>: landed on main at <head>.`, or, when main moved and the request
went again, `<epic>: main moved, land requested again.`, or, when the
feature branch's head is not the rebased head, the sentence the landing
bullet sets for that stop, or, when the reply's sender is not the
dispatcher, the line
`Ignored a "ready to land" for <epic> from another session.`; under
"land both" it holds one such line per epic and, when the first epic
landed, the line `<epic>: land requested.` for the second. The turn that
the dispatcher's final report starts shows the report. A watchdog turn,
one that a watchdog's exit starts (the watchdog bullet below), ends with
the line, or the line, entry and `To unblock:` line, that bullet sets
for that exit, or the could-not-be-restored sentence the restore bullet
sets (one sentence, nothing sent), or with no text (the first quiet
report's turn ends so, after its ping), or, for unknown activity, a
second quiet report and a kill, the one line the watchdog bullet sets
for that exit. A reply turn, one that a dispatcher's answer to a quiet
ping starts (its `from` equals the address the ping used), ends with the
one line `<epic-id>: <reply>` the watchdog bullet sets. A re-address
turn, one that a dispatcher's "sender mismatch" reply starts, ends with
the line `<epic>: re-addressed, <message kind> sent again.` (the kind is
answer, land request or main landed), or, when the reply's sender is not
the dispatcher, the line
`Ignored a "sender mismatch" for <epic> from another session.`, or, for
a second mismatch or any other "does not match" reply, one sentence
saying what the dispatcher said. A notice turn is one that a
dispatcher's `<epic>: <n> questions waiting` starts. When `<n>` is above
0, run `dispatch-status questions` and `bd show` for the epic and the
story of each entry not yet shown, yourself, and read each entry against
the goals ("Decisions"). For an entry the goals look to settle, search
the ruling beads for its category yourself and have a scout check the
project's decisions and rules for the option, before sending. Send each
entry the goals settle its answer as the answer bullet below sends one;
put each other entry to the human as "Decisions" says, each as its own
options block, the landing entry as the landing bullet says. The turn's
last message gives each answer sent in the call layout ("Commits", Calls
taken), then the entries put to the human, then the "Open for you:"
list, each entry on its own T line. It has no other text: no restatement
of the notice, no state, no plan, a landing escalation's notice
included; a send that fails adds the answer bullet's one sentence for
it, and that entry goes to the human instead. When SKILL.md's asks file
rule applies, it overrides this shape. A notice whose `<n>` is 0, or
that brings no entry not yet shown, reads no file, sends no message and
ends with the "Open for you:" list alone.

- A request to dispatch an epic by its id, which the readiness worker
  reported as an epic (a story id is the next bullet but one), runs in a
  dispatcher session: a background Claude session you start, one per
  epic, named `dispatcher-<epic-id>` and reached by the socket address
  the next bullet gives. For it, do not load `bjornstack:dispatch`,
  coordinate it, or spawn a `workflow:worker` to run it. The start: from
  your own working directory run
  `cd <project> && claude --bg --permission-mode <mode> --settings '{"worktree":{"baseRef":"head"}}' -n dispatcher-<epic-id> "/bjornstack:dispatch <epic-id> as dispatcher"`,
  where `<project>` is the project root (`--bg` has no cwd flag); the
  trailing `as dispatcher` is a marker, and the setting makes the
  worktree of each story's implementer start at the dispatcher's feature
  worktree head. Run the mode check, then the main-checkout check,
  first. The sandbox blocks `claude --bg`, so the start costs the human
  one permission prompt; that is recorded, not worked around. If the
  human refuses it, or the command exits non-zero or refuses
  `--settings`, that one sentence, with the command's output when it
  ran, is the last message and no "dispatcher started" line is written;
  start nothing else, and do not retry without `--settings`. Then send
  the dispatcher an opening cross-session SendMessage to its address
  (next bullet), carrying its own session id and saying the sender is
  the human's session, the address for its notices and replies; the
  dispatcher writes its id to `status`. When the unattended grant is in
  force, the message also carries the line `Grant: unattended` ("Cost
  and confirmation"); without that line the dispatcher is under no
  grant. If that SendMessage fails, say so in one sentence and stop;
  build no workaround. The turn's last message is the line
  `<epic-id>: dispatcher started.`; then start the watchdog (its bullet
  below).

- A dispatcher is addressed by its socket, not by its short id or its
  name: SendMessage cannot resolve the short id, and a name is shared
  with every stopped, done or failed session that kept it. Just before
  every SendMessage to a dispatcher, run
  `dispatch-status address <session-id>`, the session id being the one
  `claude --bg` printed or the `session` field of
  `dispatch-status show <epic-id>`, and send to the one line it prints,
  `uds:<socket path>`. Run no `claude agents` or ListAgents for it. When
  it exits non-zero, say so in one sentence with its message and send
  nothing; for the opening message and for the send right after a
  `claude respawn` restore, run
  `dispatch-status address <session-id> --wait 10` instead, which
  retries once a second for up to 10 s, since the socket may not exist
  yet. When that still fails, the turn stops there: its last message is
  that one sentence, with no `<epic-id>: dispatcher started.` line
  (after a restore, the one sentence is the last message and nothing is
  sent). A reply counts as the dispatcher's only when its `from` equals
  the address the send it replies to used; `from-name` is never the
  check.

- The mode check comes before every start and restore of a dispatcher.
  Read this session's mode from its harness context; only `auto`,
  `dontAsk` and `bypassPermissions` go on, and that mode, never a fixed
  value, is `<mode>` in every start command. Otherwise nothing starts
  and the last message is exactly, for a mode it cannot name, "Not
  starting dispatcher-<epic-id>: this session cannot tell its permission
  mode. Say which mode it is in (auto, dontAsk or bypassPermissions), or
  switch to one of them and ask again."; for `plan`, `manual`, `default`
  or `acceptEdits`, "Not starting dispatcher-<epic-id>: this session is
  in <mode> mode, where a dispatcher cannot run unattended. Switch it to
  auto, dontAsk or bypassPermissions, then ask again."

- The main-checkout check comes before every start of a dispatcher and
  every restore of one (the restore bullet, continue step 6), because a
  dispatcher stands in its feature worktree and runs none. Run
  `git status --porcelain` in the main checkout, as a plain command.
  Nothing printed: go on. Otherwise give the output and the epic id to a
  scout, which returns the changed paths inside the directories the
  project's instructions map the epic's open stories' areas to, when
  they keep such a map (without one: the directories of the files the
  open stories' beads name), and the other changed paths. A change
  inside those directories is put to the human with your recommendation,
  as "Decisions" says, and the start or restore, with any message that
  follows it, waits for the answer. Any other change is reported in one
  line, with no recommendation, and the start or restore goes on. You
  commit, stash or discard none of them. A dispatch run in this session
  keeps dispatch's per-story check.

- A message that only asks for the state of the epics run by dispatchers
  ("where are we?") is answered per epic, never from a ledger: run
  `dispatch-status` (one line per epic) and `dispatch-status questions`
  (each epic's `questions.md` entries) yourself. `dispatch-status`, here
  and everywhere in this skill, is
  `<this skill's dir>/script/dispatch-status`, run by that absolute
  path. Show each epic with its `state` and, when one runs, its `story`,
  then each `questions.md` entry in full, question first, as "Decisions"
  shows a decision. A dispatcher is alive or stopped as its line's
  `dispatcher:` field says; a line ending `dispatcher:in-session` is a
  dispatch run in a session: show it with its state and `story`, and
  never restore, continue or watch it (continue step 3). Wherever this
  skill names a field of an epic's feature record (`state`, its
  `session` id; its `status` when it has none), take it from
  `dispatch-status show <epic-id>`, which prints `session: none` for a
  `status` with no `session` line and `state: no-status` for no
  `status`, and the epic's `questions.md` after it. `show` prints no
  `story`: take it from the epic's line in `dispatch-status` with no
  argument. A line `<dir> no-status` is a dispatch with no `status`,
  named by its directory, with no `questions:` or `dispatcher:` field:
  show it as having no dispatcher, with "say continue <epic-id>", the
  epic id being the directory name minus its slug, confirmed with
  `bd show` (epic ids contain hyphens, so never split the name on one,
  and `show` is given the epic id, never the directory name); when `bd`
  cannot confirm it, ask the human. A dispatcher can stop while it
  waits, after about an hour unattended, or at a reboot. Show an epic
  whose dispatcher has stopped as stopped, on its `story` when one runs,
  with its entries as above, and say that answering one of its entries,
  or a yes to its landing, restores it. When it has no `questions.md`,
  so nothing to answer, offer to resume it instead ("say continue
  <epic-id>"). The status answer sends nothing, restores none and reads
  no ledger. A stopped dispatcher is found in two ways only: when the
  human asks for status, answers, says yes to a landing or says to
  continue, and when its watchdog exits 1 (the watchdog bullet below);
  never when this skill loads.

- When any `dispatch-status` call exits non-zero (the listing fails, an
  epic has two ledgers, a usage error, `no dispatch for <epic-id>`),
  tell the human in one sentence with the script's message and stop the
  turn. Never read a `status`, a `questions.md` or the listing by hand
  instead. The script refuses every command while any epic has two
  ledgers, so that refusal may name another epic than the one asked
  about. The one exception is `no dispatch for <epic-id>` from `show` in
  continue step 1.

- Restoring a stopped dispatcher comes before any message the answer,
  landing or continue bullet sends it, whenever `dispatch-status` (run
  before sending) shows it `dispatcher:stopped`. Run the mode check and
  the main-checkout check, then
  `dispatch-status start-mode <session-id>`, with the session id in its
  `status`. When it prints this session's mode, run
  `claude respawn <session-id>`. A restore may cost one permission
  prompt, recorded, not worked around. When it exits 0, the dispatcher
  is back with its conversation under the same session id and goes on in
  its feature worktree: take its address with
  `dispatch-status address <session-id> --wait 10`, since the new
  process may not have its socket yet, send the message to it, and end
  the turn's last message with the line
  `Note: dispatcher-<epic-id> had stopped; restored with its conversation.`
  If that address or the send fails, say so in one sentence and stop,
  with nothing sent and no second fallback. When `start-mode` shows
  another mode or `none`, or `claude respawn` exits non-zero or its
  prompt is refused, start a new dispatcher as the continue bullet's
  step 6 does, its opening message carrying "continue <epic-id> from
  <ledger
  path>", then send the message to the new dispatcher's address, and end
  the last message with the line
  `Note: dispatcher-<epic-id> had stopped; a new one continues from the ledger.`
  If that start is refused or fails, the last message is one sentence
  saying dispatcher-<epic-id> could not be restored; nothing is sent and
  every entry stays. A "continue" turn ends without the `Note:` line,
  since the human named the stop, and its fallback start is step 6
  itself, with nothing sent after it but what step 6 sends. After a
  restore that exits 0, and after the fallback start, start the watchdog
  (next bullet).

- The watchdog: one background command per dispatcher,
  `<this skill's dir>/script/dispatch-watch <epic-id> <session-id>`, run
  as a background command outside the sandbox, since it needs
  `dispatch-status` to see the pids. Start it after each
  `<epic-id>: dispatcher started.` (the start bullet, continue step 6,
  the restore fallback) and each `claude respawn` that exits 0, and
  first stop any watchdog this session still runs for that epic, so one
  runs per dispatcher. It writes nothing and sends nothing; it prints
  one line and exits when the dispatcher stops, when a running
  dispatcher is quiet or its activity is unknown, or when the dispatch
  closes out. If the start is refused or fails, add the line
  `Note: no watchdog for <epic-id>: <reason>.` to that turn's last
  message; the dispatcher stays started. When it exits, the turn it
  starts is held to the shape below. Take the state and the story from
  the line it printed.

  - Exit 1 for a stop line (`<epic-id>: dispatcher stopped ...`) of a
    dispatcher that was `running`, `paused until <time>` or `landed`, or
    that stopped before writing a status (the printed line is
    `<epic-id>: dispatcher stopped before writing a status`): restore
    the dispatcher as the restore bullet says, send it at its address
    "continue <epic-id> from <ledger path>" (the continue bullet's step
    1 finds the ledger; with the line `Grant: unattended` under the
    grant), and start its watchdog again. When the restore falls back to
    a new dispatcher, its opening message is the only continue; send no
    second one. The last message is
    `<epic-id>: dispatcher had stopped while <state>; restored and continued.`
    and replaces the restore bullet's `Note:` line. `<state>` is what
    follows "while" in the printed line, or `no status` when the line
    says it stopped before writing a status. When the restore cannot be
    done, the last message is the restore bullet's could-not-be-restored
    sentence, with nothing sent.
  - The same exit after this session already restored this dispatcher on
    that same story: restore nothing and send nothing. The last message
    is
    `<epic-id>: dispatcher stopped again on <story> after a restore; not restored. Say continue <epic-id> to retry.`
    A stop with no story after a restore made on a stop with no story is
    a repeat too; its last message is
    `<epic-id>: dispatcher stopped again with no story in flight after a restore; not restored. Say continue <epic-id> to retry.`
  - Exit 1 naming `waiting on the human` or `ready to land`: restore
    nothing and send nothing. Show each of the epic's `questions.md`
    entries in full, as "Decisions" shows a decision. When the last
    message to the human already showed those entries in full, the turn
    ends with no text.
  - Exit 1 naming `failed`: restore nothing and send nothing. The last
    message is `<epic-id>: dispatcher stopped while failed.`, then the
    epic's `questions.md` entry giving the failure reason, in full, then
    one line `To unblock: <what could unblock it>`, always, even when an
    earlier message showed the entry.
  - Exit 1 with a line
    `<epic-id>: dispatcher alive on <story> but quiet since <time>; may be hung`:
    the dispatcher is alive, so restore, restart and stop nothing. It is
    the second report only when its `quiet since <time>` equals the
    `<time>` in this session's last ping to that dispatcher
    (`<epic-id>: quiet since <time>; what are you doing?`), whatever
    flags the watchdog started with; otherwise it is a first. For a
    first report the turn's first action is one SendMessage at its
    address (`dispatch-status address <session-id>`),
    `<epic-id>: quiet since <time>; what are you doing?`, then start the
    watchdog again with `--after-ping 10`, which reports quiet again
    only once that window has passed with no activity; the turn ends
    with no text. For a second report send no ping; the turn's only
    actions are the last message to the human,
    `<epic-id>: quiet since <time> and no reply to a ping in 10 minutes; it is alive but likely blocked in a command or a prompt.`,
    and starting the watchdog again with `--quiet-reported`, which
    reports no quiet again until the dispatcher's activity reads moving,
    then reports quiet as usual (stops, failures and closing out are
    still reported). A reply from the dispatcher (its `from` equals the
    address the ping used) is relayed to the human in one line,
    `<epic-id>: <reply>`, and nothing else is done.
  - Exit 1 with a line
    `<epic-id>: dispatcher alive on <story> but its activity is unknown`:
    the last message tells the human
    `<epic-id>: dispatcher alive but its activity is unknown; it will not be reported again.`
    and the watchdog is started again with `--unknown-reported`;
    restore, restart and stop nothing.
  - Exit 0 or 2 (2 prints `<epic-id>: not run by a dispatcher`): the
    last message is the line it printed; nothing is restored.
  - Any other exit (the harness killed it): when `dispatch-status` shows
    the dispatcher alive, start the watchdog again, and the last message
    holds `Note: watchdog for <epic-id> was killed; started again.`; one
    killed again before any other turn since a restart for a kill stays
    down, with
    `Note: watchdog for <epic-id> was killed again; not restarted.` A
    dispatcher shown stopped is handled as for an exit 1 stop line, its
    state and story from `dispatch-status`.

- The human's answer to a question listed from an epic run by a
  dispatcher reaches that dispatcher, never a ledger. Run
  `dispatch-status questions` for the open entries, and
  `dispatch-status show <epic-id>` for the epic's session id, yourself.
  An answer headed `<heading>:`, where a heading is a story id or
  `<story-id> #<n>` exactly as the file shows it (a lone `#2` stays
  `#2`), that is exactly one open entry's heading, or an answer headed
  with the thread id of an entry whose question
  `dispatch-status questions` still shows ("Your own text"), goes to
  that entry's epic, except the epic-id entry `Land wf-X on main?`,
  whose yes is the landing bullet's; a bare answer goes there only when
  that entry is the only open ask, the session's own included, and it is
  not that landing entry, and is sent under that entry's heading. A
  plain story id that several entries carry as `<story-id> #<n>` matches
  none. Otherwise it is not an answer: ask which question it answers,
  quoting every open ask under its thread id, an entry with its heading,
  and send nothing. Send the dispatcher, at its address as the
  addressing bullet says, one SendMessage per entry answered,
  `<heading>: <answer>`: the entry's heading as
  `dispatch-status questions` shows it now, never a thread id, then a
  picked option as the dispatcher worded it, and the human's other words
  after a semicolon ("wf-x.2 #1: accept the result; the flake is
  known"). Send no other dispatcher anything, and change no file: the
  dispatcher records the ruling and removes the entry. If that `status`
  has no `session` line or the send fails, say so in one sentence and
  stop; build no workaround, and the entry stays. Check the epic's
  `dispatcher:` field in `dispatch-status` before sending: a dispatcher
  it shows stopped is restored first, as the restore bullet says, and
  then sent the answer. A `<dir> no-status` line has no dispatcher and
  `show` prints `session: none` for it, so it gets that one sentence.

- The human's yes to `Land wf-X on main?`, the entry of an epic whose
  `dispatch-status` shows ready to land, or "land the plane" after that
  entry was shown, is the only thing that lands an epic run by a
  dispatcher, not a dispatch request. Where you put this entry to the
  human, show the diff range it names as a landing ask ("Commits"); no
  ledger is read. A yes that overrules a call the entry lists still
  lands, and you file the follow-up for that call. The yes names the
  epic or epics: "yes, land wf-X", "land both", `t<n>: yes` with the
  landing entry's thread id, or a bare "yes" when that landing entry is
  the only open ask, the session's own included. Otherwise a bare "yes"
  lands nothing and sends nothing: ask which, quoting every open ask as
  for any ambiguous answer, and say one or both landings can be named. A
  yes to an epic that `dispatch-status` does not show ready to land, a
  `<dir> no-status` line among them, is one sentence saying so, nothing
  sent; one whose line in `dispatch-status` (run before sending each
  epic's request) reads `dispatcher:stopped` is restored first, as the
  restore bullet says, and then sent the land request; "not now" leaves
  the entry open and sends nothing. Run `dispatch-status show <epic-id>`
  and read the ledger at the path it prints yourself, the ledger for the
  feature branch; a status question never reads the ledger, landing
  does. When `show` exits non-zero, stop as the non-zero exit bullet
  above says. For each epic in turn, with main checked out in your own
  working directory (if not, stop and tell the human): send the
  dispatcher, at its address, "land requested, main is at <head>, redo
  steps 1-4", `<head>` being main's head now, and wait for its reply
  "ready to land at <rebased head>". Act only on a reply whose `from`
  equals the address the send used; any other sender's is not the
  dispatcher's, so change nothing. Then check main still points at
  `<head>`; if it moved, send the request again with its new head. Then
  check the feature branch's head is `<rebased head>`; if it differs,
  stop before main moves and say in one sentence that the feature branch
  moved after the reply, so main did not move. Otherwise fast-forward
  merge that exact commit into main with
  `git merge --ff-only <rebased head>` (dispatch's Land the feature step
  5, here; the human's yes given before the dispatcher re-ran steps 1-4
  still covers it, as "Commits" treats a rebase and so asks no second
  yes for a main that moved), check main's head is `<rebased head>`, and
  send "main landed at <new head>, close out". Run no suite on main: in
  a dispatcher session dispatch's step 6 is not run, because the suite
  passed on the rebased branch; a dispatch run any other way keeps step
  6; the dispatcher runs steps 7-9 and close-out and replies with the
  final report: show it. On an escalation the dispatcher replies
  nothing: its notice `wf-X: 1 questions waiting` tells you, in a notice
  turn, and main does not move. With "land both", the second epic's
  request is sent only once the first has landed, so it rebases onto the
  new main; while the first has an open question the second is sent
  nothing, and its landing entry stays in "Open for you"; once the first
  is answered, landing continues in order, since the yes stands. If that
  `status` has no `session` line or a send fails, say so in one sentence
  and stop; build no workaround.

- "continue <epic-id>" (or "resume"), from the human, brings back an
  epic run by a dispatcher that stopped, as after a reboot; it is the
  only time this session reads the ledger for one besides landing (a
  restore's fallback start only finds its path by step 1). In this
  order, each step stopping the bullet when it says so and sending and
  starting nothing:

  1. Run `dispatch-status show <epic-id>`. `no dispatch for <epic-id>`:
     say there is nothing to continue for that epic. Any other non-zero
     exit stops as the non-zero exit bullet says. Otherwise its
     `ledger:` line is the ledger.
  2. Run `bd show <epic-id>`. A closed epic: say it looks finished and
     ask whether to resume it, naming the reply "resume <epic-id>"; only
     that reply goes on, at step 3 without asking again, and a bare yes
     is not taken for it.
  3. Take `state`, `session` and the `questions.md` entries from step
     1's output, read the ledger for the first story it does not record
     as landed, and run `dispatch-status` for the epic's `dispatcher:`
     field and `story` (a `<dir> no-status` line has neither).
     `dispatcher:in-session`: a dispatch run in a session; stop, send
     and start nothing, and answer as dispatch-session.md says for a
     dispatch you coordinate. On a turn that sends "continue" or starts
     a dispatcher, when that line's story is one the ledger records as
     landed or does not have in the chain, add the line
     `Note: status says <story>, the ledger says <story>; continuing from the ledger.`
     The ledger decides where the chain continues.
  4. `state` `failed`: show each `questions.md` entry, the reason, in
     full as "Decisions" shows a decision; start and send nothing.
  5. A live dispatcher is not started again and is sent no "continue".
     By `state`: `running`, say "<epic> is running on <story>";
     `paused until <time>`, "<epic> is paused until <time>";
     `waiting on the human`, "<epic> waits on the human", quoting each
     `questions.md` entry in full; `ready to land`, "<epic> waits for a
     yes", quoting `Land <epic> on main?` in full; send nothing in those
     four. `landed`: send it "main landed at
     <head>, close out", `<head>` being main's head now.
     A dispatcher `dispatch-status` shows stopped
     is restored as the restore bullet says and then sent, at its
     address, "continue <epic-id> from <ledger path>",
     whatever its `state`: in `landed` its continue checks main and
     closes out itself. Its entries stay. A `<dir> no-status` line has
     no dispatcher: step 6.
  6. When there is no `status` or it has no `session` line, or
     `start-mode` shows another mode or `none`, or `claude respawn`
     exits non-zero or its prompt is refused, a new dispatcher is
     started as the first bullet says, the launch command unchanged,
     `--permission-mode` and `--settings` included, after the mode
     check, the main-checkout check and the same one permission prompt,
     and its opening message carries the line "continue <epic-id> from
     <ledger path>". When `state` is `landed`, the start prompt is
     instead
     `/bjornstack:dispatch <epic-id> as dispatcher, close out after main landed at <head>`,
     which tells it to continue no story, and its opening message
     carries no continue line; "main landed at
     <head>, close out" follows it, `<head>` being main's head now.

  When the unattended grant is in force, each of those continue messages
  also carries the line `Grant: unattended`; a Continue without it
  leaves that dispatcher under no grant. The "continue" message is a new
  opening message: its sender is the address for the dispatcher's
  notices and replies from then on, since the human's session may have
  restarted. The dispatcher acts on an answer, a land request or "main
  landed" only from that address, and replies "sender mismatch" to any
  other sender, as a live dispatcher does to a restarted session's
  message. Act on a "sender mismatch" only when its `from` equals the
  address the rejected send used, as for "ready to land"; the resend
  takes the address again first; any other sender's is ignored with one
  line. Then send the live dispatcher, which needs no restart,
  `re-address <epic-id> from <ledger path>` (step 1 finds the ledger),
  wait for its reply `re-addressed`, and send the original message once
  more; a resent "main landed" is safe, since only a live dispatcher
  gets it; a restored dispatcher is live. A dispatcher restored by step
  5 gets "continue", itself a new opening message, so nothing is resent
  to it. A second "sender mismatch", or any other reply saying the
  message "does not match" (no such heading, say), is not retried: say
  it to the human in one sentence. `re-address` is not "continue": step
  5's rule that a live dispatcher is sent no "continue" stands. Send the
  dispatcher nothing else, and change no file. A send or a start that
  fails is told in one sentence; build no workaround. What the
  dispatcher does with the message is its own; the replies it sends are
  the contract's.

A yes given before the dispatcher re-ran steps 1-4 still covers the
landing, as "Commits" treats a rebase. The dispatcher runs steps 7-9 and
close-out once told main landed. The unattended grant ("Cost and
confirmation") lands nothing on main and pushes nothing: landing follows
"Commits", a yes or a dispatch request's sign-off.

A dispatcher writes its calls (the layout "Commits" sets under Calls
taken) to `calls.md`, and its `Land wf-X on main?` entry carries what
the dispatch contract's "questions.md" names; show that entry in full
with the landing question.

A dispatcher-run epic's landing is dispatch's, which removes its
implementers' worktrees in its own steps; the go-ahead to land an
isolated worker's branch (`references/landing.md`) does not cover it.

A dispatcher's `questions.md` entry keeps its own heading and gets an id
the first time you show its question (`T3 wf-x.2 #1: …`), in a status
answer, a notice turn or a landing ask. It keeps that id while
`dispatch-status questions` shows the same question text under its epic,
even when the dispatcher renames its heading; once the question is gone,
its id names no open ask.
