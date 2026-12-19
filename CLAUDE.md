# Skills marketplace

Agents commit on their own branches without asking. Landing on main
needs the user's approval in the same conversation: show the diff or
describe it, ask, and merge only after a yes. Each approval covers one
landing, unless the user asks otherwise.

## BRANCHES

Every change is made on its own branch in its own worktree, never in the
main checkout. Main only takes fast-forward merges of finished branches.
Main is not pushed until the human approves, so a branch can still be
squashed or rebased before it lands. A branch other than main may be
rewritten after it is pushed. Rewriting main's pushed history needs the
human's approval each time.

## TENETS

These settle the calls that would otherwise go to the user. Where a
skill or this file conflicts with one, raise it once with the user, and
until they answer, follow the reading that spends less; do not decide
case by case.

01. Spend checks in proportion to what a mistake costs. A wrong commit
    costs one revert, so a change is checked by code (scripts, tests,
    linters), not model judgment. Model checks (evals, extra reviews,
    mutants) are only for mistakes that would be silent or irreversible,
    as decision wf-gck defines critical (`bd show wf-gck`). The standing
    exceptions: a skill-text change also gets the one sonnet review in
    SKILL TEXT CHANGES, and a defect fix the one run described there.
    Otherwise real use is the check: ship, note what is untested in
    DESIGN.md, fix when use shows it.

02. Per story: the code checks, plus one spec check that the story
    delivered what it asked. Per feature, after its last story: quality
    and security review over the whole feature diff.

03. Real runs (real bd, black-box checks, script/test --full) run once
    per feature, and on a story whose diff touches an area they cover
    (areas and their dirs: .beads/workflow-project-areas.json). Small
    commits keep a late regression cheap to find with git bisect. The
    default script/test uses no network and no shared bd or dolt server.
    A test that runs an external tool (bd, git, any command) and takes
    over 50 ms because of it uses a fake of that tool in the default
    run, and most tests use the fake. The real tool is run only by
    contract tests: the same suite runs against the fake and against the
    real tool, so drift shows. A test that runs the real tool, or needs
    the network or a shared server, is slow: it runs only under --full
    or its area's marker (wf-38x), as the contract tests against real bd
    in tests/project_setup/contract/ do. Real bd in such a test works on
    its own embedded database in its own folder (a copy of the template,
    or its own `bd init`), never on the shared server. A new tool that
    crosses 50 ms gets its fake and contract tests in the same change
    that first tests it.

04. Decide what follows from the repo's rules and these tenets, do it,
    and report it in one line. Only scope, behaviour, taste, cost past
    the six-run gate below and permission changes go to the user, plus
    any agent-written text before it is frozen. Landing on main still
    needs approval as set out at the top of this file.

05. Follow the existing pattern. A new mechanism, check, format or eval
    waits until the same problem has come up three times; an idea with
    no observed cost is not filed. A rule becomes a pruning candidate
    when it is said in two places, could be enforced by a script, or is
    contradicted by later feedback.

06. When the harness or sandbox blocks a design, say so once and change
    the design or hand that step to the user. Build no workaround. When
    the sandbox blocks a step the task needs, retry it once outside the
    sandbox through the user's permission prompt; give the user the
    command only when that is refused. A denial on a credential, file or
    host the task does not involve is the boundary at work: report it
    and do not retry it.

07. Skill text that draws a major finding in three reviews holds the
    wrong rule. It goes to the user, not to a fourth wording.

08. Do what was asked, or fail early and loudly. When a script or an
    agent cannot do what the user asked, as asked (a partial id, input
    it cannot read, a name it does not know, a design the tools will not
    carry), it stops before its first write and says what it found and
    why it stopped. It never guesses, matches loosely, corrects the
    input on its own, or builds workarounds to deliver something close.

09. Fix a `should` or lesser review finding when it would occur in
    normal use or abuse, or is a security issue; otherwise fix it only
    once a run or real data demonstrates it. Record a finding below that
    bar as a comment on the project's below-bar collector bead (see
    `review:below-bar` in LABELS), the one exception to tenet 5, so a
    periodic triage can sluice the tailings for gold.

    A `should` or lesser finding on a failure a DESIGN.md or a decision
    bead records as accepted, or on one that needs several unlikely
    things to line up, is not fixed even when it would occur in normal
    use or abuse, unless the project or story says it cannot accept it;
    it goes to the collector. A security finding is deferred only when
    such a record accepts it, never as unlikely. A failure counts as
    accepted only when such a record says so; one claimed as accepted
    with no record gets this tenet as written.

    - Bad: fixing "a latin1-encoded file crashes the parser".
      Derivation: normal use? No, the world uses UTF-8. Abuse? No.
      Security? No. A run or real data? None. So it goes to the
      collector, not into a fix.
    - Good: the same finding once a customer's latin1 file crashes it.
      Now real data demonstrates it, so it is fixed.

10. Before relying on a claim that every item in a group has some
    property ("every agent file declares a model"), check each item. One
    or two items, or the group's name, is not a check.

## SKILL TEXT CHANGES

A change to text an agent loads (SKILL.md, `agents/*.md`) is validated
before it is committed. DESIGN.md, README, and plugin manifests are
exempt. Run script/test before committing skill text; a failing check
blocks the commit.

Skill text under workflow/ is generic. It names no project except
skills--private and bjornstack, none of this repo's conventions, and no
specific tracker or language; say "story tracker", not "bead list". A
skill whose subject is that tool or language may name it: beads-workflow
names bd. A project's specifics go in that project.

File a bead in bjornstack when majordomo needs a change to a rule
bjornstack:take-or-ask holds, or when a skill-text rule added here also
applies to what bjornstack ships.

Validation decides one thing: commit or not. A wrong commit costs one
revert and real use exposes a bad rule fast; see tenet 1. Pick a model
by how underspecified the task is, not how important it is; review sits
one tier above execution.

Models: runs use the model an agent's frontmatter declares, otherwise
sonnet. Medium effort unless the skill's DESIGN.md says otherwise.

Review: one sonnet review of every skill-text change. Opus reviews too
only for a new or changed rule (one an agent would apply differently) or
when sonnet's finding is disputed; fable only when sonnet and opus
disagree whether a finding is major. A major finding (a rule an agent
would apply differently) means redraft and review again. Cap: a change
that draws a major finding in three reviews goes to the user (tenet 7).

Runs: none by default. A fix for an observed defect gets one sonnet run
of the prompt that showed it, on the new text; the observed failure is
the baseline, so the old text is not rerun. If no single prompt
reproduces the defect (it shows only over several turns): review only,
and note it in the skill's DESIGN.md Lessons.

Grading: a mechanically checkable assertion is graded by script (a
skill's grader lives at evals/grade.py beside its evals.json, and the
grading step runs it), a judgment assertion by sonnet, a borderline
grade by opus. Fable never grades.

An eval asserts only what runs the same way every time in the sandbox.
It writes only inside its run folder. No assertion depends on resuming a
stopped agent, a merge reaching main, or a later turn that needs either;
such a step is graded by the call made, and the eval ends there. A
behaviour that only shows past such a step is checked by review and
noted in the skill's DESIGN.md Lessons. A fixture holds what the prompt
needs and nothing that answers it.

Before launching more than six eval runs, tell the user the count and
the reason, and wait.

A rule that ships with a contrast pair must derive the good example from
the bad one, step by step, using only the rule's words. Write that
derivation first and the rule from it; a rule that only describes the
good example fails review, usually several drafts in a row.

Before committing, bring the skill's DESIGN.md up to date: the rule in
Decisions, what not to retry in Lessons, superseded text removed. A
DESIGN.md records the current decision and why. What was tried, what it
cost, and why the old way went belong in the commit message that touches
the file, not in the file. The rule for that file loads when you edit
it.

Whole-skill check. Run the skill-creator eval loop on the whole skill
only when the user says yes. Suggest it once, with the eval count, at
the end of a feature (tenet 2) whose commits changed a rule in that
skill, moved text between its files, or took SKILL.md past 500 lines. An
eval that is added or changed runs once on its own.

The loop runs every stored eval on the new text only and compares
against the skill's DESIGN.md Acceptance, which records the commit hash
and per-eval result of the last loop. Rerun the baseline only when that
record is missing or names a commit whose skill text differs from the
text being compared. Update the record after the loop.

Its workspace goes in the session scratchpad, not beside the skill: the
plugin's skills directory is scanned on load.

Bump the version only after a change has landed on main, and only with
`script/bump major|minor|patch`, which raises it in plugin.json and
marketplace.json together. A change never carries its own bump, and a
merge does not bump. The bump and the push of main happen during "land
the plane", not before: one bump covers every landing of the session, at
the highest level any of them calls for. Whoever lands a change on main
names in their report the bump level it calls for (patch, minor or
major), or says no bump is needed when the change touches nothing an
installed plugin loads or runs (skill text, references, agents, hooks,
manifests or a script a skill calls), such as only tests, evals,
DESIGN.md, script/, docs or CLAUDE.md. Levels follow semver: patch for a
fix or wording, minor for a new skill, agent, or rule an agent would
apply differently, major for a change that breaks how a skill is
invoked.

## ENDING A SESSION

**Ending a session.** A message carries the clear line only once the
session is ending: after "land the plane" (wf-zs6) finishes, or when the
human asks whether the session is done. That message ends with
`Safe to clear.`, or `Not safe to clear:` and what is still open
(unpushed commits, questions waiting on the human, running agents);
every later message repeats the line, updated, until it reads
`Safe to clear.` Work the human has said to leave for later does not
count as open.

<!-- workflow:project-setup -->
## BEADS WITH DECISIONS

Start a bead with `script/context <id> --claim`; read an area's decisions before a bead exists with `script/context --area <area>`.
Areas and their directories are in `.beads/workflow-project-areas.json`; every bead and decision carries at least one `area:<area>` label.
After changing a decision, run `script/decisions` and include `docs/decisions.md` in that change.
<!-- /workflow:project-setup -->

## BEADS AS FILED

When work is split, merged or landed differently from how it was filed,
the beads stay as filed: their parents, ids and history. Agents
re-parent, renumber, close and refile, or otherwise restructure existing
beads only when the user says so; otherwise they fit the process to the
beads, or ask.

## LABELS

Labels this project uses beyond the workflow's own (`feedback`,
`area:<area>`, `triage`):

- `awaiting-use`: a delivered fix that is inferred, not confirmed by a
  run. The bead stays open until the human says real use showed it
  working; then the label comes off and the bead closes.
  `bd list --label awaiting-use` lists what waits on that check.
- `feedback:uncovered` (owned by workflow:feedback): a feedback item
  whose point no text covers, or covers only partly, filed in the
  project it came up in with its `Covers:` and `Tier guess:` lines. It
  stays until the human moves it to the repo its rule belongs in or
  turns it into a rule. `bd list --label feedback:uncovered` lists the
  uncovered items, which the feedback review (workflow:feedback,
  "Reviewing feedback") reads with every other open bead labelled
  feedback and triage; `bd list --label-pattern 'feedback:*'` lists
  every label the feedback process owns.
- `review:below-bar` (owned by dispatch's review triage, and by any
  review that defers a finding under tenet 9): the one unclosed
  collector bead, "Below-bar review findings", labelled `area:repo` too,
  holding the findings deferred under tenet 9. Its status is deferred,
  which keeps it out of `bd ready`. How to find or create it, the
  comment template, and how triage closes it are in bjornstack's
  dispatch, `plugin/skills/dispatch/references/code-profile.md`,
  "Below-bar collector". `bd list --label review:below-bar` lists every
  collector, closed ones included.
