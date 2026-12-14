# skills--private: design record

For humans working in this repo. It is the current expected state of how
sessions here are run and how skill changes are validated, and why.
History is in git.

## Description (what and why)

How a session in this repo spends models. Goal: skill changes land
validated at a cost proportionate to what a wrong commit costs, which is
one revert. Non-goal: the content of any one skill; each skill has its
own DESIGN.md.

## Design (how)

### Decisions

**The talking session coordinates and decides; workers read and edit.**
The session never reads or edits files itself. It delegates to
long-lived workers, one per thread of work, reused through SendMessage.
Workers return conclusions and file:line pointers, not file contents, so
the session's context holds decisions. No forks: a fork inherits the
whole context and costs as much as the session.

**Model tier tracks how underspecified a task is, not how important it
is.** Opus is the default for the talking session and workers. Haiku for
read-only scouting, running commands and reporting output, and
mechanical grading. Sonnet for precise, well-specified execution and
first-rung review. Fable only for judgment calls where being wrong is
expensive and hard to detect later: designing a skill rule and its
contrast pair, resolving a disagreement between two cheaper reviewers,
architecture with long consequences, security review of a boundary.

**Validation is tiered by the size of the change.** The tiers, ladder,
and grading are in CLAUDE.md, SKILL TEXT CHANGES.

**Baselines are stored, not rerun.** Each skill's DESIGN.md Acceptance
records the last whole-skill result and its commit; the rerun conditions
are in CLAUDE.md.

**Graders stay with the skill; their self-tests and tree invariants run
under pytest.** A skill's grader is evals/grade.py beside its
evals.json: it is versioned with the assertions it checks and means
nothing outside that skill's eval run, since it takes a produced story
and an eval name. Its self-test and the tree-level invariants that take
no input are pytest tests, so script/test has one runner. A test is
marked slow, and so runs only in full mode, only when it takes more than
50 ms alone and cannot be sped up.

**DESIGN.md holds decisions; commits hold history.** What was tried,
what it cost, and why the old way went go in the commit message.

## Acceptance (how we judge it)

Target: a rule change costs at most two sonnet reviews, one opus review,
and one sonnet eval run. Whole-skill loop cost is recorded per batch.

Last measured result: none yet.

## Lessons

- Fable eval runs by default: fable runs only on the ladder's escalation
  conditions.
- Rerunning baselines against unchanged committed text: compare against
  the stored record.
- A whole-skill loop triggered by a counter of rule changes: run it per
  batch or on the structural triggers.
