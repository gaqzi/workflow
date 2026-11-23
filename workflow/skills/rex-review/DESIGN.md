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
  calls the helper through `$REVIEW_HELPER`, never rex (a test checks the
  script never names it). SKILL.md tells agents to call only the
  helper to open a review.
- The helper is Python 3.9, standard library only, no jq; it parses rex's
  `--json` itself.
- State is under `${XDG_STATE_HOME:-$HOME/.local/state}/rex-review/<session>/<item>/`
  (`item.json`, `notes.md`). The queue key is the Rex session until
  wf-dylq.8.
- The review tab is found by its label prefix `review: `, never by a stored
  id.
- The outcome is decided by the quit typed, not by file state: `:w`/`ZZ`
  and a plain `:q` on unmodified notes are saved; `:q!`/`ZQ` are discarded;
  vim killed or hung up is abandoned. Saved submits the notes; discarded
  and abandoned send the abort notice. A tab closed by hand counts as an abort, noticed
  at the next `review open`. The notice is sent once, and no send is ever
  retried.
- A send that fails (a closed pane) is shown, not retried. Saved notes are
  written to `<state>/unsent/<UTC stamp>-<slug>.md` (exclusive create, so no
  file is overwritten; slug from the thread up to its first colon, only
  `[A-Za-z0-9._-]`, capped at 100) with a trailing newline, and the tab
  shows `review: could not send to pane P; notes saved to <file>. Enter to
  close.` A failed abort notice saves nothing; the tab shows
  `review: could not send to pane P. Enter to close.` A failed
  `end discarded` (a typed `:q!`/`ZQ`) is shown in the tab and final: the
  item is aborted with the notice counted as sent. Only a failed `end
  abandoned` (no quit typed: hung up or killed vim) leaves the item aborted
  with the notice unsent, so the next `review` command prints `review: could
  not send to pane P` on stderr (without resending) and does its own job.
  A vim dying from a signal (`v:dying`) never prompts: the failure is already
  recorded for the next command. The pane in these messages is always the item's recorded block. Saved files are never deleted.
- Every `review open` looks for the review tab first, before creating
  anything. A review tab present, with or without an open item, refuses
  with `review: a review is already open`. Open items with no tab get their
  abort notice.
- Notes are sent as written; only trailing blank lines are dropped.
- The skill's settings snippet needs an absolute path: a `~` exclusion
  does not match an absolute-path call (wf-yji0).

## Not verified

- rex's JSON shapes for `window ls --json` and `window new --json`
  (`window_id`, `label`), and `rex send` reading the paste from stdin. The
  real-rex run is wf-61gh / wf-cj8y.
- A second `review open` while a review tab exists is refused with
  `review: a review is already open`. That is a loud placeholder until
  wf-dylq.3.
- Whether the auto-mode classifier lets the helper's calls through.
