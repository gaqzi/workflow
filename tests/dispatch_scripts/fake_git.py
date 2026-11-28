"""A fake git that answers each call as if it had run the command.

It models only the call forms and repo states the contract suite in
contract/ has checked against real git (decision wf-hvf); any other call
raises NotImplementedError naming it. Shas are made up (a sha1 of parents,
subject and tree), so tests normalise them and never compare them.

In memory: the commit graph (linear history, each commit holding a whole-tree
snapshot), branches, HEAD, the index and the rebase state of each worktree.
On the real filesystem, because the script under test reads them itself: the
.git dir (HEAD, hooks/), the .git file and admin dir of a linked worktree,
rebase-merge/done, hooks, and the working-tree files. No git is spawned; an
`--exec` line runs under `sh -c` in the worktree, except a line starting
`git `, which the fake answers itself.

Interface:
  FakeGit().run(argv, cwd, env) -> subprocess.CompletedProcess  (argv is after `git`)
  FakeGit().popen(argv, cwd, env) -> FakeProcess (stdout, wait, poll, terminate)
"""

import hashlib
import os
import queue
import shlex
import shutil
import signal
import subprocess
import threading
import types
from dataclasses import dataclass, field
from pathlib import Path

AMBIGUOUS = (
    "fatal: ambiguous argument '%s': unknown revision or path not in the working tree.\n"
    "Use '--' to separate paths from revisions, like this:\n"
    "'git <command> [<revision>...] -- [<file>...]'\n"
)
ALREADY_REBASING = (
    "fatal: It seems that there is already a rebase-merge directory, and\n"
    "I wonder if you are in the middle of another rebase.  If that is the\n"
    "case, please try\n"
    "\tgit rebase (--continue | --abort | --skip)\n"
    "If that is not the case, please\n"
    '\trm -fr "%s"\n'
    "and run me again.  I am stopping in case you still have something\n"
    "valuable there.\n\n"
)
EXEC_FAILED = (
    "warning: execution failed: %s\n"
    "You can fix the problem, and then run\n\n  git rebase --continue\n\n\n"
)
HOOK_FAILED = (
    "error: 'prepare-commit-msg' hook failed\n"
    "hint: Could not execute the todo command\n"
)


# ---- pure helpers -----------------------------------------------------------


def commit_id(parents, subject, tree):
    text = repr((tuple(parents), subject, sorted(tree.items())))
    return hashlib.sha1(text.encode()).hexdigest()


def chain(commits, sha):
    """The commits reachable from sha, newest first (history is linear)."""
    found = []
    while sha is not None:
        found.append(sha)
        parents = commits[sha].parents
        sha = parents[0] if parents else None
    return found


def merge_base(commits, a, b):
    reachable = set(chain(commits, b))
    return next((sha for sha in chain(commits, a) if sha in reachable), None)


def commits_between(commits, excluded, included):
    """Commits reachable from included but not from excluded, oldest first."""
    hidden = set(chain(commits, excluded)) if excluded else set()
    return [sha for sha in reversed(chain(commits, included)) if sha not in hidden]


def three_way(base, ours, theirs):
    """Whole-file merge: (merged tree, conflicting paths). A file changed differently on both sides conflicts."""
    merged, conflicts = {}, []
    for name in sorted(set(base) | set(ours) | set(theirs)):
        b, o, t = base.get(name), ours.get(name), theirs.get(name)
        if o == t or t == b:
            chosen = o
        elif o == b:
            chosen = t
        else:
            conflicts.append(name)
            chosen = o
        if chosen is not None:
            merged[name] = chosen
    return merged, conflicts


def status_lines(head_tree, index, workdir, conflicts):
    """`status --porcelain --untracked-files=no`: workdir maps each tracked name to its text, or None when missing."""
    lines = []
    for name in sorted(set(head_tree) | set(index) | set(conflicts)):
        if name in conflicts:
            lines.append("UU " + name)
            continue
        if name not in head_tree:
            staged = "A"
        elif name not in index:
            staged = "D"
        else:
            staged = " " if head_tree[name] == index[name] else "M"
        if name not in index:
            unstaged = " "
        elif workdir[name] is None:
            unstaged = "D"
        else:
            unstaged = " " if workdir[name] == index[name] else "M"
        if staged + unstaged != "  ":
            lines.append(staged + unstaged + " " + name)
    return "".join(line + "\n" for line in lines)


def todo_lines(picks, execs):
    """Each pick followed by the exec lines, as git writes the todo."""
    todo = []
    for sha in picks:
        todo.append(("pick", sha))
        todo.extend(("exec", command) for command in execs)
    return todo


def parse_rebase_args(args):
    execs, rest, position = [], [], 0
    while position < len(args):
        if args[position] == "--exec" and position + 1 < len(args):
            execs.append(args[position + 1])
            position += 2
        else:
            rest.append(args[position])
            position += 1
    if len(rest) != 1 or rest[0].startswith("-"):
        raise NotImplementedError("git rebase " + " ".join(args))
    return execs, rest[0]


def parse_log_args(args):
    """(limit, format, reverse, rev) of the log forms the contract covers."""
    limit, fmt, reverse, rev = None, None, False, None
    for arg in args:
        if arg == "-1":
            limit = 1
        elif arg.startswith("--format="):
            fmt = arg[len("--format=") :]
        elif arg == "--reverse":
            reverse = True
        elif not arg.startswith("-") and rev is None:
            rev = arg
        else:
            raise NotImplementedError("git log " + " ".join(args))
    if fmt is None:
        raise NotImplementedError("git log " + " ".join(args))
    return limit, fmt, reverse, rev


def format_subject(fmt, subject):
    return fmt.replace("%s", subject)


# ---- state ------------------------------------------------------------------


@dataclass
class Commit:
    parents: tuple
    subject: str
    tree: dict


@dataclass
class Repo:
    common_dir: Path
    commits: dict = field(default_factory=dict)
    branches: dict = field(default_factory=dict)


@dataclass
class RebaseState:
    orig_branch: str
    orig_head: str
    rebase_head: str = None


@dataclass
class Worktree:
    root: Path
    admin: Path
    repo: Repo
    linked: bool
    head: tuple
    index: dict = field(default_factory=dict)
    conflicts: set = field(default_factory=set)
    rebase: RebaseState = None


def result(code=0, out="", err=""):
    return code, out, err


def once(code=0, out="", err=""):
    """An answer that is already complete, as steps."""
    if err:
        yield ("err", err)
    if out:
        yield ("out", out)
    return code


def collect(steps):
    """Run steps to the end: (exit code, stdout, stderr)."""
    out, err = [], []
    while True:
        try:
            stream, text = next(steps)
        except StopIteration as stop:
            return stop.value, "".join(out), "".join(err)
        (out if stream == "out" else err).append(text)


class StopRun(Exception):
    """The run was terminated; nothing more happens."""


class Control:
    """What a running call may be told to do: stop, killing the command it is waiting on."""

    def __init__(self):
        self._stopped = threading.Event()
        self._lock = threading.Lock()
        self._child = None

    def spawn(self, args, **kwargs):
        """Run a command to its end: (exit code, stdout, stderr); StopRun if halted meanwhile."""
        with self._lock:
            if self._stopped.is_set():
                raise StopRun()
            child = subprocess.Popen(
                args,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                **kwargs,
            )
            self._child = child
        out, err = child.communicate()
        if self._stopped.is_set():
            raise StopRun()
        return child.returncode, out, err

    def halt(self):
        with self._lock:
            self._stopped.set()
            if self._child is not None and self._child.poll() is None:
                self._child.kill()


class FakeProcess:
    """What the script needs of a Popen: git runs on its own thread while stdout is read.

    Like a real git, the run goes on while the script waits for a line (a signal to
    the script reaches it in the middle of a command), and terminate() while an
    `sh` exec blocks kills that command and leaves the rebase state on disk. That is
    the only terminate a contract case has checked; a terminate at any other point
    is not modelled: the run goes on until the next `sh` exec, or to its end if
    none is left, and wait() reports -15 either way. terminate_called and
    wait_called record what the script did.
    """

    def __init__(self, steps, control, stderr=None):
        self._steps = steps
        self._control = control
        self._stderr = stderr
        self._queue = queue.Queue()
        self.returncode = None
        self.terminate_called = False
        self.wait_called = False
        self.stdout = self._lines()
        self._thread = threading.Thread(target=self._pump, daemon=True)
        self._thread.start()

    def _pump(self):
        try:
            while True:
                try:
                    self._queue.put(next(self._steps))
                except StopIteration as stop:
                    self._queue.put(("done", stop.value))
                    return
        except StopRun:
            return
        except Exception as error:  # noqa: BLE001 - re-raised in the reader's thread
            self._queue.put(("raise", error))

    def _lines(self):
        while True:
            stream, value = self._queue.get()
            if stream == "done":
                self.returncode = value
                return
            if stream == "raise":
                raise value
            if stream == "out":
                yield from value.splitlines(keepends=True)
            elif self._stderr is not None:
                self._stderr.write(value)

    def wait(self):
        self.wait_called = True
        if self.returncode is None and self.terminate_called:
            self._thread.join()
            self.returncode = -signal.SIGTERM
        elif self.returncode is None:
            for _ in self.stdout:
                pass
            self._thread.join()
        return self.returncode

    def poll(self):
        return self.returncode

    def terminate(self):
        self.terminate_called = True
        if self.returncode is None:
            self._control.halt()


class FakeGit:
    def __init__(self):
        self.worktrees = {}

    # ---- interface ----------------------------------------------------------

    def run(self, argv, cwd, env=None):
        code, out, err = collect(self._steps(list(argv), Path(cwd), env, Control()))
        return subprocess.CompletedProcess(["git", *argv], code, out, err)

    def popen(self, argv, cwd, env=None, stderr=None):
        """stderr: where git's stderr goes as it is written (the script's, when inherited)."""
        control = Control()
        return FakeProcess(
            self._steps(list(argv), Path(cwd), env, control), control, stderr
        )

    def _steps(self, argv, cwd, env, control):
        answer = self._dispatch(argv, cwd, env, control)
        return answer if isinstance(answer, types.GeneratorType) else once(*answer)

    # ---- dispatch -----------------------------------------------------------

    def _dispatch(self, argv, cwd, env, control):
        name = argv[0] if argv else ""
        if argv[:1] == ["init"]:
            return self._init(argv, cwd)
        wt = self._worktree(cwd)
        if wt is None:
            return result(
                128,
                err="fatal: not a git repository (or any of the parent directories): .git\n",
            )
        handlers = {
            "add": self._add,
            "commit": self._commit,
            "checkout": self._checkout,
            "reset": self._reset,
            "rm": self._rm,
            "worktree": self._worktree_add,
            "rev-parse": self._rev_parse,
            "symbolic-ref": self._symbolic_ref,
            "status": self._status,
            "merge-base": self._merge_base,
            "rev-list": self._rev_list,
            "log": self._log,
            "diff": self._diff,
        }
        if name == "rebase":
            return self._rebase(wt, argv[1:], env, control)
        if name not in handlers:
            raise NotImplementedError("git " + " ".join(argv))
        return handlers[name](wt, argv[1:])

    def _worktree(self, cwd):
        here = str(cwd)
        roots = [r for r in self.worktrees if here == r or here.startswith(r + os.sep)]
        return self.worktrees[max(roots, key=len)] if roots else None

    # ---- repo reading helpers -----------------------------------------------

    def _head_sha(self, wt):
        kind, value = wt.head
        return wt.repo.branches.get(value) if kind == "branch" else value

    def _tree_of(self, wt, sha):
        return dict(wt.repo.commits[sha].tree) if sha else {}

    def _resolve(self, wt, name):
        if name == "HEAD":
            return self._head_sha(wt)
        if name == "REBASE_HEAD":
            return wt.rebase.rebase_head if wt.rebase else None
        if name in wt.repo.branches:
            return wt.repo.branches[name]
        return name if name in wt.repo.commits else None

    def _git_path(self, wt, name):
        return str(wt.admin / name) if wt.linked else ".git/" + name

    def _read_workdir(self, wt, names):
        files = {}
        for name in names:
            path = wt.root / name
            files[name] = path.read_text() if path.is_file() else None
        return files

    def _checkout_tree(self, wt, tree):
        """Make the working tree and index exactly this tree; call before moving HEAD."""
        for name in set(wt.index) - set(tree):
            (wt.root / name).unlink(missing_ok=True)
        for name, text in tree.items():
            path = wt.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        wt.index = dict(tree)
        wt.conflicts = set()

    def _new_commit(self, wt, parent, subject, tree):
        parents = (parent,) if parent else ()
        sha = commit_id(parents, subject, tree)
        wt.repo.commits[sha] = Commit(parents, subject, dict(tree))
        return sha

    def _move_head(self, wt, sha):
        kind, value = wt.head
        if kind == "branch":
            wt.repo.branches[value] = sha
        else:
            wt.head = ("detached", sha)

    # ---- building calls -----------------------------------------------------

    def _init(self, argv, cwd):
        if len(argv) != 4 or argv[:3] != ["init", "-q", "-b"]:
            raise NotImplementedError("git " + " ".join(argv))
        git_dir = cwd / ".git"
        (git_dir / "hooks").mkdir(parents=True, exist_ok=True)
        (git_dir / "HEAD").write_text(f"ref: refs/heads/{argv[3]}\n")
        repo = Repo(common_dir=git_dir)
        self.worktrees[str(cwd)] = Worktree(
            root=cwd, admin=git_dir, repo=repo, linked=False, head=("branch", argv[3])
        )
        return result()

    def _add(self, wt, args):
        if len(args) != 1 or args[0].startswith("-"):
            raise NotImplementedError("git add " + " ".join(args))
        path = wt.root / args[0]
        if not path.is_file():
            return result(
                128, err=f"fatal: pathspec '{args[0]}' did not match any files\n"
            )
        wt.index[args[0]] = path.read_text()
        return result()

    def _commit(self, wt, args):
        if len(args) != 3 or args[:2] != ["-q", "-m"]:
            raise NotImplementedError("git commit " + " ".join(args))
        head = self._head_sha(wt)
        if wt.head[0] == "branch" and head and wt.index == self._tree_of(wt, head):
            return result(
                1,
                out=f"On branch {wt.head[1]}\nnothing to commit, working tree clean\n",
            )
        self._move_head(wt, self._new_commit(wt, head, args[2], wt.index))
        return result()

    def _checkout(self, wt, args):
        if len(args) == 3 and args[:2] == ["-q", "-b"]:
            wt.repo.branches[args[2]] = self._head_sha(wt)
            wt.head = ("branch", args[2])
            return result()
        if len(args) == 3 and args[:2] == ["-q", "--orphan"]:
            wt.head = ("branch", args[2])
            return result()
        if len(args) == 3 and args[:2] == ["-q", "--detach"]:
            sha = self._resolve(wt, args[2])
            self._checkout_tree(wt, self._tree_of(wt, sha))
            wt.head = ("detached", sha)
            return result()
        if len(args) == 2 and args[0] == "-q" and not args[1].startswith("-"):
            if args[1] not in wt.repo.branches:
                return result(
                    1,
                    err=f"error: pathspec '{args[1]}' did not match any file(s) known to git\n",
                )
            self._checkout_tree(wt, self._tree_of(wt, wt.repo.branches[args[1]]))
            wt.head = ("branch", args[1])
            return result()
        raise NotImplementedError("git checkout " + " ".join(args))

    def _reset(self, wt, args):
        if args not in (["-q", "--hard"], ["-q", "--hard", args[-1]]):
            raise NotImplementedError("git reset " + " ".join(args))
        target = self._resolve(wt, args[2]) if len(args) == 3 else self._head_sha(wt)
        self._checkout_tree(wt, self._tree_of(wt, target))
        if target:
            self._move_head(wt, target)
        return result()

    def _rm(self, wt, args):
        if args != ["-q", "-rf", "."]:
            raise NotImplementedError("git rm " + " ".join(args))
        self._checkout_tree(wt, {})
        return result()

    def _worktree_add(self, wt, args):
        if len(args) != 4 or args[:2] != ["add", "-q"]:
            raise NotImplementedError("git worktree " + " ".join(args))
        path, branch = Path(args[2]), args[3]
        admin = wt.repo.common_dir / "worktrees" / path.name
        admin.mkdir(parents=True)
        (admin / "HEAD").write_text(f"ref: refs/heads/{branch}\n")
        path.mkdir(parents=True)
        (path / ".git").write_text(f"gitdir: {admin}\n")
        linked = Worktree(
            root=path, admin=admin, repo=wt.repo, linked=True, head=("branch", branch)
        )
        self._checkout_tree(linked, self._tree_of(linked, wt.repo.branches[branch]))
        self.worktrees[str(path)] = linked
        return result()

    # ---- read calls ---------------------------------------------------------

    def _rev_parse(self, wt, args):
        if args == ["HEAD"]:
            sha = self._head_sha(wt)
            if sha is None:
                return result(128, out="HEAD\n", err=AMBIGUOUS % "HEAD")
            return result(out=sha + "\n")
        if args == ["--abbrev-ref", "HEAD"]:
            kind, value = wt.head
            return result(out=(value if kind == "branch" else "HEAD") + "\n")
        if len(args) == 2 and args[0] == "--git-path":
            return result(out=self._git_path(wt, args[1]) + "\n")
        if args == ["--absolute-git-dir"]:
            return result(out=str(wt.admin) + "\n")
        if (
            len(args) == 3
            and args[:2] == ["--verify", "--quiet"]
            and args[2].endswith("^{commit}")
        ):
            sha = self._resolve(wt, args[2][: -len("^{commit}")])
            return result(out=sha + "\n") if sha else result(1)
        raise NotImplementedError("git rev-parse " + " ".join(args))

    def _symbolic_ref(self, wt, args):
        if args != ["-q", "--short", "HEAD"]:
            raise NotImplementedError("git symbolic-ref " + " ".join(args))
        kind, value = wt.head
        return result(out=value + "\n") if kind == "branch" else result(1)

    def _status(self, wt, args):
        if args != ["--porcelain", "--untracked-files=no"]:
            raise NotImplementedError("git status " + " ".join(args))
        head_tree = self._tree_of(wt, self._head_sha(wt))
        workdir = self._read_workdir(wt, set(wt.index))
        return result(out=status_lines(head_tree, wt.index, workdir, wt.conflicts))

    def _merge_base(self, wt, args):
        if len(args) != 2:
            raise NotImplementedError("git merge-base " + " ".join(args))
        shas = [self._resolve(wt, name) for name in args]
        for name, sha in zip(args, shas):
            if sha is None:
                return result(128, err=f"fatal: Not a valid object name {name}\n")
        base = merge_base(wt.repo.commits, shas[0], shas[1])
        return result(out=base + "\n") if base else result(1)

    def _rev_list(self, wt, args):
        if len(args) != 2 or args[0] != "--count" or ".." not in args[1]:
            raise NotImplementedError("git rev-list " + " ".join(args))
        left, right = args[1].split("..")
        excluded, included = self._resolve(wt, left), self._resolve(wt, right)
        if excluded is None or included is None:
            raise NotImplementedError("git rev-list " + " ".join(args))
        return result(
            out=f"{len(commits_between(wt.repo.commits, excluded, included))}\n"
        )

    def _log(self, wt, args):
        limit, fmt, reverse, rev = parse_log_args(args)
        sha = self._resolve(wt, rev or "HEAD")
        if rev and sha is None:
            return result(128, err=AMBIGUOUS % rev)
        if sha is None:
            return result(
                128,
                err=f"fatal: your current branch '{wt.head[1]}' does not have any commits yet\n",
            )
        shas = chain(wt.repo.commits, sha)[:limit]
        shas = list(reversed(shas)) if reverse else shas
        return result(
            out="".join(
                format_subject(fmt, wt.repo.commits[s].subject) + "\n" for s in shas
            )
        )

    def _diff(self, wt, args):
        if args != ["--name-only", "--diff-filter=U"]:
            raise NotImplementedError("git diff " + " ".join(args))
        return result(out="".join(name + "\n" for name in sorted(wt.conflicts)))

    # ---- rebase -------------------------------------------------------------

    def _rebase(self, wt, args, env, control):
        """Steps of a rebase: ("out" | "err", text) as git writes them; returns the exit code."""
        if args == ["--abort"]:
            return (yield from once(*self._rebase_abort(wt)))
        execs, onto_name = parse_rebase_args(args)
        state_dir = wt.admin / "rebase-merge"
        if wt.rebase is not None:
            return (
                yield from once(
                    128, err=ALREADY_REBASING % self._git_path(wt, "rebase-merge")
                )
            )
        onto = self._resolve(wt, onto_name)
        if onto is None or wt.head[0] != "branch":
            raise NotImplementedError("git rebase " + " ".join(args))
        if not os.access(wt.admin, os.W_OK):
            return (
                yield from once(
                    err=f"error: could not create temporary {state_dir}: Permission denied\n"
                )
            )
        orig_head = self._head_sha(wt)
        picks = commits_between(wt.repo.commits, onto, orig_head)
        todo = todo_lines(picks, execs)
        wt.rebase = RebaseState(orig_branch=wt.head[1], orig_head=orig_head)
        state_dir.mkdir()
        (state_dir / "done").write_text("")
        self._checkout_tree(wt, self._tree_of(wt, onto))
        wt.head = ("detached", onto)
        return (yield from self._replay(wt, todo, env, control))

    def _replay(self, wt, todo, env, control):
        for number, (kind, value) in enumerate(todo, 1):
            self._append_done(wt, kind, value)
            if kind == "pick":
                yield ("err", f"Rebasing ({number}/{len(todo)})\n")
                code, out, err = self._pick(wt, value, env)
            else:
                yield ("err", f"Executing: {value}\n")
                code, out, err = self._exec(wt, value, env, control)
            yield from once(0, out, err)
            if code != 0:
                return 1
        branch = wt.rebase.orig_branch
        wt.repo.branches[branch] = self._head_sha(wt)
        wt.head = ("branch", branch)
        shutil.rmtree(wt.admin / "rebase-merge")
        wt.rebase = None
        yield ("err", f"Successfully rebased and updated refs/heads/{branch}.\n")
        return 0

    def _append_done(self, wt, kind, value):
        if kind == "pick":
            line = f"pick {value} # {wt.repo.commits[value].subject}"
        else:
            line = "exec " + value
        with open(wt.admin / "rebase-merge" / "done", "a") as done:
            done.write(line + "\n")

    def _pick(self, wt, sha, env):
        commit = wt.repo.commits[sha]
        head = self._head_sha(wt)
        wt.rebase.rebase_head = None
        if commit.parents == (head,):
            self._checkout_tree(wt, commit.tree)
            wt.head = ("detached", sha)
            return 0, "", ""
        base = self._tree_of(wt, commit.parents[0] if commit.parents else None)
        merged, conflicts = three_way(base, self._tree_of(wt, head), commit.tree)
        self._checkout_tree(wt, merged)
        if conflicts:
            return self._stop_on_conflict(wt, sha, conflicts)
        return self._recommit(wt, head, sha, merged, env)

    def _stop_on_conflict(self, wt, sha, conflicts):
        for name in conflicts:
            (wt.root / name).write_text(
                f"<<<<<<< HEAD\n{wt.index[name]}=======\n"
                f"{wt.repo.commits[sha].tree.get(name, '')}>>>>>>> {sha[:7]}\n"
            )
        wt.conflicts = set(conflicts)
        wt.rebase.rebase_head = sha
        subject = wt.repo.commits[sha].subject
        out = "".join(
            f"Auto-merging {n}\nCONFLICT (content): Merge conflict in {n}\n"
            for n in conflicts
        )
        err = (
            f"error: could not apply {sha[:7]}... {subject}\n"
            + 'hint: Resolve all conflicts manually, mark them as resolved with\nhint: "git add/rm <conflicted_files>", then run "git rebase --continue".\n'
            + f"Could not apply {sha[:7]}... # {subject}\n"
        )
        return 1, out, err

    def _recommit(self, wt, head, commit_sha, merged, env):
        commit = wt.repo.commits[commit_sha]
        hook = wt.repo.common_dir / "hooks" / "prepare-commit-msg"
        if hook.exists() and os.access(hook, os.X_OK):
            message = wt.admin / "COMMIT_EDITMSG"
            message.write_text(commit.subject + "\n")
            ran = subprocess.run(
                [str(hook), str(message)],
                cwd=wt.root,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            if ran.returncode != 0:
                wt.rebase.rebase_head = commit_sha
                return 1, ran.stdout, ran.stderr + HOOK_FAILED
        wt.head = ("detached", self._new_commit(wt, head, commit.subject, merged))
        return 0, "", ""

    def _exec(self, wt, command, env, control):
        if command.startswith("git "):
            done = self.run(shlex.split(command)[1:], wt.root, env)
        else:
            code, out, err = control.spawn(["sh", "-c", command], cwd=wt.root, env=env)
            done = subprocess.CompletedProcess(command, code, out, err)
        if done.returncode != 0:
            return 1, done.stdout, done.stderr + EXEC_FAILED % command
        return 0, done.stdout, done.stderr

    def _rebase_abort(self, wt):
        if wt.rebase is None:
            return result(128, err="fatal: no rebase in progress\n")
        state = wt.rebase
        self._checkout_tree(wt, self._tree_of(wt, state.orig_head))
        wt.repo.branches[state.orig_branch] = state.orig_head
        wt.head = ("branch", state.orig_branch)
        shutil.rmtree(wt.admin / "rebase-merge")
        wt.rebase = None
        return result()
