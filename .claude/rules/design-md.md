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
  the prompts live, and one line with the last measured result and
  the commit it measured. "None yet" and why is a valid line.
- **Lessons**: standing principles that still apply: drafts that
  failed review, each as the principle it broke so it is not retried;
  and the eval that last regressed, with the model and effort, which
  the review ladder in CLAUDE.md depends on. "None" is a valid entry
  when no eval suite exists, and it tells the ladder to skip that
  run.
- **Open questions**: what is unresolved, including watch items from
  runs.

The test for every line is whether the next editor would make a
worse change without it. The change narrative belongs in the commit
message; the file keeps what remains true after it.
