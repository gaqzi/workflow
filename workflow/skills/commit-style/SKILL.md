---
name: commit-style
description: "Enforces Tim Pope-style git commit messages. Trigger this skill whenever creating a git commit — whether via /commit, git commit, or any workflow that produces a commit message. Also trigger when reviewing or suggesting commit messages. This skill MUST be consulted before writing any commit message, even for simple one-line commits."
---

# Commit Message Style

Follow this style for every commit message you write. This is not optional — internalize these rules before drafting.

## Scope

A commit is one change a reviewer can read as a whole: the behavior,
its wiring, and its tests land together, not as one commit per layer.
Refactors and other structural moves go in their own commits, so they
review as pure moves. If the subject needs "and", it is two commits.

## Subject Line

- **Imperative mood**: "Add feature", "Fix crash", "Remove dead code" — not "Added", "Fixes", "Removing"
- **Capitalized**: first word starts with a capital letter
- **No trailing period**
- **50 characters or less** — this is a hard limit, not a suggestion
- **No conventional commit prefixes** — no `feat:`, `fix:`, `chore:`, `refactor:`, etc. The verb already tells the reader what kind of change it is

**Bead exception**: if the current session is working on a bead and the bead ID is known, append it in parentheses: `Fix input validation on signup form (beads-a1b2)`. The bead ID suffix is allowed to push the subject past 50 characters — that's the only exception.

## Body (optional)

Not every commit needs a body. A clean subject line is often enough. Add a body when the *why* isn't obvious from the diff — the motivation, the tradeoff, the context a future reader won't have.

- **Blank line** between subject and body — always
- **Wrap at 72 characters**
- Write in the same imperative style as the subject
- Further paragraphs separated by blank lines
- Bullet points use a hyphen followed by a single space, with blank lines between bullets and a hanging indent for wrapped lines:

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

Always pass commit messages through a HEREDOC to preserve formatting. Single-quote the delimiter (`'EOF'`, not `EOF`) so backticks and `$variables` in the message aren't interpreted by the shell:

```bash
git commit -m "$(cat <<'EOF'
Subject line here

Body here, wrapped at 72 characters. Explains the why, not
the what — the diff already shows the what.
EOF
)"
```

---

## Install / Update (`/commit-style install`)

When the user runs `/commit-style install` or `/commit-style update`, manage the CLAUDE.md section for the current project:

1. Find the project's CLAUDE.md (in the working directory root)
2. Look for a `## COMMIT STYLE` heading
3. **If found**: replace everything from the heading up to (but not including) the next same-or-higher-level heading (`## ` or `# `) with the section text below
4. **If not found**: insert the section near other workflow/process sections, or at the end of the behavioral instructions. Use judgment based on the document structure.
5. Confirm what was done: "Installed commit-style contract in CLAUDE.md" or "Updated commit-style contract in CLAUDE.md"

### The section to install

```markdown
## COMMIT STYLE

Load the /commit-style skill before writing any commit message. One change per commit, tests land with it; structural moves in their own commits. Tim Pope style: imperative mood, capitalized, 50-char subject hard limit, no trailing period, no conventional commit prefixes (feat:, fix:, etc.). Wrap body at 72 chars. Always use HEREDOC formatting.
```
