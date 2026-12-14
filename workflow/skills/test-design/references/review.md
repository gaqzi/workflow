# Review procedure

Language-neutral steps for reviewing tests against `SKILL.md`. The
language conventions file supplies the test-file pattern and any
language-specific rules to check.

## Scope

Interpret the argument as:

1. **File path**: review that file.
2. **Package or directory path**: every test file under it, using the
   language's test-file pattern.
3. **Blank**: run `git diff --name-only HEAD` and keep the test files.
   If none, try `git diff --name-only HEAD~1`. If still none, ask which
   files to review.

For each test file, also read the implementation it tests, so the layer
classification can be checked against the real code.

Review only changed or added lines by default. Read unchanged code for
context and flag a violation if one stands out, but do not audit it.
Review the whole file only when asked, or when there are no changes.

## Evaluate

For every test:

1. Classify it: solitary, sociable, or black-box integration. Check that
   the code under test matches the layer: a solitary test of impure
   code, or a sociable test with a real collaborator, is a layer
   violation and the most important finding.
2. Check the state-object rules and the writing rules from `SKILL.md`.
3. Check the language-specific rules from the conventions file.

Report only violations found. Consider context; not every pattern is a
violation in every situation.

## Output

Keep it short. Every sentence identifies a problem or shows the fix. No
restating rules, no preamble, no summary.

**Files reviewed**: one line or a short list, with the scope
(changed-only or full).

**Violations**: grouped as **Layer**, **State**, **Style**. Omit empty
groups. For each:

> **[rule name]**, `file:line` What is wrong and the concrete fix, with
> a snippet where it helps.

If there are none, say "No violations found." and stop.
