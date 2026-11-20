"""review.vim under real vim and real nvim, headless.

The script is driven the way a person drives it: keys are fed to the editor
with `-s`, so `:wq` goes through the command line (where the abbreviations
live) and `ZZ` through normal mode. The helper the script calls is a stub
that records its arguments; the script must reach it only through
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
        \\ 'notes_height': winheight(l:notes),
        \\ 'notes_winfixheight': getwinvar(l:notes, '&winfixheight'),
        \\ 'notes_first_line': getbufline(winbufnr(l:notes), 1)[0],
        \\ 'cursor_line': line('.'),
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
    notes_height: int
    notes_winfixheight: bool
    notes_first_line: str
    cursor_line: int
    mode: str


def layout(**overrides):
    clean = Layout(
        windows=2,
        current_window=2,
        top_file="plan.md",
        top_readonly=True,
        top_modifiable=False,
        notes_height=10,
        notes_winfixheight=True,
        notes_first_line=f"# {THREAD}",
        cursor_line=2,
        mode="n",
    )
    return replace(clean, **overrides)


@dataclass(frozen=True)
class Ending:
    calls: list
    stayed_open: bool


def ending(**overrides):
    clean = Ending(calls=[], stayed_open=False)
    return replace(clean, **overrides)


def end_call(outcome):
    return f"end {ITEM} {outcome}"


@pytest.fixture
def workdir(tmp_path):
    (tmp_path / "plan.md").write_text("the plan\n")
    stub = tmp_path / "helper-stub"
    stub.write_text('#!/bin/sh\necho "$@" >> "$STUB_LOG"\n')
    stub.chmod(0o755)
    (tmp_path / "probe.vim").write_text(PROBE)
    return tmp_path


def run_editor(editor, workdir, extra_args, keys="", thread=THREAD):
    (workdir / "keys").write_text(keys)
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(workdir),
        "TERM": "xterm",
        "NVIM_LOG_FILE": str(workdir / "nvim.log"),
        "REVIEW_HELPER": str(workdir / "helper-stub"),
        "REVIEW_ITEM": ITEM,
        "REVIEW_FILE": str(workdir / "plan.md"),
        "REVIEW_NOTES": str(workdir / "notes.md"),
        "REVIEW_THREAD": thread,
        "STUB_LOG": str(workdir / "calls.log"),
        "PROBE_OUT": str(workdir / "probe.json"),
    }
    common = {
        "vim": ["vim", "-N", "-u", "NONE", "-i", "NONE", "-n", "--not-a-term"],
        "nvim": ["nvim", "--headless", "-u", "NONE", "-i", "NONE", "-n"],
    }[editor]
    subprocess.run(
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


def observe_layout(editor, workdir, thread=THREAD):
    run_editor(
        editor, workdir, ["-c", f"source {workdir / 'probe.vim'}"], thread=thread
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


def observe_ending(editor, workdir, keys):
    marker = workdir / "still-open"
    run_editor(editor, workdir, [], keys=keys.replace("MARKER", str(marker)))
    log = workdir / "calls.log"
    return Ending(
        calls=log.read_text().splitlines() if log.exists() else [],
        stayed_open=marker.exists(),
    )


@pytest.mark.parametrize("editor", EDITORS)
def test_the_review_opens_the_file_above_and_a_headed_notes_window_below(
    editor, workdir
):
    got = observe_layout(editor, workdir)

    assert got == layout()


@pytest.mark.parametrize("editor", EDITORS)
def test_the_notes_header_is_the_thread_text(editor, workdir):
    got = observe_layout(editor, workdir, thread="wf-B: next")

    assert got == layout(notes_first_line="# wf-B: next")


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

    assert got == ending(calls=[end_call(outcome)])


@pytest.mark.parametrize("editor", EDITORS)
def test_a_plain_q_on_unsaved_notes_is_refused_and_vim_stays_open(editor, workdir):
    # the marker proves the editor read on after :q; the final :qa! only ends
    # the run, which is why exactly one discarded call is expected
    keys = ':q\r:call writefile(["open"], "MARKER")\r:qa!\r'

    got = observe_ending(editor, workdir, keys)

    assert got == ending(calls=[end_call("discarded")], stayed_open=True)


def test_the_vim_script_never_names_rex():
    words = re.findall(r"\brex\b", VIM_SCRIPT_PATH.read_text(), flags=re.IGNORECASE)

    assert words == []
