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
  vim killed or hung up is discarded. Saved submits the notes; discarded
  sends the abort notice. A tab closed by hand counts as an abort, noticed
  at the next `review open`. The notice is sent once: sent first, recorded
  after, so a failed send is retried.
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
