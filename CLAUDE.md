# Skills marketplace

Never commit without the user's approval in the same conversation.
Show the diff or describe it, ask, and commit only after a yes. Each
approval covers one commit.

## SKILL TEXT CHANGES

A change to text an agent loads (SKILL.md, agents/*.md) is validated
by the models that will run it before it is committed. DESIGN.md,
README, and plugin manifests are exempt.

Models: the ones an agent's frontmatter declares; for a skill, fable,
opus, and sonnet. Medium effort unless the skill's DESIGN.md says
otherwise.

Review ladder, cheapest first, each rung reading the text as fixed by
the one before: sonnet, then opus, then fable. A rung that finds only
minor issues (wording, wrapping, a pointer) ends the ladder once they
are applied; fable does not run after that. A major finding (a rule
an agent would apply differently) is fixed and the next rung reads
the fix. Cap at five reviews per change: if the text still fails,
the rule is wrong, not the wording, and that goes to the user.

Runs, sized to the change:
- Wording or a pointer: the ladder alone.
- A new or changed rule: one run per model on a prompt whose feature
  area differs from every example in the skill, plus the eval that
  last regressed (named in the skill's DESIGN.md Notes), on the model
  and effort that regressed it.
- A fix for an observed defect: the above, plus the pre-change text
  on the same prompt with one model, so the fix is shown rather than
  assumed.

A rule that ships with a contrast pair must derive the good example
from the bad one, step by step, using only the rule's words. Write
that derivation first and the rule from it; a rule that only
describes the good example fails review, usually several drafts in a
row.

Before committing, record in the skill's DESIGN.md Notes: the defect
the change answers, its cause in the text, drafts that failed review
and why, and the run evidence. Not a log of review rounds; the next
editor needs what not to retry, not the sequence.

Bump the patch version in both plugin.json and marketplace.json when
a skill change is committed.
