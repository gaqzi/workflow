---
paths:
  - '**/SKILL.md'
  - '**/agents/*.md'
  - '**/skills/*/references/*'
---

# Prune to fit before asking for a raise

Every word of a skill, reference or agent file is paid for in tokens
each time an agent loads it, so each file has a word ceiling in
tests/test_word_ceilings.py, set at its size when the ceiling was set. A
file over its ceiling fails script/test.

A file over its ceiling is cut to fit first, over several passes. Each
pass merges the new text with what it repeats, or rewords a passage to
say the same in fewer words; a pass that only removes clauses does not
count. Ask the human to raise a ceiling only after those passes failed
to bring the file under it, and name in the ask each pass and the file's
word count after it.
