# skills--private

Personal Claude Code skills marketplace.

## Skills

| Skill            | Description                                                                                                                                                      |
| ---------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `***REMOVED***` | Writing review assistant for blog posts                                                                                                                          |
| `test-design`    | Design, write, and review tests in any language: layers, state objects, factories. Go, Node, and Python conventions in `references/`. Replaces `review-go-tests` |
| `commit-style`   | Tim Pope-style git commit messages                                                                                                                               |
| `beads-workflow` | The beads workflow — creating, claiming, updating, and closing beads with provenance as the goal                                                                 |

`story-definition` and `dispatch` moved to the bjornstack plugin
(`bjornstack:story-definition`, `bjornstack:dispatch`, with the
implementer, reviewer, test-writer, green and arbiter agents); install
bjornstack to define stories and to dispatch them. Majordomo starts
dispatch as `/bjornstack:dispatch`.

## Development setup

1. Install [Nix](https://nixos.org/download) with flakes enabled.
2. Install [direnv](https://direnv.net) and run `direnv allow` in the
   repo, so `.envrc` loads the flake's dev shell.
3. Run `script/bootstrap`.

The flake pins every tool the scripts and tests use. git, bd, dolt,
claude, rex and ccli stay installed system-wide: bd and dolt run as
machine-wide services, rex works with the globally running Rex server,
and claude updates itself.

## Install

Add the marketplace, then install the plugin:

```
/plugin marketplace add github:gaqzi/skills--private
/plugin install workflow@gaqzi--private
```

Claude Code will check for updates automatically on startup.

## How updates work

Claude Code tracks which git commit SHA it installed from. When the
remote repo has new commits, Claude Code detects the change and offers
to update.

**To publish an update:**

1. Edit your skill(s)
2. Commit and push

```bash
git add -A
git commit -m "Update ***REMOVED*** skill"
git push
```

After the change has landed on main, run `script/bump major|minor|patch`
to raise the `version` in both manifests together, and commit that on
its own. A change that touches nothing under `workflow/` (only tests,
`script/`, docs or CLAUDE.md) needs no bump.

That's it. The next time Claude Code checks for updates on any machine
where this plugin is installed, it will see the new commit and offer to
pull it down.

**When does Claude Code check?** It checks on startup.

**To force an update now** (without waiting for the next startup check):

```
/plugin uninstall workflow@gaqzi--private
/plugin install workflow@gaqzi--private
```

## Version field

The `version` in plugin.json is metadata for your reference — Claude
Code doesn't use it to decide whether to update. Updates are driven
entirely by git commit SHA comparison. But bumping the version is useful
so you can tell at a glance what's installed. Bump it only with
`script/bump`, after a change has landed on main. The level follows the
semver rule in CLAUDE.md's SKILL TEXT CHANGES. The important thing is
that changes are committed and pushed.
