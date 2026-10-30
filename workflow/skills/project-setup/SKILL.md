---
name: project-setup
description: Installs and keeps current a repo's convention for tracking work and decisions: shipped scripts plus two marked blocks, stamped. Run as /project-setup install or /project-setup update.
argument-hint: install | update
disable-model-invocation: true
---

# Project setup

Gives a repo the convention for tracking its work and decisions, and
keeps it current as the convention changes. The convention is shipped
scripts copied into the repo, two marked blocks (in `.beads/PRIME.md`
and `CLAUDE.md`), and a stamp naming the release. Beads is how it is
done, not what this skill is about.

You run the installer and relay its output. You never edit the shipped
scripts, the blocks, the stamp, or `.claude/settings.json` yourself.

If the argument is missing or is neither `install` nor `update`, ask
which is meant.

## The installer

```
<this skill's base directory>/script/install --to <repo root> --areas '<json>'
```

The skill's base directory is given when the skill loads. The repo
root is `git rev-parse --show-toplevel`. Pass the JSON single-quoted,
with any `'` in it written as `'\''`.

Relay what it prints as it is. If it warns that the SessionStart hook
is missing, relay the warning and leave settings alone. On exit 2
caused by your own `--areas` JSON (a bad key, malformed JSON), fix the
JSON, show it again, and ask again. On any other non-zero exit,
including exit 2 on JSON that came from the maintainer's own areas
file, relay the output and stop: a refusal names what it found, and
you do not work around it.

## Areas

The repo's areas live in `.beads/workflow-project-areas.json`:

```
{"areas": {"<name>": {"loads": [...], "rules": [...], "dirs": [...]}}}
```

Keys match `[a-z0-9][a-z0-9_-]*`. Every area has all three fields; use
`[]` for what the maintainer did not give.

- `loads`: names of other areas in this same file whose decisions and
  rules this one builds on. Leave `[]` unless the maintainer gives it.
- `rules`: names of files in `.claude/rules/`, without the `.md`
  suffix. Leave `[]` unless the maintainer gives it, and take only
  names of files that exist there.
- `dirs`: repo-relative directories, each with a trailing slash.

## /project-setup install

Check the repo first.

- No `.beads` directory: say `bd init` must run first, and stop.
- `.beads/workflow-project-setup.json` exists: the repo is already set
  up. Point the maintainer to `/project-setup update` and stop.
- `.beads/workflow-project-areas.json` exists but there is no stamp:
  it is the maintainer's, so never edit or replace it. Read it, show
  it, and after the maintainer says yes, install with its content as
  `--areas`. If they decline, stop. Areas named in the invocation do
  not override the file: mention them and suggest the maintainer edit
  the file themselves if they want them.
- No areas file and no areas named (in the invocation, as in
  `/project-setup install billing search`, or in an answer): do not
  run the installer, run nothing that writes, and write nothing to the
  repo. Explain in the reply that an area is a domain the repo's work
  is about, the thing a decision or a bead belongs to (billing or
  search, say, not a layer such as api or db), and that every bead and
  decision will carry an `area:<name>` label. Ask which areas the repo
  has. You may propose candidates from what you see in the repo, but
  they are suggestions. Then wait for the answer.

When areas are named, in the invocation or in an answer, ask for any
directories that are not obvious, build the areas JSON, and show it.
Run the installer only after the maintainer says yes.

## /project-setup update

Check the repo first.

- No `.beads` directory: say `bd init` must run first, and stop.
- No `.beads/workflow-project-setup.json`: the repo is not set up.
  Point the maintainer to `/project-setup install` and stop.

Otherwise the areas file already exists and is the maintainer's. Run
the installer without `--areas` and relay the output.
