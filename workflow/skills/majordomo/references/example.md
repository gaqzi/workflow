# Example

A brief and its return, before:

> Brief: "The export tests are flaky; `test_export_schedule` fails
> about one run in five. Here is `tests/test_export.py`: <80 pasted
> lines, whose fixture freezes the clock>. I have ruled out the
> clock, and it is not a timeout; I suspect the test itself. It
> calls into `shop/export.py`. Have a look and fix whatever is
> wrong, though really I want to know why before anyone changes
> anything. Tell me everything you find."
>
> Return: the worker pastes both files with comments and a commit.

Applying the briefing rules in order:

1. The goal: the end state, not the activity. "Have a look and fix"
   is an activity; the end state is "really I want to know why", so
   "find why `test_export_schedule` fails one run in five".
2. What is already ruled out: "I have ruled out the clock, and it is
   not a timeout" becomes "not the clock (frozen in the fixture), not
   a timeout".
3. The files to read, as paths. Point; do not paste: the 80 lines
   become `tests/test_export.py`, and "calls into" becomes a second
   path, `shop/export.py`.
4. The scope boundary, where to stop: "know why before anyone changes
   anything" stops at the cause, so "diagnose only: change no file".
5. What not to touch: step 4 changes no project file, so this is
   "any other worker", which "commits nothing": "commit nothing".
6. The skills to load, chosen by description: workflow:test-design
   loads "before ... reviewing ... tests" and excludes "flaky-test
   timeouts", which the brief has ruled out. "I suspect the test
   itself" is a test review, so "load workflow:test-design; it
   covers reviewing tests".
7. The return format: "everything you find" becomes "the cause with
   file:line pointers, at most 10 lines, no file contents"; N is the
   briefer's choice.

After:

> Brief: "Find why `test_export_schedule` fails one run in five. Not
> the clock (frozen in the fixture), not a timeout. Read
> `tests/test_export.py` and `shop/export.py`. Diagnose only: change
> no file, commit nothing. Load workflow:test-design; it covers
> reviewing tests. Return the cause with file:line pointers, at most
> 10 lines, no file contents."
>
> Return: "Rows are read unordered; `shop/export.py:42` needs an
> ORDER BY, and the assertion at `tests/test_export.py:17` compares
> lists."
