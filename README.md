# workflow

Personal Claude Code skills marketplace.

## Skills

| Skill            | Description                                                                                                  |
| ---------------- | ------------------------------------------------------------------------------------------------------------ |
| `majordomo`      | A coordinator session that turns ideas into stories and delegates the work                                   |
| `feedback`       | Records pushbacks against the skill they concern, so a correction outlives the session                       |
| `hear-me-out`    | Disagreement resolution when the agent and the human hold different theories                                 |
| `project-setup`  | Sets a project up to work with the workflow                                                                  |
| `commit-style`   | Tim Pope-style git commit messages                                                                           |
| `rex-review`     | Shows a long text in a Rex tab for review                                                                    |
| `beads-workflow` | The beads workflow — creating, claiming, postponing, updating, and closing beads with provenance as the goal |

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
claude plugin marketplace add gaqzi/workflow
claude plugin install workflow@workflow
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
git commit -m "Update commit-style skill"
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
claude plugin uninstall workflow@workflow
claude plugin install workflow@workflow
```

## Version field

The `version` in plugin.json is metadata for your reference — Claude
Code doesn't use it to decide whether to update. Updates are driven
entirely by git commit SHA comparison. But bumping the version is useful
so you can tell at a glance what's installed. Bump it only with
`script/bump`, after a change has landed on main. The level follows the
semver rule in CLAUDE.md's SKILL TEXT CHANGES. The important thing is
that changes are committed and pushed.
