---
paths:
  - "**/DESIGN.md"
---

# DESIGN.md is the current state

A skill's DESIGN.md says what is expected to be true of the skill
now. Every paragraph holds today. History is git's job: the log and
blame on the file give the sequence and the dates, so the file
carries no dates, no iteration entries, and no review counts. When a
rule changes, its paragraph is edited; a second paragraph beside the
old one is a defect, because the next editor cannot tell which holds.

DESIGN.md is for maintainers and is never referenced from SKILL.md,
references, or agents: an agent that loads the pointer pays tokens
for text that changes no action. script/check/design-in-skill-text.sh
fails on any such pointer.

Sections and their jobs:

- **Description**: what the skill is for, goals in priority order,
  non-goals.
- **Decisions**: each rule in force, one paragraph, with the evidence
  that forced it in a line. The evidence is what stops the next
  editor from undoing it, so a one-line rejection of the obvious
  alternative may stay with its rule. A superseded rule is removed,
  not kept.
- **Alternatives** and **Sources**: what was rejected and why; where
  the rules trace to. A platform fact confirmed by probing (what a
  hook sees, what a tool refuses) goes in Sources with the Claude
  Code version it was checked on: a version stamp is not a date.
- **Acceptance**: how the skill is judged, the eval method, where
  the prompts live, and the last whole-skill result: the commit it
  measured and the result per eval. "None yet" and why is valid.
- **Lessons**: what not to retry: drafts that failed review, each
  as the principle it broke. When a rule regressed on a specific
  model, the entry names the rule and the model, because the fable
  review escalation in CLAUDE.md reads it. "None" is a valid entry.
- **Open questions**: what is unresolved, including watch items from
  runs.

The test for every line is whether the next editor would make a
worse change without it. The change narrative belongs in the commit
message; the file keeps what remains true after it.
