---
name: commit-style
description: Enforces Tim Pope-style git commit messages. Trigger this skill whenever creating a git commit — whether via /commit, git commit, or any workflow that produces a commit message. Also trigger when reviewing or suggesting commit messages. This skill MUST be consulted before writing any commit message, even for simple one-line commits.
---

# Commit Message Style

Follow this style for every commit message you write. This is not
optional — internalize these rules before drafting.

## Scope

A commit is one change a reviewer can read as a whole: the behavior, its
wiring, and its tests land together, not as one commit per layer.
Structural changes go in their own commits, except a refactor of code
that is not pushed and has not landed on the main branch, which is
squashed into the commit that wrote it. A refactor of a commit already
pushed to a branch is not squashed, as a pushed commit is never
rewritten, unless the project's instructions allow rewriting pushed
branches. A structural change is a refactor: it leaves behaviour
unchanged, so the tests assert the same behaviour and nothing a user
sees changes. It may move code or introduce new classes and
abstractions. Kept apart, it reviews as a change that alters no
behaviour. If the subject needs "and", it is two commits.

## Correcting an unpushed commit

A commit is pushed when `git branch -r --contains <sha>` prints a
branch, and released when `git tag --contains <sha>` prints a tag. A
released commit is never rewritten, nor is a pushed one unless the
project's instructions allow rewriting pushed branches; a correction to
a commit that is not rewritten is a normal commit with its own message,
not a fixup. Below, "unpushed" includes a pushed commit such
instructions allow rewriting.

A correction to an unpushed commit, whether it comes from review, a
failing test, or your own second look, goes into the commit it corrects,
not on top of it:

- Commit it with `git commit --fixup=<sha>`, where `<sha>` is the commit
  that introduced the lines it changes
  (`git blame <base>..HEAD -- <file>` names it, with `<base>` as in
  "Squashing the fixups" step 2; for lines it only adds, the commit
  whose change they extend), not the first commit touching the file, one
  fixup per commit it corrects, touching only that commit's files. A fix
  and its test in two commits' files are two fixups. A correction that
  needs a file no commit touched joins the fixup of the commit whose
  change it corrects.

- A fix that adds behaviour or proof no commit had is not a correction.
  It is a new change and gets its own commit, per Scope.

### Squashing the fixups

Squash before the commits leave the branch (a push, a merge, a release),
unless your brief or role names someone else as the one who squashes.
Shell variables do not carry between commands: each step prints the
hashes it finds, and later steps use the printed values.

1. The tree is clean: `git status --porcelain` prints nothing. Ignored
   build output does not show and does not count. Otherwise commit, or
   stash with `git stash -u`, first; never squash a dirty tree.

2. Print the base, the merge-base with where the commits are going:
   `git merge-base HEAD @{upstream}`, or
   `git merge-base HEAD <default branch>` when the branch has no
   upstream or the project's instructions allow rewriting pushed
   branches. The default branch is main unless the project says
   otherwise.

3. Print the oldest commit after the base, the first line of
   `git rev-list --reverse <base>..HEAD`, and the oldest unpushed one,
   the first line of
   `git rev-list --reverse <base>..HEAD --not --remotes --tags`. If the
   second list is empty, there is nothing to squash. If the two differ,
   something after the base is pushed or released: the base becomes the
   oldest unpushed commit's parent, `git rev-parse '<sha>^'`. When the
   project's instructions allow rewriting pushed branches, leave
   `--remotes` out of the second command: only a released commit is
   kept.

4. Print the head and its tree: `git rev-parse HEAD 'HEAD^{tree}'`.
   Quote `'HEAD^{tree}'` so the shell leaves the braces alone.

5. Squash without an editor:
   `GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash <base>`

6. `git rev-parse 'HEAD^{tree}'` prints the tree from step 4.

To stop: `git rebase --abort` if a rebase is in progress,
`git reset --hard <head>` with the head from step 4, and report what
failed.

- A fixup conflicts: resolve it inside the rebase so the target commit
  takes the fixup's intent, `git add` the files, and
  `GIT_EDITOR=true git rebase --continue`. Step 6 catches a bad
  resolution. If you cannot resolve it, stop.

- Step 6 prints a different tree: stop.

## Subject Line

- **Imperative mood**: "Add feature", "Fix crash", "Remove dead code" —
  not "Added", "Fixes", "Removing"
- **Capitalized**: first word starts with a capital letter
- **No trailing period**
- **50 characters or less** — this is a hard limit, not a suggestion
- **No conventional commit prefixes** — no `feat:`, `fix:`, `chore:`,
  `refactor:`, etc. The verb already tells the reader what kind of
  change it is

**Bead exception**: if the current session is working on a bead and the
bead ID is known, append it in parentheses:
`Fix input validation on signup form (beads-a1b2)`. The bead ID suffix
is allowed to push the subject past 50 characters — that's the only
exception.

## Body (optional)

Not every commit needs a body. A clean subject line is often enough. Add
a body when the *why* isn't obvious from the diff — the motivation, the
tradeoff, the context a future reader won't have.

- **Blank line** between subject and body — always
- **Wrap at 72 characters**
- Write in the same imperative style as the subject
- Further paragraphs separated by blank lines
- Bullet points use a hyphen followed by a single space, with blank
  lines between bullets and a hanging indent for wrapped lines:

```
- This is a bullet point that wraps to a second line, and the second
  line is indented to align with the text above

- Next bullet
```

## Examples

**Good — simple change, no body needed:**

```
Fix null pointer in user lookup
```

**Good — context-heavy change that needs a body:**

```
Replace polling with server-sent events

The dashboard was making a request every 2 seconds per connected
client, which caused load spikes during peak hours. SSE gives us
real-time updates with a single long-lived connection per client.

- Remove setInterval polling loop from DashboardClient
- Add /events SSE endpoint to the metrics controller
- Fall back to polling for browsers that don't support SSE
```

**Good — working on a bead:**

```
Add retry logic to webhook delivery (beads-7f3e)
```

**Bad — these are all wrong:**

```
fixed the bug                     # not capitalized, past tense
feat: Add login page              # conventional commit prefix
Add login page.                   # trailing period
Updated the user model to support the new billing fields from stripe  # past tense, way over 50 chars
```

## Using HEREDOC

Always pass commit messages through a HEREDOC to preserve formatting.
Single-quote the delimiter (`'EOF'`, not `EOF`) so backticks and
`$variables` in the message aren't interpreted by the shell:

```bash
git commit -m "$(cat <<'EOF'
Subject line here

Body here, wrapped at 72 characters. Explains the why, not
the what — the diff already shows the what.
EOF
)"
```

______________________________________________________________________

## Install / Update (`/commit-style install`)

When the user runs `/commit-style install` or `/commit-style update`,
manage the CLAUDE.md section for the current project:

1. Find the project's CLAUDE.md (in the working directory root)
2. Look for a `## COMMIT STYLE` heading
3. **If found**: replace everything from the heading up to (but not
   including) the next same-or-higher-level heading (`## ` or `# `) with
   the section text below
4. **If not found**: insert the section near other workflow/process
   sections, or at the end of the behavioral instructions. Use judgment
   based on the document structure.
5. Confirm what was done: "Installed commit-style contract in CLAUDE.md"
   or "Updated commit-style contract in CLAUDE.md"

### The section to install

```markdown
## COMMIT STYLE

Load the /commit-style skill before writing any commit message. One change per commit, tests land with it; structural changes (refactors that leave behaviour unchanged) in their own commits, except a refactor of code that is not pushed and has not landed on the main branch, which is squashed into the commit that wrote it. Fix unpushed commits with --fixup; autosquash before they leave the branch; never rewrite pushed commits unless the project's instructions allow rewriting pushed branches. Tim Pope style: imperative mood, capitalized, 50-char subject hard limit, no trailing period, no conventional commit prefixes (feat:, fix:, etc.). Wrap body at 72 chars. Always use HEREDOC formatting.
```
