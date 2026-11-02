# Skills marketplace

Never commit without the user's approval in the same conversation.
Show the diff or describe it, ask, and commit only after a yes. Each
approval covers one commit.

## SKILL TEXT CHANGES

A change to text an agent loads (SKILL.md, agents/*.md) is validated
before it is committed. DESIGN.md, README, and plugin manifests are
exempt. Run script/test before committing skill text; a failing
check blocks the commit.

Validation decides one thing: commit or not. A wrong commit costs one
revert and real use exposes a bad rule fast, so spend in proportion.
Pick a model by how underspecified the task is, not how important it
is; review sits one tier above execution.

Models: runs use the model an agent's frontmatter declares, otherwise
sonnet. Medium effort unless the skill's DESIGN.md says otherwise.

Review ladder: sonnet and opus review, and the runs below launch with
them, in one parallel batch on the same snapshot. Findings that are
all minor (wording, wrapping, a pointer) end the ladder once they are
applied. A major finding (a rule an agent would apply differently)
means redraft, then rerun both the reviews and the runs on the new
snapshot. Fable reviews only when sonnet and opus disagree on whether
a finding is major, or when the skill's DESIGN.md Lessons records
that this rule regressed on fable before. Cap at five reviews per
change: if the text still fails, the rule is wrong, not the wording,
and that goes to the user.

Runs, sized to the change:
- Wording or a pointer: one sonnet review, no runs.
- A new or changed rule: the ladder, plus one sonnet run on a prompt
  whose feature area differs from every example in the skill.
- A fix for an observed defect: the above, plus the pre-change text
  on the same prompt on sonnet, so the fix is shown rather than
  assumed.

Fable runs only under the escalation conditions of the ladder.

Grading: a mechanically checkable assertion is graded by script (a
skill's grader lives at evals/grade.py beside its evals.json, and the
grading step runs it), a judgment assertion by sonnet, a borderline
grade by opus. Fable never grades.

An eval asserts only what runs the same way every time in the
sandbox. It writes only inside its run folder. No assertion depends
on resuming a stopped agent, a merge reaching main, or a later turn
that needs either; such a step is graded by the call made, and the
eval ends there. A behaviour that only shows past such a step is
checked by review and noted in the skill's DESIGN.md Lessons. A
fixture holds what the prompt needs and nothing that answers it.

Before launching more than six eval runs, tell the user the count and
the reason, and wait.

A rule that ships with a contrast pair must derive the good example
from the bad one, step by step, using only the rule's words. Write
that derivation first and the rule from it; a rule that only
describes the good example fails review, usually several drafts in a
row.

Before committing, bring the skill's DESIGN.md up to date: the rule
in Decisions, what not to retry in Lessons, superseded text removed.
A DESIGN.md records the current decision and why. What was tried,
what it cost, and why the old way went belong in the commit message
that touches the file, not in the file. The rule for that file loads
when you edit it.

Whole-skill check. The ladder validates one change. Run the
skill-creator eval loop on the whole skill once per batch of commits,
when the user asks or when any of these holds:

- SKILL.md is over 500 lines after the change (skill-creator's own
  ceiling), or the change moves text between files.
- An eval is added or its assertions change.

The loop runs every stored eval on the new text only and compares
against the skill's DESIGN.md Acceptance, which records the commit
hash and per-eval result of the last loop. Rerun the baseline only
when that record is missing or names a commit whose skill text
differs from the text being compared. Update the record after the
loop.

Its workspace goes in the session scratchpad, not beside the skill:
the plugin's skills directory is scanned on load.

Bump the version in both plugin.json and marketplace.json once per
batch of committed skill changes, following semver: patch for a fix
or wording, minor for a new skill, agent, or rule an agent would
apply differently, major for a change that breaks how a skill is
invoked. The bump goes inside the last commit of a batch, never a
commit of its own. An unrelated fix that lands mid-chain is its own
batch and takes its own patch bump in its fix commit.

<!-- workflow:project-setup -->
## BEADS WITH DECISIONS

Start a bead with `script/context <id> --claim`; read an area's decisions before a bead exists with `script/context --area <area>`.
Areas and their directories are in `.beads/workflow-project-areas.json`; every bead and decision carries at least one `area:<area>` label.
After changing a decision, run `script/decisions` and include `docs/decisions.md` in that change.
<!-- /workflow:project-setup -->
