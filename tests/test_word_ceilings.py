"""Agent-loaded text stays under a per-file word ceiling.

Every word of a skill or agent file is paid for in tokens each time an
agent loads it, so growth needs a reason. Each matching file has a
ceiling equal to its size when the ceiling was set. A file over its
ceiling, a file with no entry, and an entry for a missing file all fail;
cutting to fit comes first, over several passes, merging new text with
what it repeats; ask the human to raise a ceiling only when those passes
failed.
Black-box: the helper reads the tree the way an agent would load it, and
the first test runs it on the real repo.
"""

from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

AGENT_LOADED = (
    "workflow/skills/*/SKILL.md",
    "workflow/skills/*/references/*",
    "workflow/agents/*.md",
)

CEILINGS = {
    "workflow/agents/scout.md": 238,
    "workflow/agents/worker.md": 1116,
    "workflow/skills/beads-workflow/SKILL.md": 2374,
    "workflow/skills/commit-style/SKILL.md": 1460,
    "workflow/skills/feedback/SKILL.md": 5409,
    "workflow/skills/feedback/references/covered.md": 369,
    "workflow/skills/feedback/references/pruning.md": 377,
    "workflow/skills/hear-me-out/SKILL.md": 1081,
    "workflow/skills/majordomo/SKILL.md": 8000,
    "workflow/skills/majordomo/references/agent-pushback.md": 303,
    "workflow/skills/majordomo/references/change-map.md": 100,
    "workflow/skills/majordomo/references/dispatch-contract.md": 1229,
    "workflow/skills/majordomo/references/dispatch-session.md": 1260,
    "workflow/skills/majordomo/references/dispatcher.md": 5122,
    "workflow/skills/majordomo/references/example.md": 380,
    "workflow/skills/majordomo/references/findings-and-handoff.md": 485,
    "workflow/skills/majordomo/references/landing.md": 932,
    "workflow/skills/majordomo/references/readiness-brief.md": 366,
    "workflow/skills/majordomo/references/ruling-beads.md": 323,
    "workflow/skills/project-setup/SKILL.md": 2030,
    "workflow/skills/***REMOVED***/SKILL.md": 1092,
    "workflow/skills/***REMOVED***/references/title-guidelines.md": 290,
    "workflow/skills/***REMOVED***/references/voice-guide.md": 1021,
    "workflow/skills/rex-review/SKILL.md": 684,
    "workflow/skills/test-design/SKILL.md": 2520,
    "workflow/skills/test-design/references/review.md": 292,
}


def word_ceiling_failures(root, ceilings):
    root = Path(root)
    failures = []
    seen = set()
    for pattern in AGENT_LOADED:
        for path in sorted(root.glob(pattern)):
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            seen.add(rel)
            if rel not in ceilings:
                failures.append(
                    f"{rel}: no word ceiling; add an entry in the test file (human approves)"
                )
                continue
            words = len(path.read_text(encoding="utf-8").split())
            if words > ceilings[rel]:
                failures.append(
                    f"{rel}: {words} words, ceiling {ceilings[rel]}; "
                    "cut to fit first, merging new text with what it "
                    "repeats, over several passes; ask the human to raise "
                    f"{ceilings[rel]} in the test file only after those "
                    "passes failed"
                )
    failures += [
        f"{rel}: ceiling entry names a missing file; remove the entry in the test file (human approves)"
        for rel in sorted(set(ceilings) - seen)
    ]
    return failures


def test_no_agent_loaded_file_is_over_its_word_ceiling():
    assert word_ceiling_failures(REPO, CEILINGS) == []


def skill_with(tmp_path, text):
    path = tmp_path / "workflow/skills/demo/SKILL.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def test_a_file_over_its_ceiling_reports_words_and_ceiling(tmp_path):
    skill_with(tmp_path, "one two three four\n")

    assert word_ceiling_failures(tmp_path, {"workflow/skills/demo/SKILL.md": 3}) == [
        (
            "workflow/skills/demo/SKILL.md: 4 words, ceiling 3; "
            "cut to fit first, merging new text with what it repeats, "
            "over several passes; ask the human to raise 3 in the "
            "test file only after those passes failed"
        )
    ]


def test_a_file_exactly_at_its_ceiling_passes(tmp_path):
    skill_with(tmp_path, "---\nname: demo\n---\none two\n")

    assert word_ceiling_failures(tmp_path, {"workflow/skills/demo/SKILL.md": 6}) == []


def test_a_files_frontmatter_is_counted_in_its_words(tmp_path):
    skill_with(tmp_path, "---\nname: demo\n---\none two\n")

    assert word_ceiling_failures(tmp_path, {"workflow/skills/demo/SKILL.md": 5}) == [
        (
            "workflow/skills/demo/SKILL.md: 6 words, ceiling 5; "
            "cut to fit first, merging new text with what it repeats, "
            "over several passes; ask the human to raise 5 in the "
            "test file only after those passes failed"
        )
    ]


def test_a_file_with_no_entry_is_reported(tmp_path):
    skill_with(tmp_path, "one\n")

    assert word_ceiling_failures(tmp_path, {}) == [
        (
            "workflow/skills/demo/SKILL.md: no word ceiling; "
            "add an entry in the test file (human approves)"
        )
    ]


def test_an_entry_for_a_missing_file_is_reported(tmp_path):
    assert word_ceiling_failures(tmp_path, {"workflow/agents/gone.md": 10}) == [
        (
            "workflow/agents/gone.md: ceiling entry names a missing file; "
            "remove the entry in the test file (human approves)"
        )
    ]
