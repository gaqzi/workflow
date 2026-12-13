"""Agent-loaded text never points at DESIGN.md.

DESIGN.md is for maintainers; an agent that loads a pointer to it pays
tokens for text that changes no action. Black-box: the helper reads the
tree the way an agent would load it, and the first test runs it on the
real repo.
"""

from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent

AGENT_LOADED = (
    "workflow/skills/*/SKILL.md",
    "workflow/skills/*/references/*",
    "workflow/agents/*.md",
)

# The one exemption: feedback's SKILL.md suggests DESIGN.md as a place
# to record items, on exactly this line. Not a file, directory or pattern.
SUGGESTION = "- DESIGN.md at the project root, the other common option."
EXEMPT = ("workflow/skills/feedback/SKILL.md", SUGGESTION)


def design_pointers(root):
    hits = []
    for pattern in AGENT_LOADED:
        for path in sorted(Path(root).glob(pattern)):
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            lines = path.read_text(encoding="utf-8").splitlines()
            hits += [
                f"{rel}:{n}"
                for n, line in enumerate(lines, 1)
                if "DESIGN.md" in line and (rel, line) != EXEMPT
            ]
    return hits


def test_no_agent_loaded_file_points_at_design_md():
    assert design_pointers(REPO) == []


def test_every_agent_loaded_kind_reports_each_hit_as_file_and_line(tmp_path):
    files = {
        "workflow/skills/demo/SKILL.md": "# Demo\n\nSee DESIGN.md for why.\nclean\nDESIGN.md again\n",
        "workflow/skills/demo/references/notes.md": "clean\nsee DESIGN.md\n",
        "workflow/agents/helper.md": "DESIGN.md first\nclean\n",
        "workflow/skills/demo/DESIGN.md": "DESIGN.md is not agent-loaded\n",
    }
    for path, text in files.items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(text)

    assert design_pointers(tmp_path) == [
        "workflow/skills/demo/SKILL.md:3",
        "workflow/skills/demo/SKILL.md:5",
        "workflow/skills/demo/references/notes.md:2",
        "workflow/agents/helper.md:1",
    ]


def pointers_in(tmp_path, path, line):
    (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / path).write_text(line + "\n")
    return design_pointers(tmp_path)


def test_a_feedback_skill_md_without_design_md_has_no_pointers(tmp_path):
    assert (
        pointers_in(tmp_path, "workflow/skills/feedback/SKILL.md", "Nothing to see.")
        == []
    )


@pytest.mark.parametrize(
    "name, line, expected",
    [
        ("the suggestion line", SUGGESTION, []),
        (
            "the line without its tail",
            "- DESIGN.md at the project root.",
            ["workflow/skills/feedback/SKILL.md:1"],
        ),
        (
            "another mention",
            "See DESIGN.md for why.",
            ["workflow/skills/feedback/SKILL.md:1"],
        ),
        (
            "the line with a trailing space",
            SUGGESTION + " ",
            ["workflow/skills/feedback/SKILL.md:1"],
        ),
    ],
)
def test_only_the_suggestion_line_in_feedbacks_skill_md_is_exempt(
    tmp_path, name, line, expected
):
    assert pointers_in(tmp_path, "workflow/skills/feedback/SKILL.md", line) == expected


@pytest.mark.parametrize(
    "path",
    [
        "workflow/skills/majordomo/SKILL.md",
        "workflow/skills/feedback/references/x.md",
    ],
)
def test_the_suggestion_line_outside_feedbacks_skill_md_is_a_pointer(tmp_path, path):
    assert pointers_in(tmp_path, path, SUGGESTION) == [f"{path}:1"]
