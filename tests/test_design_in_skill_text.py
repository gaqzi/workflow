"""Agent-loaded text never points at DESIGN.md.

DESIGN.md is for maintainers; an agent that loads a pointer to it pays
tokens for text that changes no action. Black-box: the helper reads the
tree the way an agent would load it, and the first test runs it on the
real repo.
"""

from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

AGENT_LOADED = (
    "workflow/skills/*/SKILL.md",
    "workflow/skills/*/references/*",
    "workflow/agents/*.md",
)


def design_pointers(root):
    hits = []
    for pattern in AGENT_LOADED:
        for path in sorted(Path(root).glob(pattern)):
            if not path.is_file():
                continue
            lines = path.read_text(encoding="utf-8").splitlines()
            hits += [
                f"{path.relative_to(root)}:{n}"
                for n, line in enumerate(lines, 1)
                if "DESIGN.md" in line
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
