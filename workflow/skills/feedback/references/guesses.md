# Guesses at skill text

Part of "What counts as an item", run at every capture, items or not.

A guess is a moment in this session when a workflow skill's or agent's
text left two readings open, or had no value for the case at hand, and
you, or an agent you spawned that said so, picked one and the work
carried on. When the text made a step fail, be redone, stop or come out
wrong, it is a defect item instead, however small. Note only guesses the
session shows: do not reread the text to find more. A wish, or a view of
the text's length or style, is no guess.

Each guess is one comment on the below-bar collector in the skill's
target ("Where it goes"), after that section's `.beads` check. The
collector is the target's one deferred bead with this label:

```bash
'<base-dir>/scripts/target-bd' list --label review:below-bar --status deferred --limit 0 --json
'<base-dir>/scripts/target-bd' create "Below-bar review findings" --type task --labels review:below-bar,area:repo --status deferred
'<base-dir>/scripts/target-bd' comments add <collector-id> -f <scratchpad file holding the comment>
```

Create it only when the list is empty, with `area:plugin` in place of
`area:repo` for a bjornstack target, and no other label. Write the
comment with the Write tool:

```
Finding: <skill-name>: <the case the text does not settle, in one line>
Where: <plugin> <version>, <file, from the plugin's root>, "<section>"
Below bar: read as <the reading picked>, not <the other>; nothing redone, stopped or wrong.
Reviewer: feedback, a guess made in a session
Promote when: three sessions guess here, or one guess costs a redo.
```

The replacements in "Feedback that leaves the project" hold for every
line; a guess they leave unclear is neither noted nor shown. Match no
earlier note: the review counts repeats. Note one passage once per
session.

A guess is in no count of "Ending the run". When any was noted, a line
follows the counts lines: `Below bar: <g> guesses noted.` When the
`.beads` check or a call fails, or the list holds more than one
collector, retry nothing and print each comment not added, in full, in
the same message.
