# Classification rubric

Input: a JSONL file, one row per human-typed turn (id H....) or per
AskUserQuestion answer (id A...). Fields: `agent_before` (the agent's
text just before the user's turn, truncated at the start), `user` (what
the user typed, or the dialog answers), `cand` (a regex guess that the
agent asked something; do not trust it), project, ts.

Output: one JSON object per line, for EVERY input row (no row skipped).
When one user turn answers several separate questions (e.g. "1: yes 2:
ok 3: no"), emit one object per question answered, with `sub` 1, 2, ...;
otherwise `sub` is 1. Use exactly the field names and values below.

Common fields (every object):
- `id`, `sub`
- `turn_type`: one of
  - `decision`: the user answers a question, option list, "Open for
    you" list, or approval request the agent put in `agent_before` (or
    an AskUserQuestion dialog). Still `decision` when the answer rejects
    or redirects what was asked.
  - `pushback`: no question was being answered; the user rejects or
    corrects what the agent proposed, said or did.
  - `preference`: no question being answered; the user states how they
    want things done in general (a standing rule, taste, convention),
    without correcting something just done.
  - `new_intent`: a new request or task, or a continuation instruction
    that is not answering a question.
  - `status_question`: the user asks what is happening, what something
    was, why something is slow, etc.
  - `other`: anything else (thanks, pasted logs with no ask, tests of
    the harness).
- `autonomy`: true if the user's turn talks about agent autonomy
  itself: loops, dispatchers, long-running agents, being asked too many
  questions, rubber-stamping, trust in agents, Steve Yegge, Gas Town,
  Justin Searls, how much to supervise. Otherwise false.
- `autonomy_quote`: when autonomy is true, the user's words, at most 25
  words, verbatim. Else "".

Fields for `decision` objects:
- `asked`: what the question was about, one of
  - `commit_land`: approval to commit, land, merge, push, squash, bump
  - `freeze_text`: approval of text about to be frozen (wording of a
    rule, a decision record, acceptance criteria, a bead's text) where
    the question is "is this text right / go?"
  - `scope`: what is in or out of the work, splitting, what to include
  - `undefined_behaviour`: how the thing should behave in a case the
    spec did not define
  - `taste_wording`: naming, wording style, format preference
  - `technical`: implementation or tooling choice, approach, design
  - `cost_gate`: confirmation of a cost: number of runs, agents, evals,
    model choice, spending budget
  - `intent_why`: the agent asks what the user wants or why
  - `acceptance_readiness`: is the story/acceptance ready, done,
    accepted, close the bead
  - `process`: continue? hand off? proceed? next step? start now?
  - `other`
- `rec`: `yes` if the agent stated a recommendation or proposed one
  specific action ("Should I do X?" proposes X; "(Recommended)" marks
  one), `no` if it offered options without favouring one or asked an
  open question.
- `outcome`: one of
  - `accepted`: user takes the recommendation / proposed action as is
    ("yes", "go", "ok", picks the recommended option)
  - `accepted_amended`: takes it but adds a change or condition
  - `other_option`: picks a different option the agent offered
  - `rejected_redirected`: says no, or redirects to something not
    offered, or questions the premise
  - `open_answered`: answers a question where no recommendation existed
    (rec = no and the user supplies content or picks among unranked
    options)
  - `unclear`
- `stakes`: `cheap` (reversible locally: local commits, merges to an
  unpushed main, file edits, bead updates, runs) or `outward`
  (irreversible or outward-facing: push to a remote, publish, send a
  message to a person, delete data, release, close or supersede a
  recorded decision).
- `mechanism`: `skill_message` (a structured message a skill
  prescribes: "Open for you:", numbered asks, "Not safe to clear",
  "reply go", landing approval blocks), `ask_dialog` (AskUserQuestion),
  `bare_proceed` (a plain "Shall I proceed? / Want me to...?" at the
  end of prose), `other`.
- `reason`: for every outcome other than `accepted`: the user's own
  words giving the reason or the change, verbatim, at most 25 words
  ("" if they gave none). For `accepted`: "".
- `judgment`: for every outcome other than `accepted`: one line, the
  judgment the answer reveals (what the user values or the rule they
  applied). For `accepted`: "".
- `theme`: for every outcome other than `accepted` and
  `open_answered`, a 2-5 word tag for the kind of judgment (e.g.
  "fewer questions to user", "cost proportional to risk", "plain
  wording"). Else "".

Fields for `pushback` and `preference` objects:
- `quote`: the user's words, verbatim, at most 25 words.
- `rule`: one line, the rule the turn implies, in the user's words
  where possible.
- `scope_of_rule`: `cross_project` (applies to how agents work
  anywhere) or `project_specific`.
- `theme`: a 2-5 word tag as above.

Fields for `new_intent`, `status_question`, `other`: `gist`, at most 12
words of your own.

Constraints:
- Never copy a secret, token, password, key or credential into any
  field; write [redacted] instead.
- Quotes are at most 25 words; cut with "..." rather than exceed.
- Judge from the text only; do not open other files.
