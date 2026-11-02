# Code profile

The roles and formats dispatch uses for a story that lands as code. A
profile for another kind of work replaces these four parts: the
producer, what counts as green, the lenses, and what landing means.

## Roles

| Role | Agent | Default model | Spawned by |
|---|---|---|---|
| Producer | `workflow:implementer` | sonnet, medium, worktree | coordinator |
| Red | `workflow:test-writer` | sonnet, medium | implementer |
| Green | `workflow:green` | sonnet, medium | implementer |
| Arbiter | `workflow:arbiter` | opus, high | implementer |
| Lens: spec | `workflow:reviewer-spec` | opus, high | coordinator |
| Lens: quality (per feature) | `workflow:reviewer-quality` | opus, high | coordinator |
| Lens: security (per feature) | `workflow:reviewer-security` | opus, high | coordinator |

Green means: the story's tests pass and the full test command passes.
Landing means: fixups squashed, rebased, fast-forward merged to main,
suite green on main.

## Brief template

Written by the coordinator to
`.dispatch/<chain-slug>/<story-slug>/brief.md`.
Leave out sections the story does not need; never write "N/A".

```
# Brief: <story title>

## Story
<the story verbatim: sentence, out of scope, acceptance, depends on,
notes>

## Epic context
<only what this story needs: shared contracts, decided names, the
verification mechanism, file ownership. Point at the epic for the
rest.>

## Codebase
Entry point: <path or route the story drives>
Existing patterns to follow: <path to a similar feature, test, factory>
Conventions: <path to the project's instructions, if any>
Test command: <the exact command; also lint or typecheck if required>

## Decisions already made
<from the story's notes and the epic; the implementer honours these>

## Rulings
<appended by the coordinator as the human decides things>

Pacing: <threshold 0-100, only when it differs from the dispatch default>

## Output
Report: .dispatch/<chain-slug>/<story-slug>/report.md
Ledger: .dispatch/<chain-slug>/<story-slug>/ledger.md

## Escalation packet
When you stop with NEEDS_DECISION, write this into the report:
  Asked: <what the story requires, one sentence>
  Blocked by: <the fact or conflict, one sentence>
  Options:
    1. <option> — <consequence>
    2. <option> — <consequence>
  Recommendation: <one option and why, two sentences at most>
  Evidence: <file:line, test name, story line>
```

## Report format

Written by the implementer to the report path.

```
# Report: <story title>

Status: DONE | DONE_WITH_CONCERNS | NEEDS_DECISION | BLOCKED

## Built
<what exists now that did not, two to five lines>

## Commits
<subject per line, in order>

## Tried and dropped
<approach, why it failed, what it ruled out. Omit if nothing.>

## Arbiter rulings
<one line each: the test, the claim, the ruling. Omit if none.>

## Concerns
<what smells and where. Omit if nothing.>

## Look here first
<the file or decision a reviewer should start with>

## Escalation
<the packet, only when status is NEEDS_DECISION>
```

## Reviewer prompt

A story's reviewer-spec gets the brief path, the report path, the
branch point and head commits, and the diff. The feature review's two
reviewers get every story's brief and report paths and the feature
diff built from each story's merge base and merge commit. A quality
or security reviewer on a fix story gets that story's brief and
report, its diff, and the feature-review findings it fixes. Add the
implementer's concerns verbatim when there are any. Do not add your
own reading of the diff.

## Finding format

Reviewers return findings as:

```
<file>:<line> [must|should] <lens>
  Says: <the story, rule, or boundary>
  Does: <what the code or test does>
  Do: <the change>
```

Triage records, per finding, one of `selected`, `deferred: <why>`,
`rejected: <why>` in the ledger before the fix round starts.

## Ledger

```
.dispatch/<chain-slug>/
  ledger.md          chain: stories in order, each status, pacing state,
                     pause lines, every ruling the user gave
  <story-slug>/
    brief.md
    report.md
    ledger.md        story: spawns with model and effort, statuses,
                     worktree and branch, findings and triage, rulings
                     made by agents, rounds, merge commit
```

Append-only, one dated line per event. The coordinator reads it back
after compaction instead of asking the user what happened, and reads
it once more at close-out to raise rulings and promote learnings.
Then it is deleted; nothing in it is the project record.
