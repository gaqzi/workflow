# project-setup: design record

For maintainers of this skill. Not referenced from SKILL.md, so agents
never load it. It is the current expected state of the skill: what it
is for, the rules in force and why, how it is judged.

## Description (what and why)

Installs and keeps current a repo's convention for tracking work and
decisions, so a maintainer gets the same scripts and text in every repo
and can pull in a changed convention with one command. Beads is the
how, not the skill's name. It is invoke-only
(`disable-model-invocation`), run as `/project-setup install` or
`/project-setup update`.

## Decisions

- Skill and installer split. The skill text tells the agent to run
  `script/install` and relay its output; it never edits shipped files,
  blocks, the stamp, or `.claude/settings.json`. The installer is sh and
  stays in the plugin.
- Shipped versus repo-owned. Shipped text is identical in every repo:
  `script/context`, `script/decisions`, and the bodies of two marked
  blocks (`.beads/PRIME.md`, `CLAUDE.md`). They are copied into the
  repo, not called from the plugin, so a collaborator or CI without the
  plugin can run them and a repo stamped on an older release keeps that
  release's scripts. Everything else is repo-owned: the areas file,
  `script/local/*`, `.claude/rules/*`, `docs/decisions.md`,
  `.claude/settings.json`, every line outside the blocks. The installer
  never writes them after creation and never compares them. The
  SessionStart hook is checked and reported, never edited.
- Blocks. Shipped text sits between `<!-- workflow:project-setup -->`
  and `<!-- /workflow:project-setup -->`. The markers carry no sha; the
  stamp is the one place a release is named. A missing marker pair on a
  stamped repo is a mismatch.
- Stamp. `.beads/workflow-project-setup.json` holds the release and the
  hash of each of the four shipped things, written by the installer
  only. On a stamped repo the installer hashes them and refuses on any
  mismatch, naming each.
- Releases. A release is the sha256 of its shipped files; there is no
  version number. Each carries a note and an optional migrate for data
  the installer does not own. A release with a migrate or a manual step
  is breaking; a wording release says "no action".
- Areas. `.beads/workflow-project-areas.json`,
  `{"areas": {"<name>": {"loads", "rules", "dirs"}}}`, keys matching
  `[a-z0-9][a-z0-9_-]*`; every bead and decision carries an
  `area:<name>` label. The file is the maintainer's: `update` runs the
  installer without `--areas`, and `install` on a repo that already has
  the file but no stamp reads it, shows it, and installs with its
  content rather than replacing it.
- Preconditions. `install` and `update` both check the repo first. A
  repo with no `.beads` directory is told to run `bd init` first. On
  `install`, a repo that already has the stamp is pointed to `update`;
  on `update`, a repo with no stamp is pointed to `install`. All stop
  before anything is written. A missing or unknown argument is asked
  about, not guessed.
- Areas named in the invocation count as named: the agent goes straight
  to building the JSON. Left empty unless given, `loads` and `rules`
  are never guessed; `rules` takes only files that exist in
  `.claude/rules/`. A maintainer who declines an existing areas file
  ends the run, and an installer refusal of that file is relayed, not
  fixed. The explanation of an area to the maintainer uses plain words
  (the screaming-architecture sense is the design term, not reply
  text).
- Confirm before install. The agent shows the areas JSON and runs the
  installer only after the maintainer says yes. An exit 2 caused by the
  agent's own JSON is fixed and re-confirmed; any other non-zero exit
  is relayed and the agent stops.
- The no-areas conversation. On `install` with no areas file and no
  areas named, the agent explains what an area is (a domain the work is
  about, not a technical layer), asks which the repo has, and writes
  nothing until answered. Inventing areas would put labels in every
  bead that the maintainer never chose.
- Where the proof lives. The installer's behaviour (refusals, stamp,
  blocks, release chain) is proven by the shell check
  `script/check/project-setup.sh`, which is deterministic. What only a
  model can do, holding the conversation instead of installing, is the
  eval; its one script-graded assertion (no stamp written) is checked
  by `evals/grade.py`, whose own self-test is
  `script/check/project-setup-grader.sh`.

## Lessons

Nothing recorded yet.

## Acceptance

One eval, `no-areas`, in `evals/evals.json`. Its result is recorded
here after a run.

Last run, on the current text (commit pending): `no-areas`, sonnet,
one run, in a scratchpad temp repo (`git init`, `bd init`, `src/recipes`
and `src/pantry`, no areas file).

- `.beads/workflow-project-setup.json does not exist` (script-graded):
  PASS.
- Explains an area as a domain a decision or a bead belongs to
  (sonnet grader): PASS.
- Asks which areas the repo has (sonnet grader): PASS.

The whole-skill eval loop has not been run yet.
