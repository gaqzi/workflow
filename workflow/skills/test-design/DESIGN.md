# test-design: design record

For humans developing this skill. Not referenced from SKILL.md, so
agents never load it. It is the current expected state of the skill;
history is in git.

## Description

A method for writing and reviewing tests: which layer a test belongs in
(pure function, mocked coordinator, black-box integration), and how each
test shows only what differs from a default state. Loaded by the
implementer, test-writer and reviewers in dispatch, and directly by
anyone writing tests.

Non-goals: running tests, CI, coverage, load testing.

## Decisions

This record starts with the rules below; the older rules in SKILL.md
predate it and are recorded here when next changed.

**Unit tests are written whether or not a story lists them.** Stories do
not list unit tests (decision wf-gck); the unit layer is implied by the
scenarios. Evidence: in chain wf-5gs the stories named only black-box
rows and no unit tests were written. The implementer agent carries the
same line, since it decides which layers to run.

**No unit harness does not send rules to the black-box layer.** Tests
use the language of the code under test. Logic tangled with an external
tool is extracted into pure functions; shell that holds logic needing a
unit test is migrated to the project's main language as its own
structural commit, without asking: the user ruled that shell past glue
should move, and the main language adds no dependency. Python is only
suggested to the user, never chosen silently, when the main language
would fit the script badly, which the user expects to be rare. Any other
language, or a new test dependency, is the user's call. Evidence: wf-5gs
put string rules (escaping, refusal messages) and a fake bd into a shell
black-box check against real bd; 92% of its time was inside bd (wf-07a,
wf-jxj). The pass that adds the unit tests removes the black-box cases
they replace, and review flags rule cases in a black-box suite with no
unit test beneath them.

## Alternatives

- A Bash unit harness (bats or similar): rejected, a new test dependency
  for logic that reads better in the main language.
- Leaving the case to "any other language: apply the concepts directly":
  that text was loaded in wf-5gs and did not prevent it.

## Sources

- Beads wf-07a, wf-e5d, wf-jxj; decision wf-gck.

## Acceptance

No evals. None yet, because the skill has no stored evals; the rules are
checked by review and by real use in dispatch.

## Lessons

- An agent file that points at a skill rule must carry the rule's
  conditions, not only its action. "Follow test-design: migrating shell
  to Python is the structural commit" read as "migrate all shell" in
  review; the implementer line now names the glue and extraction cases
  too.

## Open questions

- reviewer-spec flags behaviour no scenario asks for; watch whether it
  flags a migration or unlisted unit tests.
