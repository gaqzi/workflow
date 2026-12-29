# Landing

Before landing a worker's branch, have a worker return
`git diff --shortstat` and, at 40 changed lines or fewer, the diff,
shown in full; describe a longer one in a few lines with the
`git diff <base>..<head>` command. Ask for the project's required
approval, or say the branch is ready.

For other landings, a worker's return is the one record of its calls:
hand it each call on its question, with your why, in the brief or
follow-up, to list in that layout; a coordinated dispatch's are in its
ledger. The landing summary quotes from those each call no rule settled,
whole, names each take once by heading and `Source:` line, even when a
return carries it, and counts the rest. The yes covers the calls shown,
landing even when the human overrules one, whose follow-up you file. An
unshown call still needs their agreement at close-out.

For a defect fix, the summary says it is confirmed, naming the run, on
the changed code or text, of the prompt or path that showed the defect
(the project's tests, a script or that command count), or else inferred.
Suggest no model or eval run the project's instructions do not require.
An inferred fix's bead stays open until real use of that prompt or path
shows it; the summary says so and how, plainly when the check is the
human's.

You land an isolated `workflow:worker`'s branch, once "Commits" allows,
by dispatch's "Land the feature" steps 5 and 8, with its result's
worktree path and branch. Run each step in your working directory, the
main checkout on main (else stop and tell the user), never `cd` or `-C`.
If main moved past the branch's base, first have its worker, by
SendMessage, rebase onto main in its worktree, resolve conflicts, run
the project's tests and fold any fix into its commit (still under the
go-ahead), or abort and report what it could not; ask the user nothing,
the branch being unpushed. With main unmoved or the suite passing,
fast-forward main to the branch; if resolving changed the commit, say
so, naming the file. If the worker cannot resolve it, or the SendMessage
fails, tell the user the branch and file or failure; main does not move;
keep branch and worktree. After the merge, ask the worker by SendMessage
which worktree `tmp/` files must stay; one stays, with the worktree,
when:

- an open bead names the file or its folder (naming only `tmp/` protects
  nothing)
- the project has no beads (`bd`): every file stays
- it is an unfiled story draft ("From intent to landed work")
- the worker is unreachable (the SendMessage fails)

When one holds, name the worktree and branch, with paths, in the
hand-off and keep them from "land the plane"'s cleanup until the reason
ends or the user says to remove them. Otherwise remove both with one
bare call,
`<dispatch skill's dir>/script/cleanup-landed <worker branch>`, handling
its output as dispatch's "Cleanup of landed work" says, naming an
`in-use` branch as open until "land the plane"; but `blocked`, and any
call the harness blocks or prompts for, is a blocked call: a cleanup
line with Settings, once shown, never retried through a prompt. The
landing go-ahead covers only these steps; pushing follows "Commits".

After cleanup, run or not, before the last message, rewrite the thread's
record: standing and state `landed`, `main at` main's head
(`git rev-parse main` in the main checkout), the spawn's common fields,
and a `leftover=` for the landed worker's worktree and branch, unless
`cleanup-landed` printed `removed` or `gone` for them, and for each
earlier worker's in the hand-off text. A `write-record` exit 1 or 2 only
adds a `Note:` line in the last message.

"Land the plane" approves, with no ask, each landing ask the user saw
before it, a dispatcher's `Land <epic> on main?` included (send its land
request), and the cleanup left: land as above, run cleanup lines per
dispatch's "Cleanup of landed work". A landing reported ready after the
last message the user saw is asked under a new thread id, not landed.
With every shown landing done, asks or not, run the project's version
bump, if any, once, and push main and the story tracker. The closing
message, not the hand-off, puts every other open ask again whole and
names as still open each ask and epic escalated instead of landed.

In a turn that lands on main, by you or dispatch in this session (a
worker's branch, a dispatcher's epic once `main landed` is sent, a
coordinated dispatch after its step 6, a merge the user asked for), run
`<this skill's dir>/script/dispatch-status waiting` once, after the last
landing, before the last message, whatever you remember of paused runs.
Its failure stops nothing: handle the listed runs; each stderr line is
one line of the last message. A run matches when the project after
`waits for … in` is the landing's and the work id is the landed epic's,
a story's landed with it, or the landed thread's unit or briefed bead; a
`landed` record counts for nothing. Resume no other; mention one only if
its why seems to name what landed (say, a renamed bead):
`<epic-id> waits for <work id>; that may be what just landed. Say continue <epic-id> if so.`
A why with `; also needs: <condition>` matches only once the user's
words in this session or a bead it names show it, or you make it hold,
resuming it then; until then:
`<epic-id>: <work id> landed; still needs <condition>.` Resume a match
as `references/dispatcher.md`'s "A wait that is over" says.
