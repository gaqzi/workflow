# Landing

Before landing a worker's branch, have a worker return its diff's size
(`git diff --shortstat`) and, when it changes 40 lines or fewer, the
diff itself. Show it in full; describe a longer one in a few lines and
give the `git diff <base>..<head>` command to read it in full. Ask for
the approval the project requires, or say the branch is ready to land.

For any other landing there is one record: hand each call you take on a
worker's question back to that worker, with your why, in the brief or
follow-up that answers it; its return lists it in that layout, and you
write no separate copy. A coordinated dispatch's calls are in its
ledger. The landing summary quotes each call no rule settled from those
returns and that ledger, with all its lines, names each take once, by
heading and `Source:` line, also when a return carries it, and gives the
count of the rest. The landing yes covers the calls shown, and still
lands when the human overrules one with it: you file the follow-up. A
call never shown at landing keeps the need for the human's agreement at
close-out.

When the change fixes a defect, the landing summary says whether the fix
is confirmed or inferred. Confirmed means a run on the changed code or
text, on the prompt or path that showed the defect; name that run.
Anything else is inferred: say so. A check the project already has (its
tests, a script, the command that showed the defect) may confirm it
before the landing. Suggest no model or eval run beyond what the
project's instructions already require; a fix still inferred keeps its
bead open past the merge until the next real use of that prompt or path
shows it. The summary says so, and how the fix gets confirmed (which
run, prompt or path), plainly when that check is the human's.

A `workflow:worker` that ran with worktree isolation cannot reach the
main checkout, so you land its branch yourself, once landing is allowed
as "Commits" says, following dispatch's "Land the feature" steps 5 and
8, with the worktree path and branch the worker's result names. Run each
step from the main checkout (your working directory) with main checked
out; otherwise stop and tell the user, never `cd` or `-C`. If main has
moved past the branch's base, first ask the worker that built it, by
SendMessage, to rebase its branch onto main in its worktree, resolve any
conflict, run the project's test command there, and fold any resolution
or fix into its commit, which the landing's go-ahead still covers, or
abort the rebase and report what it could not resolve. Ask the user
nothing for it: the branch is unpushed. Once main has not moved or the
worker reports the suite passing, fast-forward merge the branch into
main; when resolving changed the commit's content, your landing report
says so and names the file. If the worker cannot resolve a conflict or
failure, or the SendMessage fails, tell the user the branch and the file
or failure: main does not move, and the branch and its worktree stay
open, named to the user. After the merge, ask the worker, by
SendMessage, to name each file in its worktree's `tmp/` that must stay;
a file and its worktree stay for one of these reasons:

- an open bead names the file, or names its folder (a bead that names
  only `tmp/` itself protects nothing)
- the project has no beads (`bd`), so every file stays
- it is a story draft not yet filed, as in "From intent to landed work"
- the worker is unreachable (the SendMessage fails)

When a reason holds, leave the worktree and its branch, and name them in
the hand-off with the paths; "land the plane"'s cleanup leaves it alone
until its reason ends or the user says to remove it. Otherwise remove
its worktree and delete its branch with one call,
`<dispatch skill's dir>/script/cleanup-landed <worker branch>`, bare,
nothing chained to it, and handle its output as dispatch's "Cleanup of
landed work" says: `removed` and `gone` pass silently; `in-use` leaves
the worktree and branch, named to the user as open until "land the
plane" with the call as a cleanup line; `blocked`, and any call the
harness blocks or prompts for, is a blocked call, a cleanup line with
Settings, once shown, never retried through a prompt; `unproven`,
`refused` and exit 2 go to the user once, and it is not run again in
that session. The go-ahead to land covers these steps and nothing more:
main is not pushed.

After the cleanup step, whether or not the call ran, and before the
turn's last message (a record claims only what is on disk), rewrite the
thread's record: standing `landed`, state `landed`, `main at` main's
head in full (`git rev-parse main` in the main checkout), the common
fields as at the spawn, and a `leftover=` for the landed worker's
worktree and branch, unless `cleanup-landed` printed `removed` or `gone`
for them, and for each earlier worker's worktree and branch the hand-off
text carries. A worktree is its absolute path: a value starting with `/`
is a worktree path, any other a branch name. When `write-record` exits 1
or 2, put one `Note:` line in the turn's last message and go on.

"Land the plane" approves the cleanup still left, with no separate ask:
run the cleanup lines as dispatch's "Cleanup of landed work" sets out,
with its check of main in the main checkout and of every line.
