# Landing

Before landing a worker's branch, have a worker return
`git diff --shortstat` and, at 40 changed lines or fewer, the diff,
which you show in full; describe a longer one in a few lines with the
`git diff <base>..<head>` command. Ask for the approval the project
requires, or say the branch is ready to land.

For any other landing there is one record: hand each call you take on a
worker's question back to that worker, with your why, in the brief or
follow-up answering it; its return lists it in that layout, with no copy
of yours. A coordinated dispatch's calls are in its ledger. The landing
summary quotes from those returns and that ledger each call no rule
settled, whole, names each take once by heading and `Source:` line, even
when a return carries it, and counts the rest. The landing yes covers
the calls shown and lands even when the human overrules one with it; you
file the follow-up. A call never shown at landing still needs the
human's agreement at close-out.

When the change fixes a defect, the landing summary says the fix is
confirmed, naming the run on the changed code or text of the prompt or
path that showed the defect (the project's tests, a script or that
command count), or else inferred. Suggest no model or eval run beyond
what the project's instructions require; an inferred fix keeps its bead
open past the merge until real use of that prompt or path shows it, and
the summary says so and how it gets confirmed, plainly when that check
is the human's.

An isolated `workflow:worker` cannot reach the main checkout, so you
land its branch, once "Commits" allows it, by dispatch's "Land the
feature" steps 5 and 8, with the worktree path and branch its result
names. Run each step from the main checkout (your working directory)
with main checked out; otherwise stop and tell the user, never `cd` or
`-C`. If main has moved past the branch's base, first ask its worker, by
SendMessage, to rebase onto main in its worktree, resolve any conflict,
run the project's test command, and fold any resolution or fix into its
commit, which the go-ahead still covers, or abort and report what it
could not resolve; ask the user nothing, as the branch is unpushed. Once
main has not moved or the suite passes, fast-forward merge the branch
into main; when resolving changed the commit, your landing report says
so and names the file. If the worker cannot resolve a conflict or
failure, or the SendMessage fails, tell the user the branch and the file
or failure: main does not move, and the branch and its worktree stay
open. After the merge, ask the worker, by SendMessage, which files in
its worktree's `tmp/` must stay; a file and its worktree stay when:

- an open bead names the file, or names its folder (a bead that names
  only `tmp/` itself protects nothing)
- the project has no beads (`bd`), so every file stays
- it is a story draft not yet filed, as in "From intent to landed work"
- the worker is unreachable (the SendMessage fails)

When one holds, keep the worktree and branch, named with their paths in
the hand-off, and out of "land the plane"'s cleanup until the reason
ends or the user says to remove them. Otherwise remove its worktree and
delete its branch with one call,
`<dispatch skill's dir>/script/cleanup-landed <worker branch>`, bare,
nothing chained to it, and handle its output as dispatch's "Cleanup of
landed work" says: `removed` and `gone` pass silently; `in-use` leaves
the worktree and branch, named to the user as open until "land the
plane" with the call as a cleanup line; `blocked`, and any call the
harness blocks or prompts for, is a blocked call, a cleanup line with
Settings, once shown, never retried through a prompt; `unproven`,
`refused` and exit 2 go to the user once, never rerun that session. The
go-ahead to land covers these steps and nothing more: main is not
pushed.

After the cleanup step, whether or not the call ran, and before the
turn's last message (a record claims only what is on disk), rewrite the
thread's record: standing `landed`, state `landed`, `main at` main's
head in full (`git rev-parse main` in the main checkout), the common
fields as at the spawn, and a `leftover=` for the landed worker's
worktree and branch, unless `cleanup-landed` printed `removed` or `gone`
for them, and for each earlier worker's worktree and branch the hand-off
text carries. A worktree is given as its absolute path; any other value
is a branch name. When `write-record` exits 1 or 2, put one `Note:` line
in the turn's last message and go on.

"Land the plane", with no ask, approves each landing ask the user saw
before it, a dispatcher's `Land <epic> on main?` included (send its land
request), and the cleanup still left: land each as above, then run the
cleanup lines as dispatch's "Cleanup of landed work" sets out, with its
check of main in the main checkout and of every line. A landing reported
ready after the last message the user saw is asked under a new thread
id, not landed. With every shown landing done, asks or not, run once the
version bump the project's instructions set, if any, and push main and
the story tracker. The closing message puts every other open ask again
whole, never in the hand-off, and names each ask and each epic escalated
instead of landed as still open.
