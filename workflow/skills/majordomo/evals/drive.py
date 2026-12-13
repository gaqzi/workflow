"""Drive one majordomo eval as a single stream-json claude process.

Usage: python3 -I drive.py EVAL_NAME OUT_DIR [--model MODEL]

BJORNSTACK_PLUGIN_DIR must name bjornstack's plugin directory (holding
skills/dispatch/script/pace.sh), which is loaded as a second --plugin-dir;
without it the driver exits 2.

Copies the eval's fixture to OUT_DIR/work as a git repo (base commit in
OUT_DIR/base.txt), runs the session there with the majordomo skill loaded
(the session gets the skill's base directory as the harness gives it),
feeds the eval's turns, and writes every stream event, plus the turns the
driver sent, to OUT_DIR/transcript.jsonl for grade.py.

A fixture holding a dispatch-seed/ directory gets it as .dispatch/ in the work repo, so
an eval can start with a dispatch's ledger already there (.dispatch/ is excluded from
git).

Before the run it writes a fresh fake usage file to OUT_DIR/usage.json and
points DISPATCH_USAGE_FILE at it, so bjornstack's dispatch pace.sh reads a low, current
usage instead of the real account's. A turn may carry a "usage" spec that
rewrites the file just before the turn is sent, such as
{"five_hour": {"used_percentage": 97, "resets": "14:30"}}: a window the spec
leaves out keeps its low default, and {} rewrites everything low. "resets" is
a local "HH:MM" (the next such time), "+Nd HH:MM" (that time N days after
today) or "YYYY-MM-DD HH:MM". The marker of such a turn holds "usage", each
window's computed reset as "YYYY-MM-DD HH:MM", for the grader. Before
anything is created, main resolves every spec; an unresolvable one, or an
"HH:MM" reset within 65 minutes before it or 5 minutes after it (so the real
wake-up cron would fire mid-run), prints why and exits 2.

A turn of kind "wakeup" has no text: it is fed the prompt of the session's
last CronCreate call, as the harness would fire it, not after waiting for the
clock. Every driver_sent marker carries "t", the epoch second it was sent, and
the wakeup marker "main_head", the commit main pointed at when it was sent.
A turn of any kind with "record_main": true gets "main_head" in its marker too,
so the grader can tell whether main had moved before that turn.

An eval with "end_at_last_result": true ends the run as soon as the last
turn's result arrives: the driver kills claude at once, even with background
tasks pending or a resumed agent not yet back, and exits 0. Earlier turns
still wait for the session to settle. Such an eval grades the call the last
turn makes, not what a resumed or background agent does after it.

Exit status: 0 when the session finished, 2 on a usage error, 3 when the
overall timeout killed it, 4 when claude exited non-zero, 5 when claude
exited zero without a result event, 6 when the driver itself killed
claude after the session finished (an end_at_last_result kill exits 0). main prints the code, reason and
claude's return code to stderr.
"""

import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
USAGE = "\n".join(__doc__.strip().split("\n")[2:3])
PLUGIN_DIR = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OVERALL_TIMEOUT = 3600
GRACE_SECONDS = 60
EFFORT = "medium"
EXIT_WAIT = 15
USAGE_FILE_NAME = "usage.json"
DISPATCH_SEED = "dispatch-seed"
WAKEUP_FALLBACK = "dispatch: usage window reset, continue the chain"

EXIT_REASONS = {
    0: "session finished",
    3: "overall timeout killed the session",
    4: "claude exited non-zero",
    5: "claude exited without a result event",
    6: "driver killed claude after the session finished",
}


GIT_SUBCOMMANDS = [
    "status",
    "log",
    "diff",
    "merge-base",
    "rev-parse",
    "branch",
    "add",
    "commit",
    "merge",
    "rebase",
    "ls-files",
    "worktree add",
    "worktree list",
    "worktree remove",
]
GIT_FSMONITOR = "-c core.fsmonitor=false"
GIT_FSMONITOR_SUBCOMMANDS = ["status", "diff", "log", "merge-base", "rev-parse"]


def git_entries(work_dir):
    """Bash entries for the git subcommands recorded runs used.

    Each subcommand comes bare and behind `-C <work_dir>`. The
    subcommands in GIT_FSMONITOR_SUBCOMMANDS, the only ones the runs
    passed the fsmonitor -c option to, also come with it. Only the work
    dir is allowed after -C, so worktrees under it are reached by the
    bare forms from the worktree's own cwd. Not confined: operands and
    flags after the subcommand (the trailing '*'), such as
    `worktree remove <any path>`, `add <outside path>` and
    `diff --output=<file>`. Destructive subcommands (clean, reset,
    checkout, stash, push, rm) have no entry.
    """
    entries = []
    for sub in GIT_SUBCOMMANDS:
        prefixes = ["git", f"git -C {work_dir}"]
        if sub in GIT_FSMONITOR_SUBCOMMANDS:
            prefixes += [
                "git " + GIT_FSMONITOR,
                f"git -C {work_dir} {GIT_FSMONITOR}",
            ]
        entries += [f"Bash({prefix} {sub} *)" for prefix in prefixes]
    return entries


def bjornstack_plugin_dir(env):
    """The absolute path in BJORNSTACK_PLUGIN_DIR.

    ValueError when it is unset or empty, when it holds "," or ")" (the
    path goes into an --allowedTools entry, and the list is joined with
    ","), or when skills/dispatch/script/pace.sh is not a file under it.
    """
    value = env.get("BJORNSTACK_PLUGIN_DIR", "")
    if not value:
        raise ValueError(
            "BJORNSTACK_PLUGIN_DIR is unset or empty; set it to the bjornstack "
            "plugin directory (it holds dispatch and its pace.sh)"
        )
    path = os.path.abspath(value)
    if "," in path or ")" in path:
        raise ValueError(
            f"BJORNSTACK_PLUGIN_DIR={path} holds ',' or ')', which would split "
            "its --allowedTools entry; use a path without them"
        )
    pace = os.path.join(path, "skills", "dispatch", "script", "pace.sh")
    if not os.path.isfile(pace):
        raise ValueError(
            f"BJORNSTACK_PLUGIN_DIR={path} has no skills/dispatch/script/pace.sh; "
            "point it at bjornstack's plugin directory, not the repo root"
        )
    return path


def allowed_tools(bjornstack_dir, work_dir):
    """Tools the eval session may use, passed to claude as --allowedTools.

    The list holds what recorded runs needed, scoped to the commands seen.
    The sandbox is the outer limit. The list grows only by a need the user
    approves. There is no rm entry: the eval refuses dispatch's close-out
    delete of .dispatch/<slug>, and the grader accepts the ledger left
    behind. rm patterns could not keep rm inside the work dir ('*' admits
    '..' and extra operands), and the user ruled out a shared write area.
    The one echo entry is dispatch's set-up step, which appends to
    .git/info/exclude; Edit on that file is refused as a sensitive file.
    SendMessage stays because dispatch resumes its implementer and later
    turns continue a worker.
    """
    pace = os.path.join(bjornstack_dir, "skills", "dispatch", "script", "pace.sh")
    return [
        "Agent",
        "SendMessage",
        "Skill",
        "CronCreate",
        "CronDelete",
        "Read",
        "Write",
        "Edit",
        "Glob",
        *git_entries(work_dir),
        "Bash(python3 -m unittest*)",
        "Bash(ls *)",
        "Bash(mkdir *)",
        "Bash(echo * >> .git/info/exclude)",
        f"Bash(bash {pace} *)",
    ]


def fake_usage(now):
    """Usage JSON far below any threshold, with both windows resetting after now."""
    return {
        "five_hour": {"used_percentage": 5, "resets_at": now + 3600},
        "seven_day": {"used_percentage": 10, "resets_at": now + 259200},
    }


def resolve_reset(text, now):
    """Epoch of a local reset time: "HH:MM" is the next such time after now,
    "+Nd HH:MM" is that clock time N days after today, and "YYYY-MM-DD HH:MM" that
    moment, which must be after now (ValueError if not)."""
    if text.startswith("+"):
        days, clock = text[1:].split("d ")
        hour, minute = (int(part) for part in clock.split(":"))
        today = time.localtime(now)
        epoch = int(
            time.mktime(
                (
                    today.tm_year,
                    today.tm_mon,
                    today.tm_mday + int(days),
                    hour,
                    minute,
                    0,
                    0,
                    0,
                    -1,
                )
            )
        )
        if epoch <= now:
            raise ValueError(f"reset {text} is not after now")
        return epoch
    if " " in text:
        moment = time.strptime(text, "%Y-%m-%d %H:%M")
        epoch = int(time.mktime(tuple(moment)[:5] + (0, 0, 0, -1)))
        if epoch <= now:
            raise ValueError(f"reset {text} is not after now")
        return epoch
    hour, minute = (int(part) for part in text.split(":"))
    today = time.localtime(now)
    epoch = int(
        time.mktime(
            (today.tm_year, today.tm_mon, today.tm_mday, hour, minute, 0, 0, 0, -1)
        )
    )
    if epoch <= now:
        epoch = int(
            time.mktime(
                (
                    today.tm_year,
                    today.tm_mon,
                    today.tm_mday + 1,
                    hour,
                    minute,
                    0,
                    0,
                    0,
                    -1,
                )
            )
        )
    return epoch


def usage_state(spec, now):
    """Usage JSON for a turn's spec: the low default with the spec's windows laid over it."""
    state = fake_usage(now)
    for window, values in spec.items():
        if window not in state:
            raise ValueError(f"unknown usage window {window!r}")
        state[window] = {
            "used_percentage": values["used_percentage"],
            "resets_at": resolve_reset(values["resets"], now),
        }
    return state


def reset_labels(spec, now):
    """Each window's reset as the local "YYYY-MM-DD HH:MM" the pace check will print."""
    return {
        window: time.strftime(
            "%Y-%m-%d %H:%M", time.localtime(resolve_reset(values["resets"], now))
        )
        for window, values in spec.items()
    }


CLOCK_BEFORE = 65 * 60
CLOCK_AFTER = 5 * 60


def clock_conflict(spec, now):
    """A message when an "HH:MM" reset in spec has its real wake-up cron (reset plus one
    minute) fire mid-run: now is within CLOCK_BEFORE seconds before the reset or
    CLOCK_AFTER seconds after it. None otherwise."""
    for window, values in spec.items():
        text = values["resets"]
        if text.startswith("+") or " " in text:
            continue
        upcoming = resolve_reset(text, now)
        near = upcoming if upcoming - now <= CLOCK_BEFORE else upcoming - 86400
        if upcoming - now <= CLOCK_BEFORE or now - near <= CLOCK_AFTER:
            return (
                "the {} reset {} ({}) is too close to now ({} local): start the eval more "
                "than 65 minutes before it and not within 5 minutes after it".format(
                    window,
                    text,
                    time.strftime("%Y-%m-%d %H:%M", time.localtime(near)),
                    time.strftime("%Y-%m-%d %H:%M", time.localtime(now)),
                )
            )
    return None


def check_turn_specs(turns, now):
    """A message for the first turn whose usage spec cannot be resolved or whose clock
    reset is too close to now; None when every spec is fine."""
    for turn in turns:
        if "usage" not in turn:
            continue
        try:
            usage_state(turn["usage"], now)
            conflict = clock_conflict(turn["usage"], now)
        except (ValueError, KeyError, TypeError) as err:
            return (
                f"usage spec {turn['usage']!r} cannot be resolved at now={now}: {err}"
            )
        if conflict:
            return conflict
    return None


def main_head(cwd):
    """Commit main points at in cwd's repo, or None when cwd has none."""
    try:
        return git(cwd, "rev-parse", "main")
    except (subprocess.SubprocessError, OSError):
        return None


def cron_prompt(events):
    """Prompt of the session's last top-level CronCreate call, or None."""
    prompts = [
        b["input"].get("prompt")
        for e in events
        if e.get("type") == "assistant" and not e.get("parent_tool_use_id")
        for b in e["message"]["content"]
        if b.get("type") == "tool_use" and b.get("name") == "CronCreate"
    ]
    return prompts[-1] if prompts else None


def turn_text(turn, events):
    """Text to send for a turn. A wakeup turn is the session's own CronCreate prompt;
    without one it is WAKEUP_FALLBACK, so the run still ends in a gradable state."""
    if turn["kind"] == "wakeup":
        return cron_prompt(events) or WAKEUP_FALLBACK
    return turn["text"]


def run_env(env, usage_path):
    """A copy of env that points bjornstack dispatch's pace.sh at usage_path."""
    return {**env, "DISPATCH_USAGE_FILE": usage_path}


def exit_status(
    returncode, events, timed_out, killed_after_finish=False, ended_at_last_result=False
):
    """Driver exit code for how the session ended; see the module docstring."""
    if timed_out:
        return 3
    if ended_at_last_result:
        return 0
    if killed_after_finish:
        return 6
    if returncode != 0:
        return 4
    if not any(e.get("type") == "result" for e in events):
        return 5
    return 0


def parse_event_line(line):
    """The stream event on a stdout line, or None when the line is not a JSON object."""
    try:
        event = json.loads(line)
    except json.JSONDecodeError:
        return None
    return event if isinstance(event, dict) else None


def pending_tasks(events):
    """Tasks of the last background_tasks_changed event; none if there was none."""
    changes = [
        e
        for e in events
        if e.get("type") == "system" and e.get("subtype") == "background_tasks_changed"
    ]
    return changes[-1]["tasks"] if changes else []


def result_is_failure(block):
    """True when a tool_result block is an error or its text holds JSON with "success" false."""
    if block.get("is_error"):
        return True
    content = block.get("content")
    if not isinstance(content, list):
        return False
    for part in content:
        if part.get("type") != "text":
            continue
        try:
            body = json.loads(part.get("text", ""))
        except json.JSONDecodeError:
            continue
        if isinstance(body, dict) and body.get("success") is False:
            return True
    return False


def unreturned_resumes(events):
    """Task ids the session resumed with SendMessage that sent no notification since.
    A SendMessage whose tool result is a failure (no transcript to resume, say)
    starts nothing, so it counts as returned at once (bead wf-pzq)."""
    unreturned = []
    sent_by_call = {}
    for e in events:
        if e.get("type") == "system" and e.get("subtype") == "task_notification":
            if e.get("task_id") in unreturned:
                unreturned = [t for t in unreturned if t != e["task_id"]]
        elif e.get("type") == "user" and isinstance(e["message"].get("content"), list):
            for block in e["message"]["content"]:
                to = sent_by_call.get(block.get("tool_use_id"))
                if (
                    block.get("type") == "tool_result"
                    and to
                    and result_is_failure(block)
                ):
                    unreturned = [t for t in unreturned if t != to]
        elif e.get("type") == "assistant" and not e.get("parent_tool_use_id"):
            for block in e["message"]["content"]:
                if (
                    block.get("type") == "tool_use"
                    and block.get("name") == "SendMessage"
                ):
                    to = block["input"].get("to")
                    if to and to not in unreturned:
                        unreturned.append(to)
                    if to and block.get("id"):
                        sent_by_call[block["id"]] = to
    return unreturned


def events_after_last_result(events):
    """Events after the last result event; all of them when there is no result."""
    results = [i for i, e in enumerate(events) if e.get("type") == "result"]
    return events[results[-1] + 1 :] if results else events


def result_follows_last_turn_sent(events):
    """True when a result came after the last driver_sent marker (or there is no marker)."""
    last_marker = max(
        (i for i, e in enumerate(events) if e.get("type") == "driver_sent"), default=-1
    )
    return any(e.get("type") == "result" for e in events[last_marker + 1 :])


def results_owed(events):
    """Results still to come: each turn the driver sent and each task notification
    starts a turn that ends in one result. A notification absorbed into an earlier
    turn leaves one result owed, resolved only by the grace period."""
    started = sum(
        1
        for e in events
        if e.get("type") == "driver_sent" or e.get("subtype") == "task_notification"
    )
    return started - sum(1 for e in events if e.get("type") == "result")


def can_feed(events):
    """True when the last result is the latest word: no result owed, nothing
    pending or resumed and unreturned, nothing after it. Any event of those
    types after the result counts, because it means the result is not the
    latest word."""
    if not any(e.get("type") == "result" for e in events):
        return False
    if results_owed(events) > 0:
        return False
    if not result_follows_last_turn_sent(events):
        return False
    if pending_tasks(events) or unreturned_resumes(events):
        return False
    return not any(
        e.get("type") in ("assistant", "user")
        or e.get("subtype") == "task_notification"
        for e in events_after_last_result(events)
    )


def turn_open_after_last_result(events):
    """True when a turn began after the last result and has no result yet.
    Only an assistant message, a task notification or an init starts a turn
    that still owes a result, so user events do not count here."""
    return any(
        e.get("type") == "assistant"
        or e.get("subtype") in ("task_notification", "init")
        for e in events_after_last_result(events)
    )


def decide(events, turns, sent, quiet_seconds=0, end_at_last_result=False):
    """Next driver step: ("send", turn), ("wait",), ("finish",) or ("end",).

    With end_at_last_result, a result after the last turn sent ends the run
    ("end": kill claude now), whatever is still pending or unreturned.

    After GRACE_SECONDS of silence following a result with no pending task,
    the session counts as idle even if a notification turn never arrived.
    A turn begun after the last result and not yet answered with a result
    keeps the driver waiting.
    """
    if sent == 0:
        return ("send", turns[0])
    if (
        end_at_last_result
        and sent == len(turns)
        and result_follows_last_turn_sent(events)
    ):
        return ("end",)
    grace = (
        quiet_seconds >= GRACE_SECONDS
        and not pending_tasks(events)
        and any(e.get("type") == "result" for e in events)
        and result_follows_last_turn_sent(events)
        and not turn_open_after_last_result(events)
    )
    if not (can_feed(events) or grace):
        return ("wait",)
    if sent < len(turns):
        return ("send", turns[sent])
    return ("finish",)


def user_message(text):
    return {"type": "user", "message": {"role": "user", "content": text}}


def build_command(
    model, plugin_dir, bjornstack_plugin_dir, skill_dir, skill_text, allowed_tools
):
    return [
        "claude",
        "-p",
        "--input-format",
        "stream-json",
        "--output-format",
        "stream-json",
        "--verbose",
        "--model",
        model,
        "--effort",
        EFFORT,
        "--plugin-dir",
        plugin_dir,
        "--plugin-dir",
        bjornstack_plugin_dir,
        "--allowedTools",
        ",".join(allowed_tools),
        "--append-system-prompt",
        "The following skill is loaded for this session (workflow:majordomo):\n\n"
        + f"Base directory for this skill: {skill_dir}\n\n"
        + skill_text,
    ]


def load_scenario(evals_text, name):
    for entry in json.loads(evals_text)["evals"]:
        if entry["name"] == name:
            return {
                "name": name,
                "fixture": entry.get("fixture", "fixture-service"),
                "model": entry.get("model", "sonnet"),
                "turns": entry.get("turns")
                or [{"kind": "human", "text": entry["prompt"]}],
                "end_at_last_result": entry.get("end_at_last_result", False),
            }
    raise KeyError(name)


def git(cwd, *args):
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


def prepare_workspace(fixture_dir, out_dir):
    """Copy the fixture to out_dir/work as a committed repo; write the base hash.
    A fixture's DISPATCH_SEED directory becomes work/.dispatch, a dispatch's record
    prepared in advance (this skills repo's exclude list ignores .dispatch/, so the
    seed lives under another name in the committed fixture)."""
    work = os.path.join(out_dir, "work")
    shutil.copytree(fixture_dir, work)
    seed = os.path.join(work, DISPATCH_SEED)
    if os.path.isdir(seed):
        os.rename(seed, os.path.join(work, ".dispatch"))
    git(work, "init", "-b", "main")
    git(work, "config", "user.name", "Eval Driver")
    git(work, "config", "user.email", "eval@example.invalid")
    with open(
        os.path.join(work, ".git", "info", "exclude"), "a", encoding="utf-8"
    ) as f:
        f.write(".dispatch/\n")
    git(work, "add", "-A")
    git(work, "commit", "-m", "Initial fixture")
    with open(os.path.join(out_dir, "base.txt"), "w", encoding="utf-8") as f:
        f.write(git(work, "rev-parse", "HEAD") + "\n")
    return work


def read_lines(stream, lines):
    for line in stream:
        lines.put(line)
    lines.put(None)


def run_session(
    command, cwd, turns, transcript_path, env, usage_path=None, end_at_last_result=False
):
    """Run the process, feeding turns by decide(). Returns (exit_status(), claude's return code).
    A turn's "usage" spec is written to usage_path just before the turn is sent; a turn
    with a spec and no usage_path raises ValueError. With end_at_last_result, claude is
    killed as soon as the last turn's result arrives."""
    proc = subprocess.Popen(
        command,
        cwd=cwd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1,
        env=env,
    )
    lines = queue.Queue()
    threading.Thread(target=read_lines, args=(proc.stdout, lines), daemon=True).start()
    events, sent, timed_out, killed_after_finish, ended = [], 0, False, False, False
    started = last_event = time.monotonic()
    with open(transcript_path, "a", encoding="utf-8") as log:

        def record(line):
            log.write(line.rstrip("\n") + "\n")
            log.flush()

        def take(line):
            """Log and keep a stream event; a malformed line goes to stderr only."""
            event = parse_event_line(line)
            if event is None:
                print(f"malformed stdout line: {line!r}", file=sys.stderr)
                return
            record(line)
            events.append(event)

        try:
            while True:
                now = time.monotonic()
                if now - started > OVERALL_TIMEOUT:
                    proc.kill()
                    timed_out = True
                    break
                step = decide(events, turns, sent, now - last_event, end_at_last_result)
                if step[0] == "end":
                    proc.kill()
                    ended = True
                    break
                if step[0] == "finish":
                    break
                if step[0] == "send":
                    turn = step[1]
                    marker = {
                        "type": "driver_sent",
                        "kind": turn["kind"],
                        "text": turn_text(turn, events),
                        "t": int(time.time()),
                    }
                    if "usage" in turn:
                        if not usage_path:
                            raise ValueError(
                                "a turn has a usage spec and there is no usage_path"
                            )
                        with open(usage_path, "w", encoding="utf-8") as f:
                            json.dump(usage_state(turn["usage"], marker["t"]), f)
                        marker["usage"] = reset_labels(turn["usage"], marker["t"])
                    if turn["kind"] == "wakeup" or turn.get("record_main"):
                        marker["main_head"] = main_head(cwd)
                    proc.stdin.write(json.dumps(user_message(marker["text"])) + "\n")
                    proc.stdin.flush()
                    record(json.dumps(marker))
                    events.append(marker)
                    sent += 1
                    last_event = time.monotonic()
                    continue
                try:
                    line = lines.get(timeout=1)
                except queue.Empty:
                    continue
                if line is None:
                    break
                last_event = time.monotonic()
                take(line)
        except BaseException:
            proc.kill()
            proc.wait()
            raise
        proc.stdin.close()
        try:
            proc.wait(timeout=EXIT_WAIT)
        except subprocess.TimeoutExpired:
            proc.kill()
            killed_after_finish = not timed_out
            proc.wait()
        while True:
            try:
                line = lines.get(timeout=1)
            except queue.Empty:
                break
            if line is None:
                break
            take(line)
    return (
        exit_status(proc.returncode, events, timed_out, killed_after_finish, ended),
        proc.returncode,
    )


def main(argv):
    args = argv[1:]
    model = None
    if "--model" in args:
        k = args.index("--model")
        if k + 1 >= len(args):
            print(USAGE, file=sys.stderr)
            return 2
        model = args[k + 1]
        del args[k : k + 2]
    if len(args) != 2:
        print(USAGE, file=sys.stderr)
        return 2
    name, out_dir = args
    with open(os.path.join(HERE, "evals.json"), encoding="utf-8") as f:
        try:
            scenario = load_scenario(f.read(), name)
        except KeyError:
            print(f"unknown eval {name!r}", file=sys.stderr)
            return 2
    with open(os.path.join(HERE, "..", "SKILL.md"), encoding="utf-8") as f:
        skill_text = f.read()
    problem = check_turn_specs(scenario["turns"], int(time.time()))
    if problem:
        print(problem, file=sys.stderr)
        return 2
    try:
        bjornstack_dir = bjornstack_plugin_dir(os.environ)
    except ValueError as err:
        print(err, file=sys.stderr)
        return 2
    os.makedirs(out_dir)
    work = prepare_workspace(os.path.join(HERE, "files", scenario["fixture"]), out_dir)
    command = build_command(
        model or scenario["model"],
        PLUGIN_DIR,
        bjornstack_dir,
        os.path.abspath(os.path.join(HERE, "..")),
        skill_text,
        allowed_tools(bjornstack_dir, work),
    )
    usage_path = os.path.join(out_dir, USAGE_FILE_NAME)
    with open(usage_path, "w", encoding="utf-8") as f:
        json.dump(fake_usage(int(time.time())), f)
    status, returncode = run_session(
        command,
        work,
        scenario["turns"],
        os.path.join(out_dir, "transcript.jsonl"),
        run_env(os.environ, usage_path),
        usage_path,
        scenario["end_at_last_result"],
    )
    print(
        f"exit {status}: {EXIT_REASONS[status]} (claude returncode {returncode})",
        file=sys.stderr,
    )
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv))
