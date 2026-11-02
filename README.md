
Dispatch paces itself against the account's usage window so a long
chain leaves part of every window free. It reads `~/.claude/usage.json`,
written by the status line; run `/dispatch setup-pacing` once to install
that, and pass `--pace N` (default 95, 100 turns it off) to change the
threshold. Without the file it runs unpaced. See
`workflow/skills/dispatch/references/pacing-setup.md`.
# skills--private

Personal Claude Code skills marketplace.

## Skills

| Skill | Description |
|-------|-------------|
| `***REMOVED***` | Writing review assistant for blog posts |
| `test-design` | Design, write, and review tests in any language: layers, state objects, factories. Go, Node, and Python conventions in `references/`. Replaces `review-go-tests` |
| `commit-style` | Tim Pope-style git commit messages |
| `story-definition` | Feature idea to thin, testable stories: goal, verification, walking skeleton, slices. Stories an agent can run without questions |
| `dispatch` | Hands one or more stories to implementer agents and runs them to landed, paced against the usage window: worktree build with test-writer and green agents, an arbiter for test disputes, independent spec/quality/security reviewers, bounded fix rounds, coordinator merges. Ships the `agents/` and the green-agent test guard hook |
| `beads-workflow` | The beads workflow — creating, claiming, updating, and closing beads with provenance as the goal |

## Install

Add the marketplace, then install the plugin:

```
/plugin marketplace add github:gaqzi/skills--private
/plugin install workflow@gaqzi--private
```

Claude Code will check for updates automatically on startup.

## How updates work

Claude Code tracks which git commit SHA it installed from. When the remote repo has new commits, Claude Code detects the change and offers to update.

**To publish an update:**

1. Edit your skill(s)
2. Commit and push

```bash
git add -A
git commit -m "Update ***REMOVED*** skill"
git push
```

After the change has landed on main, run `script/bump major|minor|patch` to raise the `version` in both manifests together, and commit that on its own. A change that touches nothing under `workflow/` (only tests, `script/`, docs or CLAUDE.md) needs no bump.

That's it. The next time Claude Code checks for updates on any machine where this plugin is installed, it will see the new commit and offer to pull it down.

**When does Claude Code check?** It checks on startup.

**To force an update now** (without waiting for the next startup check):

```
/plugin uninstall workflow@gaqzi--private
/plugin install workflow@gaqzi--private
```

## Version field

The `version` in plugin.json is metadata for your reference — Claude Code doesn't use it to decide whether to update. Updates are driven entirely by git commit SHA comparison. But bumping the version is useful so you can tell at a glance what's installed. Bump it only with `script/bump`, after a change has landed on main. The level follows the semver rule in CLAUDE.md's SKILL TEXT CHANGES. The important thing is that changes are committed and pushed.
