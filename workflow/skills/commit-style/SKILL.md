---
name: commit-style
description: Tim Pope-style commit messages, what belongs in one commit, and folding corrections into unpushed commits. Use before writing any commit message, even a one-line one, before a fixup or squash, and when reviewing or suggesting a commit message.
---

# Commit Style

## Scope

A commit is one change a reviewer can read as a whole: the behavior, its
wiring, and its tests land together, not as one commit per layer.
Structural changes go in their own commits, except a refactor of code
that is not pushed and has not landed on the main branch, which is
squashed into the commit that wrote it (next section). A structural
change is a refactor: it may move code or introduce new classes and
abstractions, but the tests assert the same behaviour and nothing a user
sees changes. Kept apart, it reviews as exactly that. An "and" in the
subject is a cue to check for two changes: split when one half could
land and be reversed without breaking the other.

## Correcting an unpushed commit

A correction, from review, a failing test, or your own second look, goes
into the commit it corrects, not on top of it, so each commit reads as
one finished change. That holds for the commits this prints:

`git rev-list HEAD --not --remotes --tags <default branch>`

The default branch is main unless the project says otherwise; leave it
out when on it. When the project's instructions allow rewriting pushed
branches, replace `--remotes` with `origin/<default branch>`. Any other
commit is pushed, released or landed; correct it with a normal commit.

- Commit the correction with `git commit --fixup=<sha>`, where `<sha>`
  is the commit that introduced the lines it changes
  (`git blame HEAD -- <file>` names it), not the file's first commit;
  for lines it only adds, the commit whose change they extend. Make one
  fixup per commit corrected, touching only its files: a fix and its
  test may need two. A file no commit touched joins the fixup that needs
  it.

- A fix that adds behaviour or proof no commit had is a new change with
  its own commit, not a correction.

### Squashing the fixups

Squash each fixup at once, so the next change is made knowing the
history, and always before a push, merge or release, unless your brief
or role has someone else squash.

On the default branch, squash every fixup. Elsewhere, leave a fixup
unsquashed, through a merge too, when `git rev-list <start>..HEAD` does
not print its commit; `<start>` is the squash base your brief or role
gives, else the branch yours was cut from. Whoever next works on or
lands that branch squashes it. Name it in your report, and where pushed
branches may not be rewritten, do that instead of pushing.

Paste the printed hashes: shell variables are lost between commands.

1. `git status --porcelain` prints nothing. Otherwise commit, or
   `git stash -u` and pop it after step 4.

2. Print the head and its tree: `git rev-parse HEAD 'HEAD^{tree}'`.

3. Squash without an editor, from the parent of the oldest commit
   squashed into:
   `GIT_SEQUENCE_EDITOR=: git rebase -i --rebase-merges --autosquash '<sha>^'`

4. `git rev-parse 'HEAD^{tree}'` must print step 2's tree; if not, stop.

Conflict: resolve it inside the rebase so the target commit takes the
fixup's intent, `git add` the files,
`GIT_EDITOR=true git rebase --continue`, then step 4. If you cannot,
stop.

To stop: abort any rebase (`git rebase --abort`),
`git reset --hard <head from step 2>`, pop the stash if step 1 made one,
and report what failed.

## Message

Follow Tim Pope's rules for commit messages. On top of them:

- No conventional commit prefixes (`feat:`, `fix:`, `chore:`): the verb
  already says what kind of change it is

- **Story id**: when you know the commit's story in the project's story
  tracker, append its id in parentheses:
  `Fix input validation on signup form (beads-a1b2)`. The id does not
  count toward the 50 characters.

- A clear subject is often enough. Add a body when the *why* isn't
  obvious from the diff, and say it in plain prose: what was wrong or
  missing, and what a reader needs to judge the change

- Wrap every body line at 72 characters, bullets included

- Bullets that list what changed start with an imperative verb, like the
  subject, after a hyphen and a space, with a hanging indent for wrapped
  lines and a blank line between bullets

- Pass the message through a HEREDOC with a quoted delimiter
  (`<<'EOF'`), so the shell leaves backticks and `$variables` alone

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
