# rex-review: design record

For maintainers. Not referenced from SKILL.md. It is the current state:
what the skill is for, the rules in force and why.

## What and why

An agent hands a long text to the human in a Rex tab beside its session,
so the session's context stays small and reviewing and replying is
easier. The human's notes come back as a bracketed paste plus Enter into
the asking pane.

## Decisions

- Only `RexTerminal` in `scripts/review` names or runs rex. review.vim
  calls the helper through `$REVIEW_HELPER`, never rex (a test checks
  the script never names it). SKILL.md tells agents to call only the
  helper to open a review. Every helper command runs as the whole Bash
  call, nothing chained (`; echo`, `&&`, pipe, redirect, `cd`,
  `$(...)`): Claude Code keeps a call sandboxed unless every part
  matches an exclusion, so a chained `; echo EXIT=$?` failed on Rex's
  socket. A bare call shows a non-zero exit in the tool result anyway.

- A review file stands alone: it opens with each question in full with
  its full options, then holds the text itself, never a path, line range
  or bare id in place of the text, and never what only the session said;
  at most one line comes before the questions. The human reads it in a
  side tab without the session. Forced by: "the file didn't contain the
  question, just the options"; "now I'm relitigating what I already
  answered. the format would've been better to have that full section up
  top"; "the preamble is long. let's aim for condensed version"
  (wf-sebc); "No bare bead ids: say what each is and why it matters"
  (wf-5uik); "reading like this and not getting the files makes it hard
  to work with" (wf-6l84); "I can't see the lines here, this guide is
  useless because none of the text i shere" (bjornstack bs-qm8).

- The helper is Python 3.15, standard library only, no jq; it parses
  rex's `--json` itself.

- The review tab runs the helper as `<interpreter> <helper> edit|wait`,
  the interpreter being the one the asking helper runs on
  (`sys.executable`), and review.vim calls it back as
  `$REVIEW_PYTHON $REVIEW_HELPER`, never through its shebang. Evidence:
  Rex starts a tab's command with the Rex server's PATH, not the
  session's, and on a machine whose only python3 is a project's Nix
  flake the tab failed with python3 not found (wf-s2pw). Starting the
  tab in the project's directory does not help: direnv loads a flake
  only from an interactive shell's hook.

- State is under the real home's
  `.local/state/rex-review/<queue key>/<item>/` (`item.json`,
  `notes.md`), the home read from the user database. The environment
  cannot redirect it (ruling wf-yji0): the helper runs outside the
  sandbox, so a redirected root would let a forged environment steer its
  writes. The internal commands refuse paths outside that root. The
  queue key is the absolute path of the project's main checkout (the
  parent of git's common dir, so a worktree shares its main checkout's
  queue), sanitized to `[A-Za-z0-9._-]` plus the first 8 hex of the
  path's sha1 so two paths never share a key. The Rex session is not
  part of it: one queue and one tab serve every checkout and every Rex
  session of a project.

- The review tab is found by its label, never by a stored id: the helper
  lists the tabs of every Rex session (`rex ls --json`, then
  `rex window ls -s <id> --json` each) and takes the first whose label
  starts with `review: <project> (`. The tab lives in the Rex session of
  the first request and is never moved; with none found (a first session
  that has gone included) `open` creates one in the requester's session.

- The tab is labeled `review: <project> (<n>) from <session name>`: the
  project is the base name of the main checkout, n the reviews open or
  waiting, and the session name (as `rex ls` shows it, recorded in the
  item when it is queued) is that of the review open in the tab; with
  none open the suffix is left out. The label is renewed when a request
  queues behind the tab and when the tab moves to the next review,
  through the tab's own session; a failed rename is a warning, never an
  error. `open` outside a git repository is refused, after the other
  refusals. A failure to read the session name stops `open` before any
  write.

- The outcome is decided by the quit typed, not by file state: `:w`/`ZZ`
  and a plain `:q` on unmodified notes are saved; `:q!`/`ZQ` are
  discarded; vim killed or hung up is abandoned. Saved submits the
  notes; discarded and abandoned send the abort notice. A tab closed by
  hand counts as an abort, noticed at the next `review open`. The notice
  is sent once, and no send is ever retried.

- A send that fails (a closed pane) is shown, not retried. Saved notes
  are written to `<state>/unsent/<UTC stamp>-<slug>.md` (exclusive
  create, so no file is overwritten; slug from the thread up to its
  first colon, only `[A-Za-z0-9._-]`, capped at 100) with a trailing
  newline, and the tab shows
  `review: could not send to pane P; notes saved to <file>. Enter to close.`
  A failed abort notice saves nothing; the tab shows
  `review: could not send to pane P. Enter to close.` A failed
  `end discarded` (a typed `:q!`/`ZQ`) is shown in the tab and final:
  the item is aborted with the notice counted as sent. Only a failed
  `end abandoned` (no quit typed: hung up or killed vim) leaves the item
  aborted with the notice unsent, so the next `review` command prints
  `review: could not send to pane P` on stderr (without resending) and
  does its own job. A vim dying from a signal (`v:dying`) never prompts:
  the failure is already recorded for the next command. The pane in
  these messages is always the item's recorded block. Saved files are
  never deleted.

- Reviews queue, one at a time. Every `review open` takes an exclusive
  flock on `<queue>.lock` (a file beside the queue directory, so the
  queue holds only items), reads the queue, then looks for the review
  tab, and stores the new item as `queued` with the next `seq`. Two
  helpers at once queue in arrival order and create one tab. A request
  made while a tab exists, with or without an open item, only queues and
  prints `review: queued <thread> (<n> in queue)` (n counts the open
  item and those waiting). With no tab, the first waiting item becomes
  `open` and gets a new tab, and an item that was open in a tab closed
  by hand is aborted (its notice sent once). The promoted item is chosen
  as the edit loop chooses: a waiting item whose file is gone is skipped
  and its asker told; if every waiting item is skipped, nothing opens:
  stderr `review: no such file: <path as given>`, exit 2, no tab. If the
  tab cannot be opened, that item goes back to `queued`, the new item is
  removed and the command exits 1.

- Item states: `queued`, `open`, `submitted`, `aborted`, `unsent`,
  `skipped` (its file was gone when its turn came). Order is by `seq`
  (arrival), never by directory name. An item that does not have the
  known shape makes the queue unreadable:
  `review: cannot read queue <path>`, exit 2, no terminal call.

- The tab runs `review edit <item-dir>` as a loop: run nvim on the item,
  or vim when nvim is not on the PATH the helper passes to Popen
  (neither: `review: cannot find nvim or vim on PATH` on stderr, the
  item ends as discarded, exit 1; because not every machine has neovim
  as vim); when the editor returns with the item still open (killed),
  end it as abandoned; then, under the queue lock, open the first
  waiting item, or return so the tab closes when none is left, and then
  record that the tab is closing in `<queue>.closing` (beside the queue,
  like the lock). `review open` still looks for the tab first, but
  treats a tab it finds as gone while that marker exists: it opens a new
  tab and clears the marker. The lock is not reentrant, so the unlocked
  take-next is shared by the edit loop and `open`'s promote. A waiting
  item whose file is gone is skipped and its asker gets
  `review: no such file, skipped`. A hangup returns at once: vim's own
  `end abandoned` handled the item. The tab gets no new terminal action.

- Notes are sent as written; only trailing blank lines are dropped.

- The notes file opens with the header, then one bare lowercase `t<n>:`
  line per ask of the reviewed file (a heading `#... T<n>:` or a line
  that is only `t<n>:`, any case), in file order, once each, each
  followed by a blank line; the cursor ends the first one, else it is on
  line 2. The helper computes the lines (`seed_reply_lines`) and passes
  them to vim as REVIEW_SEED, because pure functions get fast tests and
  vim tests are slow.

- The file argument of `open` and `replace` is refused as usage (exit 2)
  when its absolute path has a control character (below 0x20 or 0x7f),
  before the existence check: the path is pasted into a terminal.

- `--thread` is refused as usage (exit 2), before any terminal action or
  write, unless it is non-empty and holds only letters (Unicode,
  `str.isalpha`), digits, space and `. , : - _ / # ' "`. The thread is
  pasted into a terminal, so everything else, tab included, is refused.
  Parentheses are out because interactive zsh expands the header's
  arguments and a glob qualifier such as `/(e:'cmd':)` runs its code.

- The skill's settings snippet needs an absolute path: a `~` exclusion
  does not match an absolute-path call (wf-yji0). The agent shows it
  with the helper's real path filled in, never a placeholder standing
  for it: given `P` and `P *`, the user asked "what's P and `P*`? it
  sounds very wide" and "so the helper has the terrible name P?"
  (bjornstack bs-0xn8).

- The review tab is placed right of the requesting pane's tab (the
  REX_SESSION/REX_BLOCK of the `review open` call that creates or
  recreates it, not the promoted item's),
  `rex window move ... --after <block.window_id>`. Later requests do not
  move it. A placement failure is a warning on stderr; the tab and item
  stay open.

- `gc` in the notes window shows the pane that asked: review.vim runs
  the helper's `show <item-dir>`, which inspects the item's block for
  its window, runs `rex do session.select`, then `rex focus`. It needs
  Remote Control on in Rex (a one-time human step, in SKILL.md). Stderr
  "not accepting actions" on any step is RemoteControlOff; "not found"
  on the inspect or focus step is PaneGone (on select it is a plain
  error). Both print a `review: ` message to stdout and exit 1; vim
  shows it as an error message. Any other failure is reported on stderr,
  exit 1.

- Holding (wf-dylq.9): ending an open item (saved, discarded or
  abandoned, a hand-closed tab included) holds the other queued items of
  the same pane (session and block) and every item of it still held from
  earlier notes (re-held, held_for updated to the newest notes; ruling:
  the pane can still affect anything downstream of it), but only when
  the send reached the pane; the paste then ends with
  `review: held <n> item(s) for recheck; run review held`. Held is an
  item state, counted in the tab label, never opened by the queue. An
  item queued after the hold is not held. The id the agent uses is the
  item's seq. When nothing else waits and items are held, the tab shows
  `waiting: <thread of the ended review> rechecking <n> item(s) (r releases all)`
  (the earliest-held group's thread, the count of all held items)
  instead of closing, polls the queue state and reads `r`, which
  releases every held item. An item that appears queued (another pane's,
  or a `release`/`replace`) opens in that tab. `review held`, `release`
  and `replace` act only on the calling pane's items; Every review
  command (`open`, `held`, `release`, `replace`) releases held items
  whose pane `pane_exists` says is gone, the caller's own pane included,
  and `held` opens a new tab (`review wait <queue>`, the waiting screen)
  when none exists.

- The view moves only while the human is in the session (wf-dylq.10):
  when a request's own review opens at once and the port's active pane
  (`active_pane(session)`) is the asking pane, the helper shows the new
  tab's focused pane (`tab_pane`). When the last review ends (the tab is
  closing, no item queued or held) and the active pane is the tab's own
  pane (found through the port: `find_review_tab` for the last item's
  project, then `tab_pane`; never env REX_BLOCK), the helper shows the
  pane that queued the last item that ran; a gone pane is silent, the
  view stays where Rex puts it. A queued request,
  `held`/`release`/`replace` and a hung-up or closed tab move nothing. A
  failure to move is a warning on stderr and never fails the command.

- The review tab is marked while a review waits for the human
  (wf-dylq.11): the vim showing a review runs `review mark <item-dir>`
  as it opens and writes what it prints to its own terminal (never
  `rex send`, which would type into vim): `echoraw()` in vim,
  `chansend(v:stderr, ...)` in nvim. `mark` takes the queue lock, so an
  `open` that moves the view to the tab finishes first, then prints the
  port's `waiting_marker` (OSC 7501, blocked, kind question, app
  rex-review, id review, msg the base64 thread) only when the active
  pane of the tab's session is not the tab's pane; else nothing. A
  failing `mark` marks nothing and never stops the review. Whenever a
  review in the tab ends, vim runs `review unmark` and writes the port's
  `clear_marker` before the `end` call (marked or not). Each item's vim
  marks again, since Rex drops the record when its writer exits.

- Each review tab has a secret token, so only the tab can end its
  review. Without it an agent could end a review the human had open: a
  forged abort, with the human's notes dropped. Whoever creates a tab
  (`promote`, `open_waiting_tab`) draws a token, stores its sha256 in
  `<queue key>.tab` beside the `.lock` (under the lock), and passes the
  token in the tab's command (`edit <dir> <token>`,
  `wait <queue> <token>`); the tab gives it to vim as `REVIEW_TOKEN`.
  `edit`, `wait`, `end`, `show` and `mark` refuse ("review: not this
  queue's review tab", exit 2) unless it matches, after the path check
  and before any read, write or terminal call. `unmark` only prints a
  marker and is unguarded. Option not taken: vim writes the outcome
  itself. `edit` and `wait` stay callable by the agent and a headless
  vim ends the item, so the token guards all five. It rests on the agent
  not reading the tab's argv or environment (sandboxed processes cannot
  inspect others); this is unchecked against Rex's own `window ls`
  output.

- Two security findings are accepted, not fixed (the user: "to be able
  to use rex we need to trust those, it's working as designed and
  intended; fixing that security problem would break the
  functionality"). `review open` trusts `REX_SESSION` and `REX_BLOCK`
  from the caller's environment (`pane_of_asker` in `scripts/review`),
  and falls back to `rex whoami --json` for one that is unset. And
  `file_problem` says whether a sandbox-denied path exists, existence
  only, never contents. Tenet 9 defers both.

## Not verified

- That `rex do session.select` and `rex focus` say "not accepting
  actions" with Remote Control off (the "not found" case and every other
  call ran against real Rex with Remote Control on, wf-cj8y).
- Whether the auto-mode classifier lets the helper's calls through.
- OSC 7501's on-screen look, and that Rex clears the record when the
  view reaches the tab; the contract run reads only the record.

## Lessons

- The chained-call defect (a call with `; echo EXIT=$?` stayed
  sandboxed) needs real Rex and a later turn, so no eval reproduces it.
  The rule was checked by review only. Do not add an eval for it.
