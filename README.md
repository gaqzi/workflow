# skills--private

Personal Claude Code skills marketplace.

## Skills

| Skill | Description |
|-------|-------------|
| `***REMOVED***` | Writing review assistant for blog posts |
| `review-go-tests` | Review and write Go tests for structure, readability, and mock hygiene |
| `commit-style` | Tim Pope-style git commit messages |
| `beads-provenance` | Establishing provenance on bead operations — reasoning capture, field selection, relationship linking |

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
2. Bump the `version` in `workflow/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` (optional but recommended for your own tracking)
3. Commit and push

```bash
git add -A
git commit -m "Update ***REMOVED*** skill"
git push
```

That's it. The next time Claude Code checks for updates on any machine where this plugin is installed, it will see the new commit and offer to pull it down.

**When does Claude Code check?** It checks on startup.

**To force an update now** (without waiting for the next startup check):

```
/plugin uninstall workflow@gaqzi--private
/plugin install workflow@gaqzi--private
```

## Version field

The `version` in plugin.json is metadata for your reference — Claude Code doesn't use it to decide whether to update. Updates are driven entirely by git commit SHA comparison. But bumping the version is useful so you can tell at a glance what's installed:

```
1.0.0 → initial release
1.1.0 → added or significantly changed a skill
1.0.1 → minor tweaks to an existing skill
```

Use whatever scheme makes sense to you. The important thing is that changes are committed and pushed.
