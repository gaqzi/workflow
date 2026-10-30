<!-- workflow:project-setup -->
## Starting work

```bash
bd ready                         # open, unblocked work
script/context <id>              # print what you need to start
```

`script/context` prints the bead (as `bd show` would), its parent epic's
design when it has one, its dependencies (each as `<id> [<status>] <title>`,
closed ones with their close reason), and an index of the current decisions
for the bead's `area:` labels (bead ID and title). The titles state each
decision; read the full rationale with `bd show <id>` when it matters for
the work. The script also prints a line when an `area:` label names an area the
repo does not list, with the valid areas; relabel the bead with one of
them.

Add `--claim` (before or after the id) to have the script claim the bead before
printing it, so the printed bead shows `in_progress`.
<!-- /workflow:project-setup -->
