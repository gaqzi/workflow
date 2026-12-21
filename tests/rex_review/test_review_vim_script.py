"""review.vim under real vim and real nvim, headless.

The script is driven the way a person drives it: keys are fed to the editor
with `-s`, so `:wq` goes through the command line (where the abbreviations
live) and `ZZ` through normal mode. The helper the script calls is a stub
that records its arguments; the script must reach it only as REVIEW_PYTHON
REVIEW_HELPER. Layout is read by a probe sourced after review.vim: a
zero-length timer fires once the editor is idle, so mode() is the mode a
person would find it in.

Each editor is started without the user's vimrc and plugins
(-N -u NONE -i NONE -n) so the result does not depend on the machine. nvim
logs to a temp dir through NVIM_LOG_FILE, so no .nvimlog lands in the repo.
Both editors are run when installed; nvim cases skip when it is not.
"""

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, replace

import pytest

from rex_review.scripts import VIM_SCRIPT_PATH

pytestmark = pytest.mark.slow

ITEM = "/review-item"
THREAD = "wf-X: Rex review"
BLOCKED = (
    "\x1b]7501;state=blocked:kind=question:app=rex-review:id=review:"
    "msg=d2YtWDogUmV4IHJldmlldw==\x1b\\"
)
CLEAR = "\x1b]7501;state=clear:id=review\x1b\\"

EDITORS = [
    pytest.param("vim", id="vim"),
    pytest.param(
        "nvim",
        id="nvim",
        marks=pytest.mark.skipif(
            shutil.which("nvim") is None, reason="nvim is not installed"
        ),
    ),
]

PROBE = """\
function! Probe(timer)
  let l:top = 1
  let l:notes = winnr('$')
  call writefile([json_encode({
        \\ 'windows': winnr('$'),
        \\ 'current_window': winnr(),
        \\ 'top_file': fnamemodify(bufname(winbufnr(l:top)), ':t'),
        \\ 'top_readonly': getwinvar(l:top, '&readonly'),
        \\ 'top_modifiable': getwinvar(l:top, '&modifiable'),
        \\ 'top_topline': getwininfo(win_getid(l:top))[0].topline,
        \\ 'top_height': winheight(l:top),
        \\ 'notes_height': winheight(l:notes),
        \\ 'notes_winfixheight': getwinvar(l:notes, '&winfixheight'),
        \\ 'notes_first_line': getbufline(winbufnr(l:notes), 1)[0],
        \\ 'cursor_line': line('.'),
        \\ 'cursor_col': col('.'),
        \\ 'notes_lines': getbufline(winbufnr(l:notes), 1, '$'),
        \\ 'mode': mode(),
        \\ })], $PROBE_OUT)
  qa!
endfunction
call timer_start(0, 'Probe')
"""


@dataclass(frozen=True)
class Layout:
    windows: int
    current_window: int
    top_file: str
    top_readonly: bool
    top_modifiable: bool
    top_topline: int
    top_height: int
    notes_height: int
    notes_winfixheight: bool
    notes_first_line: str
    cursor_line: int
    cursor_col: int
    notes_lines: list
    mode: str


def layout(**overrides):
    clean = Layout(
        windows=2,
        current_window=2,
        top_file="plan.md",
        top_readonly=True,
        top_modifiable=False,
        top_topline=1,
        top_height=11,
        notes_height=10,
        notes_winfixheight=True,
        notes_first_line=f"# {THREAD}",
        cursor_line=2,
        cursor_col=1,
        notes_lines=[f"# {THREAD}", ""],
        mode="n",
    )
    return replace(clean, **overrides)


@dataclass(frozen=True)
class Ending:
    calls: list
    stayed_open: bool


def ending(**overrides):
    clean = Ending(calls=[mark_call(), unmark_call()], stayed_open=False)
    return replace(clean, **overrides)


def mark_call():
    return f"mark {ITEM}"


def unmark_call():
    return f"unmark {ITEM}"


def ended(outcome):
    return [mark_call(), unmark_call(), end_call(outcome)]


def end_call(outcome):
    return f"end {ITEM} {outcome}"


@pytest.fixture
def workdir(tmp_path):
    (tmp_path / "plan.md").write_text(
        "".join(f"plan line {n}\n" for n in range(1, 201))
    )
    stub = tmp_path / "helper-stub"
    stub.write_text(
        '#!/bin/sh\necho "$@" >> "$STUB_LOG"\n'
        'case "$1" in\n'
        "  mark) printf '%s' \"$STUB_MARK\"; exit ${STUB_MARK_EXIT:-0};;\n"
        "  unmark) printf '\\033]7501;state=clear:id=review\\033\\\\'; exit 0;;\n"
        "esac\n"
        '[ "$1" = show ] || exit 0\n'
        '[ -n "$STUB_MESSAGE" ] && echo "$STUB_MESSAGE"\n'
        "exit ${STUB_EXIT:-0}\n"
    )
    # Not executable: review.vim must run it as REVIEW_PYTHON REVIEW_HELPER, so a
    # call through its shebang fails every test here.
    stub.chmod(0o644)
    (tmp_path / "probe.vim").write_text(PROBE)
    return tmp_path


def run_editor(
    editor, workdir, extra_args, keys="", thread=THREAD, stub_env=None, seed=""
):
    (workdir / "keys").write_text(keys)
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(workdir),
        "TERM": "xterm",
        "NVIM_LOG_FILE": str(workdir / "nvim.log"),
        "REVIEW_PYTHON": "/bin/sh",
        "REVIEW_HELPER": str(workdir / "helper-stub"),
        "REVIEW_ITEM": ITEM,
        "REVIEW_FILE": str(workdir / "plan.md"),
        "REVIEW_NOTES": str(workdir / "notes.md"),
        "REVIEW_THREAD": thread,
        "REVIEW_SEED": seed,
        "STUB_LOG": str(workdir / "calls.log"),
        "PROBE_OUT": str(workdir / "probe.json"),
        **(stub_env or {}),
    }
    common = {
        "vim": ["vim", "-N", "-u", "NONE", "-i", "NONE", "-n", "--not-a-term"],
        "nvim": ["nvim", "--headless", "-u", "NONE", "-i", "NONE", "-n"],
    }[editor]
    return subprocess.run(
        [
            *common,
            "-s",
            str(workdir / "keys"),
            "-S",
            str(VIM_SCRIPT_PATH),
            *extra_args,
            "--",
            str(workdir / "plan.md"),
        ],
        check=False,
        env=env,
        cwd=workdir,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=15,
    )


@dataclass(frozen=True)
class Written:
    sequences: list


def written(**overrides):
    clean = Written(sequences=[])
    return replace(clean, **overrides)


def observe_written(editor, workdir, keys=":qa!\r", stub_env=None):
    """What the editor wrote raw to its terminal: vim to stdout, nvim to stderr."""
    done = run_editor(editor, workdir, [], keys=keys, stub_env=stub_env)
    text = (done.stdout + done.stderr).decode("utf-8", errors="replace")
    return Written(sequences=re.findall(r"\x1b\]7501;.*?\x1b\\", text))


def observe_layout(editor, workdir, thread=THREAD, keys="", seed=""):
    run_editor(
        editor,
        workdir,
        [],
        keys=f"{keys}:source {workdir / 'probe.vim'}\r",
        thread=thread,
        seed=seed,
    )
    seen = json.loads((workdir / "probe.json").read_text())
    return Layout(
        **{
            **seen,
            "top_readonly": bool(seen["top_readonly"]),
            "top_modifiable": bool(seen["top_modifiable"]),
            "notes_winfixheight": bool(seen["notes_winfixheight"]),
        }
    )


def observe_ending(editor, workdir, keys, stub_env=None):
    marker = workdir / "still-open"
    run_editor(
        editor,
        workdir,
        [],
        keys=keys.replace("MARKER", str(marker)),
        stub_env=stub_env,
    )
    log = workdir / "calls.log"
    return Ending(
        calls=log.read_text().splitlines() if log.exists() else [],
        stayed_open=marker.exists(),
    )


@dataclass(frozen=True)
class Jump:
    calls: list
    stayed_open: bool
    notes: list
    messages: list


def jump(**overrides):
    clean = Jump(
        calls=[mark_call(), f"show {ITEM}", unmark_call(), end_call("discarded")],
        stayed_open=True,
        notes=[f"# {THREAD}", "T1: cut step 3"],
        messages=[],
    )
    return replace(clean, **overrides)


TYPE_NOTES_THEN_JUMP = "iT1: cut step 3\x1bgc\x1b"


def observe_jump(editor, workdir, stub_env=None):
    """Type notes, press gc, then report what the helper saw and what vim kept.

    The marker proves vim read on after gc; the final :qa! only ends the run,
    which is why the discarded end call is in the clean Jump.
    """
    marker = workdir / "still-open"
    notes = workdir / "notes-seen"
    messages = workdir / "messages-seen"
    keys = (
        f"{TYPE_NOTES_THEN_JUMP}"
        f':call writefile(["open"], "{marker}")\r'
        f':call writefile(getbufline(bufnr("%"), 1, "$"), "{notes}")\r'
        f":redir! > {messages}\r:silent messages\r:redir END\r"
        ":qa!\r"
    )
    run_editor(editor, workdir, [], keys=keys, stub_env=stub_env)
    log = workdir / "calls.log"
    return Jump(
        calls=log.read_text().splitlines() if log.exists() else [],
        stayed_open=marker.exists(),
        notes=notes.read_text().splitlines() if notes.exists() else [],
        messages=[
            line
            for line in messages.read_text().splitlines()
            if line.startswith("review:")
        ]
        if messages.exists()
        else [],
    )


@pytest.mark.parametrize("editor", EDITORS)
def test_gc_in_the_notes_window_shows_the_pane_through_the_helper_and_keeps_the_notes(
    editor, workdir
):
    got = observe_jump(editor, workdir)

    assert got == jump()


@pytest.mark.parametrize("editor", EDITORS)
def test_gc_shows_what_the_helper_printed_when_it_fails(editor, workdir):
    stub_env = {"STUB_EXIT": "1", "STUB_MESSAGE": "review: pane P is gone"}

    got = observe_jump(editor, workdir, stub_env)

    assert got == jump(messages=["review: pane P is gone"])


@pytest.mark.parametrize("editor", EDITORS)
def test_gc_is_mapped_in_the_notes_window_only(editor, workdir):
    out = workdir / "maps.json"
    keys = (
        ":call win_execute(win_getid(1), "
        '\'let g:top = get(maparg("gc", "n", 0, 1), "buffer", 0)\')\r'
        ":call writefile([json_encode({"
        "'notes': get(maparg('gc', 'n', 0, 1), 'buffer', 0), "
        f"'top': g:top}})], '{out}')\r"
        ":qa!\r"
    )

    run_editor(editor, workdir, [], keys=keys)

    assert json.loads(out.read_text()) == {"notes": 1, "top": 0}


@pytest.mark.parametrize("editor", EDITORS)
def test_the_review_opens_the_file_above_and_a_headed_notes_window_below(
    editor, workdir
):
    got = observe_layout(editor, workdir)

    assert got == layout()


@pytest.mark.parametrize("editor", EDITORS)
def test_the_notes_header_is_the_thread_text(editor, workdir):
    got = observe_layout(editor, workdir, thread="wf-B: next")

    assert got == layout(
        notes_first_line="# wf-B: next", notes_lines=["# wf-B: next", ""]
    )


@pytest.mark.parametrize("editor", EDITORS)
def test_seeded_reply_lines_follow_the_header_and_the_cursor_ends_the_first(
    editor, workdir
):
    got = observe_layout(editor, workdir, seed="t16: t11: t12:")

    assert got == layout(
        cursor_line=3,
        cursor_col=4,
        notes_lines=[f"# {THREAD}", "", "t16:", "", "t11:", "", "t12:", ""],
    )


@pytest.mark.parametrize("editor", EDITORS)
def test_no_seed_leaves_the_cursor_on_line_two(editor, workdir):
    got = observe_layout(editor, workdir, seed="")

    assert got == layout(cursor_line=2, cursor_col=1)


CTRL_D, CTRL_U, CTRL_E, CTRL_Y = "\x04", "\x15", "\x05", "\x19"

SCROLLS_AND_RESIZES = [
    pytest.param(
        CTRL_D, {"top_topline": 6}, id="Ctrl-D scrolls the top half its height"
    ),
    pytest.param(
        CTRL_D * 2 + CTRL_U,
        {"top_topline": 6},
        id="Ctrl-U scrolls the top up half its height",
    ),
    pytest.param(CTRL_D + CTRL_U * 2, {}, id="Ctrl-U at line 1 stays at line 1"),
    pytest.param(CTRL_E, {"top_topline": 2}, id="Ctrl-E scrolls the top down 1 line"),
    pytest.param(
        CTRL_E * 3 + CTRL_Y,
        {"top_topline": 3},
        id="Ctrl-Y scrolls the top up 1 line",
    ),
    pytest.param(CTRL_E + CTRL_Y * 2, {}, id="Ctrl-Y at line 1 stays at line 1"),
    pytest.param(
        "+", {"top_height": 8, "notes_height": 13}, id="plus shrinks the top by 3 rows"
    ),
    pytest.param(
        "+++",
        {"top_height": 3, "notes_height": 18},
        id="plus does not shrink the top below 3 rows",
    ),
    pytest.param(
        "-",
        {"top_height": 14, "notes_height": 7},
        id="minus shrinks the notes by 3 rows",
    ),
    pytest.param(
        "---",
        {"top_height": 18, "notes_height": 3},
        id="minus does not shrink the notes below 3 rows",
    ),
    pytest.param(
        "+-", {}, id="plus then minus returns both windows to where they were"
    ),
    pytest.param(
        "+:set lines=30\r",
        {"top_height": 14, "notes_height": 13},
        id="terminal growing by 6 rows after plus gives all 6 to the top, "
        "since top is 30 - 13 notes - 1 cmdline - 2 status rows = 14",
    ),
    pytest.param(
        "+" + CTRL_D,
        {"top_height": 8, "notes_height": 13, "top_topline": 5},
        id="Ctrl-D after plus scrolls the top half its new height of 8",
    ),
]


@pytest.mark.parametrize("editor", EDITORS)
@pytest.mark.parametrize(("keys", "changed"), SCROLLS_AND_RESIZES)
def test_scroll_and_resize_keys_in_the_notes_window_act_on_the_top_window(
    editor, workdir, keys, changed
):
    got = observe_layout(editor, workdir, keys=keys)

    assert got == layout(**changed)


QUITS = [
    pytest.param(":wq\r", "saved", id="wq submits"),
    pytest.param(":x\r", "saved", id="x submits"),
    pytest.param("ZZ", "saved", id="ZZ submits"),
    pytest.param(":w\r:q\r", "saved", id="w then q submits"),
    pytest.param(":q!\r", "discarded", id="q bang discards"),
    pytest.param("ZQ", "discarded", id="ZQ discards"),
    pytest.param(":qa!\r", "discarded", id="qa bang discards"),
    pytest.param(":w\r:q!\r", "discarded", id="w then q bang discards"),
    pytest.param(":w\rZQ", "discarded", id="w then ZQ discards"),
    pytest.param(
        "\x17k:q!\r",
        "discarded",
        id="q bang typed in the top window quits the whole vim",
    ),
    pytest.param(
        "\x17k:wq\r", "saved", id="wq typed in the top window quits the whole vim"
    ),
    pytest.param(
        "u:q\r",
        "discarded",
        id="undo then plain q with notes never written discards",
    ),
    pytest.param(
        ":call setline(2,'T1')\ruu:q\r",
        "discarded",
        id="setline then undo twice then plain q discards",
    ),
]


@pytest.mark.parametrize("editor", EDITORS)
@pytest.mark.parametrize(("keys", "outcome"), QUITS)
def test_a_quit_calls_the_helper_once_with_what_became_of_the_notes(
    editor, workdir, keys, outcome
):
    got = observe_ending(editor, workdir, keys)

    assert got == ending(calls=ended(outcome))


@pytest.mark.parametrize("editor", EDITORS)
def test_a_plain_q_on_unsaved_notes_is_refused_and_vim_stays_open(editor, workdir):
    # the marker proves the editor read on after :q; the final :qa! only ends
    # the run, which is why exactly one discarded call is expected
    keys = ':q\r:call writefile(["open"], "MARKER")\r:qa!\r'

    got = observe_ending(editor, workdir, keys)

    assert got == ending(calls=ended("discarded"), stayed_open=True)


def test_the_vim_script_never_names_rex():
    words = re.findall(r"\brex\b", VIM_SCRIPT_PATH.read_text(), flags=re.IGNORECASE)

    assert words == []


MARKED = {"STUB_MARK": BLOCKED}


@pytest.mark.parametrize("editor", EDITORS)
def test_a_review_the_helper_marks_writes_the_marker_once_at_open_and_the_clear_at_quit(
    editor, workdir
):
    got = observe_written(editor, workdir, stub_env=MARKED)

    assert got == written(sequences=[BLOCKED, CLEAR])


@pytest.mark.parametrize("editor", EDITORS)
def test_a_review_the_helper_does_not_mark_still_writes_the_clear_at_quit(
    editor, workdir
):
    got = observe_written(editor, workdir)

    assert got == written(sequences=[CLEAR])


@pytest.mark.parametrize("editor", EDITORS)
def test_quitting_a_marked_review_unmarks_before_it_ends(editor, workdir):
    got = observe_ending(editor, workdir, ":wq\r", stub_env=MARKED)

    assert got == ending(calls=ended("saved"))


@pytest.mark.parametrize("editor", EDITORS)
def test_a_failing_mark_writes_the_clear_at_quit_and_no_marker(editor, workdir):
    got = observe_written(editor, workdir, stub_env={**MARKED, "STUB_MARK_EXIT": "1"})

    assert got == written(sequences=[CLEAR])


@pytest.mark.parametrize("editor", EDITORS)
def test_a_failing_mark_does_not_stop_the_review_and_the_quit_still_unmarks_then_ends(
    editor, workdir
):
    got = observe_ending(
        editor, workdir, ":wq\r", stub_env={**MARKED, "STUB_MARK_EXIT": "1"}
    )

    assert got == ending(calls=ended("saved"))
