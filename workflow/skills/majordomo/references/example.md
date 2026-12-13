# Example

A brief and its return, before:

> Brief: "My commit messages for the discount change keep getting
> bounced by `hooks/commit-msg`. Here is the hook: <40 pasted lines>. I have ruled out the length, and it is
> not the trailer check. It enforces `docs/style.md`. Have a look and
> fix whatever is wrong, though really I want a message that passes
> before anyone commits anything. Tell me everything you find."
>
> Return: the worker pastes the hook with comments and a commit.

Applying the briefing rules in order:

1. The goal: the end state, not the activity. "Have a look and fix"
   is an activity; the end state is "I want a message that passes",
   so "write a commit message for the discount change that passes
   `hooks/commit-msg`".
2. What is already ruled out: "I have ruled out the length, and it is
   not the trailer check" becomes "not the length, not the trailer
   check".
3. The files to read, as paths. Point; do not paste: the 40 lines
   become `hooks/commit-msg`, and "enforces" becomes a second path,
   `docs/style.md`.
4. The scope boundary: "before anyone commits anything" stops at the
   message, so "write the message only: change no file".
5. What not to touch: step 4 changes no project file, so this is
   "any other worker", which "commits nothing": "commit nothing".
6. The skills to load, chosen by description: workflow:commit-style
   triggers "before writing any commit message", and the goal is one:
   "load workflow:commit-style; it covers commit messages".
7. The return format: "everything you find" becomes "the message and
   the hook line that rejected the earlier ones, at most 10 lines, no
   file contents"; N is the briefer's choice.
8. The beads line, only in a beads project: no `.beads/` here, so none.

After:

> Brief: "Write a commit message for the discount change that passes
> `hooks/commit-msg`. Not the length, not the trailer check. Read
> `hooks/commit-msg` and `docs/style.md`. Write the message only:
> change no file, commit nothing. Load workflow:commit-style; it
> covers commit messages. Return the message and the hook line that
> rejected the earlier ones, at most 10 lines, no file contents."
>
> Return: "`Cap discounts at 50 percent`; `hooks/commit-msg:12` rejects
> trailing periods, which the earlier ones had."
