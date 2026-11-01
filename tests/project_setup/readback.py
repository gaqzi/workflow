"""What a test reads back from a repo around an installer run."""
import os
import stat
from dataclasses import dataclass, replace

from project_setup import a

OPEN_MARKER = "<!-- workflow:project-setup -->"
CLOSE_MARKER = "<!-- /workflow:project-setup -->"
BEADS_BEGIN = "<!-- BEGIN BEADS INTEGRATION"
BEADS_END = "<!-- END BEADS INTEGRATION -->"
HOOK_TEXT = "bd prime --hook-json"


def text_of(path):
    """The file's text, None when it is not a regular file (absent, a directory, a FIFO)."""
    return path.read_text() if path.is_file() else None


def mode_of(path):
    return stat.filemode(os.stat(path).st_mode)


def lines_equal(text, line):
    return (text or "").splitlines().count(line)


def lines_holding(text, needle):
    return sum(1 for line in (text or "").splitlines() if needle in line)


def block_between_markers(text):
    """The lines between the install's marker lines, markers left out."""
    lines = (text or "").splitlines(keepends=True)
    if OPEN_MARKER + "\n" not in lines:
        return ""
    after_open = lines[lines.index(OPEN_MARKER + "\n") + 1:]
    return "".join(after_open[:after_open.index(CLOSE_MARKER + "\n")])


def beads_section(text):
    """bd init's section of CLAUDE.md, marker lines included; empty when there is none."""
    lines = (text or "").splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines) if line.startswith(BEADS_BEGIN)]
    ends = [i for i, line in enumerate(lines) if line == BEADS_END + "\n"]
    return "".join(lines[starts[0]:ends[0] + 1]) if starts and ends else ""


def temp_files(root):
    return len(list(root.glob(".CLAUDE.md.*")))


@dataclass(frozen=True)
class SettingsState:
    """kind is "file", "fifo" or "absent"; text is the file's text, None unless kind is "file"."""
    kind: str
    text: object


def settings_state(root):
    path = root / ".claude" / "settings.json"
    if path.is_fifo():
        return SettingsState("fifo", None)
    if path.is_file():
        return SettingsState("file", path.read_text())
    return SettingsState("absent", None)


@dataclass(frozen=True)
class WrittenState:
    """Everything an install may write; text is None, and a flag False, where nothing is."""
    script_context: bool
    areas_file: bool
    stamp_file: bool
    prime_md: object
    claude_md: object


def written_state(root):
    return WrittenState(
        script_context=(root / "script" / "context").exists(),
        areas_file=(root / ".beads" / "workflow-project-areas.json").exists(),
        stamp_file=(root / ".beads" / "workflow-project-setup.json").exists(),
        prime_md=text_of(root / ".beads" / "PRIME.md"),
        claude_md=text_of(root / "CLAUDE.md"),
    )


def nothing_written(**overrides):
    """A fresh bd init repo after an install that wrote nothing."""
    return replace(
        WrittenState(
            script_context=False,
            areas_file=False,
            stamp_file=False,
            prime_md=None,
            claude_md=a.bd_init_claude_md(),
        ),
        **overrides,
    )
