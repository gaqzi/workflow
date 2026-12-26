# Below-bar findings

Part of "Reviewing feedback", run after the reads and before grouping.

A review that defers a finding puts it on its repo's below-bar
collector: one unclosed bead whose comments hold the findings. Read the
collector of every repo the review reads, by the same route as that
repo's feedback beads:

```bash
'<base-dir>/scripts/target-bd' list --label review:below-bar --status deferred --limit 0 --json
'<base-dir>/scripts/target-bd' comments <collector-id> --json
bd -C '<repo>' list --label review:below-bar --status deferred --limit 0 --json
bd -C '<repo>' comments <collector-id> --json
```

A repo with no collector has no findings. Read every comment, in parts
when the output is cut off: a partial count undercounts.

## What counts

Each separate defect is one occurrence, however many a comment or its
`Finding:` line holds. One copied from an older collector counts once; a
guess noted in two sessions counts twice. Leave out one that its own or
a later comment says is fixed, settled or resolved; one moved to its own
bead still counts, unless the review reads that bead too.

## Grouping

A finding has no kind: it may join a group of either, or form one with
other findings. It joins a group when the group's rule, followed, would
have prevented it, by the test in "Filing": one check settles both and
flags only what each names. It counts in one group, the closest, or on a
tie the larger. A topic is no rule: "test quality" would hold half the
findings and prevent none.

## Showing

Every count shown says how many of it are findings, and a candidate
lists each as `<repo> <collector-id>: <finding> (<where>)`. A finding
has no tier, category or `User said:` line, so it adds nothing to those;
a candidate of findings alone shows its tier as `none`. When a text on
main in any repo read, or in a target, fully states the rule, give its
`<file:line>`: the rule was missed, or added since. After the groups,
give in one line the number of findings read and the number in no
candidate.

Write nothing to a collector: closing it, and turning a single finding
into a bead, belong to its own triage.
