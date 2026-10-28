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
  last regressed (named in the skill's DESIGN.md Lessons), on the model
  and effort that regressed it.
- A fix for an observed defect: the above, plus the pre-change text
  on the same prompt with one model, so the fix is shown rather than
  assumed.

A rule that ships with a contrast pair must derive the good example
from the bad one, step by step, using only the rule's words. Write
that derivation first and the rule from it; a rule that only
describes the good example fails review, usually several drafts in a
row.

Before committing, bring the skill's DESIGN.md up to date: the rule
in Decisions, what not to retry in Lessons, superseded text removed.
The rule for that file loads when you edit it.

Whole-skill check. The ladder validates one change. Run the
skill-creator eval loop on the whole skill, every stored eval with
the new text and against the committed text, when any of these
holds:

- SKILL.md is over 500 lines after the change (skill-creator's own
  ceiling), or the change moves text between files.
- Three rule changes have landed on SKILL.md since the commit that
  DESIGN.md Acceptance names as the last measured result.
- An eval is added or its assertions change.

Its workspace goes in the session scratchpad, not beside the skill:
the plugin's skills directory is scanned on load.

Bump the patch version in both plugin.json and marketplace.json when
a skill change is committed.
