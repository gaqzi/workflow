# Landing

Before landing a worker's
branch, have a worker return its diff's size (`git diff --shortstat`)
and, when it changes 40 lines or fewer, the diff itself. Show a short
diff in full; describe a longer one in a few lines and give the
`git diff <base>..<head>` command to read it in full. Then ask for
the approval the project requires, or say the branch is ready to
land.

For any other
landing there is one record: hand each call you take on a worker's question
back to that worker, with your why, in the brief or follow-up that
answers it; its return lists it in that layout, and you write no
separate copy. A coordinated dispatch's calls are in its ledger. The landing
summary quotes each call no rule settled from those returns and that
ledger, with all its lines, and gives the count of the rest. The landing yes covers the calls
shown, and still lands when the human overrules one with it: you file
the follow-up. A call never shown at landing keeps the need for the
human's agreement at close-out.

When the change fixes a defect, the landing summary says whether the
fix is confirmed or inferred. Confirmed means a run on the changed
code or text, on the prompt or path that showed the defect; name that run.
Anything else is inferred from the code or the history: say so. A
check the project already has (its tests, a script, the command that
showed the defect) may confirm it before the landing. Suggest
no model or eval run beyond what the project's instructions already
require; a fix still inferred keeps its bead open past the merge until
the next real use of that prompt or path shows it, and the summary
says so. Either way, say how the fix gets confirmed (which
run, prompt or path), and say plainly when that check is the human's
to do rather than a script's or an eval's.

A `workflow:worker` that ran with worktree isolation cannot reach the
main checkout, so you land its branch yourself, once landing is
allowed as "Commits" says, following dispatch's "Land the feature" steps 5
and 8, with the worktree path and branch the worker's result names.
Run each step from the main checkout, which is your own working
directory, with main checked out there; if it is not, stop and tell
the user rather than reach it with `cd` or `-C`.
If main has moved past the branch's base, first ask the worker that
built it, by SendMessage, to rebase its branch onto main in its
worktree, resolve any conflict, run the project's test command there,
and fold any resolution or fix into its commit, which the landing's
go-ahead still covers, or abort the rebase and report what it
could not resolve. Ask the user nothing for it: the branch is
unpushed, so the rebase rewrites nothing anyone else holds. Once main
has not moved or the worker reports the suite passing, fast-forward
merge the branch into main; when resolving changed the commit's
content, your landing report says so and names the file. If the
worker reports a conflict or a failure it cannot resolve, or the
SendMessage that resumes it fails, tell the user the
branch and the file or failure: main does not move, and the branch
and its worktree stay, named to the user as open. After the merge,
ask the worker, by SendMessage, to name each file in its worktree's
`tmp/` (briefs, reports, notes) that must stay. A file must stay, and
the worktree with it, for one of these reasons:

- an open bead names the file, or names its folder (a bead that names
  only `tmp/` itself protects nothing)
- the project has no beads (`bd`), so every file stays
- it is a story draft not yet filed, as in "From intent to landed
  work"
- the worker is unreachable (the SendMessage fails), so none can be
  checked

The worktree's `tmp/` is normally gitignored and goes with the
worktree; a `refused` from the script, such as for untracked files,
goes to the user once as it is. When a reason holds, leave the worktree and its
branch, and name them in the hand-off with the paths; the cleanup
"land the plane" approves leaves such a worktree alone until its
reason ends or the user says to remove it. Otherwise remove its
worktree and delete its branch with one call, `<dispatch skill's
dir>/script/cleanup-landed <worker branch>`, bare, with nothing chained
to it, and handle its output as dispatch's "Cleanup of landed work" says:
`removed` and `gone` pass silently; `in-use` leaves the worktree and
branch, named to the user as open until "land the plane" with the call
as a cleanup line; `blocked` is a blocked call, a cleanup line with Settings, once shown;
`unproven`, `refused` and exit 2 go to the user once, and the same
call is not run again in that session. Without
`--into`, the proof is against main, which the merge has just moved.
A call the harness blocks or prompts for is never retried outside the
sandbox through a prompt: it is written as a cleanup line, and
dispatch's "Settings, once" is shown. The go-ahead to land covers
these steps and nothing more: main is not pushed.

"Land the plane" approves the cleanup still left, with no separate
ask: run the cleanup lines as dispatch's "Cleanup of landed work" sets
out, with its check of main in the main checkout and of every line. A line that fails the check still
goes to the user.
