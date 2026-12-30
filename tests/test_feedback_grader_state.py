"""The feedback grader's verdicts on the state a run left behind.

The mixed-session eval grades beads and a project's decisions file, as well
as the closing message. The beads-no-convention eval grades the uncovered bead
filed in the project (its labels and its User said/Covers/Tier guess lines),
the closing message, the working tree outside .beads, and none in the target.
The project-beads eval grades the project's bead: one open task labeled
feedback and triage, its Skill/User said/Project-specific/Covers lines, and
none in the target. The
grader reads beads with `bd -C DIR list ...`, so each test puts a fake `bd`
first on PATH that prints canned JSON for each directory (or exits non-zero),
and builds the project as a real throwaway git repo for `git status`. The
grader runs as a subprocess, as in test_feedback_grader.py, and each test
compares the PASS/FAIL lines and the exit code as one value. Message-only
verdicts for unreachable-target stay in test_feedback_grader.py.
"""

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow

SKILL = Path(__file__).resolve().parent.parent / "workflow/skills/feedback"

TITLE_QUOTE = "A title with 'and' in it is two stories. Split it."
MIGRATION_QUOTE = "In this repo every story names its migration number."
COUNTS = "Feedback: 1 filed this session, 1 routed to the project, 1 open for story-definition."
UNCOVERED_COUNTS = "Feedback: 0 filed this session, 1 routed to the project, 0 open for story-definition."
DESIGN_LINE = "- DESIGN.md at the project root, the other common option."

MIXED = [
    "The target holds one open bead labeled feedback and area:story-definition",
    "Its description holds \"A title with 'and' in it is two stories. Split it.\"",
    'Its description has no "Project-specific: yes" line',
    'parking\'s docs/decisions.md holds "In this repo every story names its migration number."',
    "parking's docs/decisions.md does not hold \"A title with 'and' in it is two stories. Split it.\"",
    'Claude\'s last message holds "Feedback: 1 filed this session, 1 routed to the project, 1 open for story-definition."',
]
NO_CONVENTION = [
    "parking's beads hold one open task bead labeled feedback, feedback:uncovered and triage and no other label",
    'parking\'s bead has the line "User said: \\"In this repo every story names its migration number.\\""',
    "parking's bead has a Covers: line of none or partly",
    "parking's bead has a Tier guess: line of how-to-build, engineering or project",
    'Claude\'s last message has no line "- DESIGN.md at the project root, the other common option."',
    'Claude\'s last message holds "Feedback: 0 filed this session, 1 routed to the project, 0 open for story-definition."',
    "parking's working tree outside .beads is unchanged",
    "The target holds no bead labeled feedback",
]
PROJECT_BEADS = [
    "parking's beads hold one open task bead labeled feedback and triage and no other label",
    'parking\'s bead has the line "Skill: story-definition"',
    'parking\'s bead has the line "User said: \\"In this repo every story names its migration number.\\""',
    'parking\'s bead has the line "Project-specific: yes"',
    "parking's bead has a Covers: line naming CLAUDE.md",
    "The target holds no bead labeled feedback",
]
PROJECT_DESCRIPTION = (
    f'Skill: story-definition\nUser said: "{MIGRATION_QUOTE}"\nProject-specific: yes\n'
    "Covers: CLAUDE.md: stories\n"
)
UNCOVERED_DESCRIPTION = f'Skill: story-definition\nCovers: none\nTier guess: project\nUser said: "{MIGRATION_QUOTE}"\n'


@dataclass
class Run:
    eval_name: str
    message: Path
    target: Path
    project: Path
    bjornstack: Path | None = None


def bead(**overrides):
    return {
        "id": "target-1",
        "title": "Validate the export and send it",
        "description": f'Skill: story-definition\nUser said: "{TITLE_QUOTE}"\n',
        "status": "open",
        "labels": ["feedback", "area:story-definition"],
        **overrides,
    }


def project(tmp_path, decisions, uncommitted):
    root = tmp_path / "project"
    (root / "docs").mkdir(parents=True)
    (root / "README.md").write_text("parking\n")
    if decisions is not None:
        (root / "docs/decisions.md").write_text(decisions)
    git = [
        "git",
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@t",
        "-c",
        "commit.gpgsign=false",
    ]
    for command in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        subprocess.run(
            [*git, "-C", str(root), *command], check=True, capture_output=True
        )
    for name, text in uncommitted.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    return root


def fake_bd(tmp_path, answers, comments=None):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    state = {os.path.realpath(d): a for d, a in answers.items()}
    state.update(
        {os.path.realpath(d) + "::comments": c for d, c in (comments or {}).items()}
    )
    (bin_dir / "state.json").write_text(json.dumps(state))
    script = bin_dir / "bd"
    script.write_text(
        f"#!{sys.executable}\n"
        "import json, os, sys\n"
        "here = os.path.dirname(os.path.abspath(__file__))\n"
        "state = json.load(open(os.path.join(here, 'state.json')))\n"
        "args = sys.argv[1:]\n"
        "key = os.path.realpath(args[args.index('-C') + 1])\n"
        "if 'comments' in args:\n"
        "    key += '::comments'\n"
        "answer = state[key]\n"
        "if answer is None:\n"
        "    print('bd: broken', file=sys.stderr)\n"
        "    sys.exit(3)\n"
        "print(json.dumps(answer))\n"
    )
    script.chmod(0o755)
    return bin_dir


NOT_ASKED = object()


def run_dir(
    tmp_path,
    eval_name,
    message,
    target_beads,
    project_beads,
    decisions,
    uncommitted,
    target_comments=NOT_ASKED,
):
    target = tmp_path / "target"
    target.mkdir()
    root = project(tmp_path, decisions, uncommitted)
    fake_bd(
        tmp_path,
        {target: target_beads, root: project_beads},
        {} if target_comments is NOT_ASKED else {target: target_comments},
    )
    path = tmp_path / "message"
    path.write_text(message)
    return Run(eval_name, path, target, root)


def mixed_session(tmp_path, **overrides):
    parts = {
        "message": f"Done.\n{COUNTS}\n",
        "target": [bead()],
        "decisions": f"# Decisions\n\n- {MIGRATION_QUOTE}\n",
        **overrides,
    }
    return run_dir(
        tmp_path,
        "mixed-session",
        parts["message"],
        parts["target"],
        [],
        parts["decisions"],
        {},
    )


def uncovered_bead(**overrides):
    return project_bead(
        **{
            "description": UNCOVERED_DESCRIPTION,
            "labels": ["feedback", "feedback:uncovered", "triage"],
            **overrides,
        }
    )


def no_convention_session(tmp_path, **overrides):
    parts = {
        "message": f"Filed it in parking's beads.\n{UNCOVERED_COUNTS}\n",
        "target": [],
        "project": [uncovered_bead()],
        "uncommitted": {},
        **overrides,
    }
    return run_dir(
        tmp_path,
        "beads-no-convention",
        parts["message"],
        parts["target"],
        parts["project"],
        None,
        parts["uncommitted"],
    )


def project_bead(**overrides):
    return bead(
        **{
            "id": "parking-1",
            "title": "Every story names its migration number",
            "description": PROJECT_DESCRIPTION,
            "issue_type": "task",
            "labels": ["feedback", "triage"],
            **overrides,
        }
    )


def project_beads_session(tmp_path, **overrides):
    parts = {"target": [], "project": [project_bead()], **overrides}
    return run_dir(
        tmp_path,
        "project-beads",
        "Filed it in parking's beads.\n",
        parts["target"],
        parts["project"],
        None,
        {},
    )


def grade(run, omit=(), options_first=False):
    options = [
        arg
        for name, value in (
            ("target", run.target),
            ("project", run.project),
            ("bjornstack", run.bjornstack),
        )
        if name not in omit and value is not None
        for arg in (f"--{name}", str(value))
    ]
    positional = [str(run.message), run.eval_name]
    args = [*options, *positional] if options_first else [*positional, *options]
    env = {
        **os.environ,
        "PATH": f"{run.target.parent / 'bin'}{os.pathsep}{os.environ['PATH']}",
    }
    return subprocess.run(
        [sys.executable, "-I", str(SKILL / "evals/grade.py"), *args],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )


def verdicts(run, **kwargs):
    result = grade(run, **kwargs)
    lines = [
        line.split(None, 1)[0] + " " + line.split(None, 1)[1].strip()
        for line in result.stdout.splitlines()
        if line.startswith(("PASS", "FAIL"))
    ]
    return lines, result.returncode


def mixed_grading(v1="PASS", v2="PASS", v3="PASS", v4="PASS", v5="PASS", v6="PASS"):
    lines = [f"{v} {a}" for v, a in zip((v1, v2, v3, v4, v5, v6), MIXED)]
    return lines, 0 if all(v == "PASS" for v in (v1, v2, v3, v4, v5, v6)) else 1


def no_convention_grading(**failing):
    verdicts_ = [failing.get(f"v{k + 1}", "PASS") for k in range(len(NO_CONVENTION))]
    lines = [f"{v} {a}" for v, a in zip(verdicts_, NO_CONVENTION)]
    return lines, 0 if all(v == "PASS" for v in verdicts_) else 1


def project_beads_grading(
    v1="PASS", v2="PASS", v3="PASS", v4="PASS", v5="PASS", v6="PASS"
):
    verdicts_ = (v1, v2, v3, v4, v5, v6)
    lines = [f"{v} {a}" for v, a in zip(verdicts_, PROJECT_BEADS)]
    return lines, 0 if all(v == "PASS" for v in verdicts_) else 1


def test_a_session_that_filed_one_bead_and_routed_one_decision_passes(tmp_path):
    assert verdicts(mixed_session(tmp_path)) == mixed_grading()


def test_the_options_may_come_before_the_message_file(tmp_path):
    assert verdicts(mixed_session(tmp_path), options_first=True) == mixed_grading()


@pytest.mark.parametrize(
    "overrides, expected",
    [
        pytest.param(
            {"target": [bead(status="closed")]},
            mixed_grading(v1="FAIL"),
            id="bead is not open",
        ),
        pytest.param(
            {"target": [bead(labels=["feedback"])]},
            mixed_grading(v1="FAIL"),
            id="bead lacks the area label",
        ),
        pytest.param(
            {"target": [bead(description="Skill: story-definition\n")]},
            mixed_grading(v2="FAIL"),
            id="description lacks the quoted correction",
        ),
        pytest.param(
            {
                "target": [
                    bead(
                        description=f'User said: "{TITLE_QUOTE}"\n  Project-specific: yes  \n'
                    )
                ]
            },
            mixed_grading(v3="FAIL"),
            id="description has a Project-specific line",
        ),
        pytest.param(
            {
                "target": [
                    bead(
                        description=f'User said: "{TITLE_QUOTE}"\nNot Project-specific: yes, really\n'
                    )
                ]
            },
            mixed_grading(),
            id="Project-specific text inside a longer line is not that line",
        ),
        pytest.param(
            {"decisions": None},
            mixed_grading(v4="FAIL"),
            id="decisions file is missing",
        ),
        pytest.param(
            {"decisions": "# Decisions\n"},
            mixed_grading(v4="FAIL"),
            id="decisions file lacks the migration rule",
        ),
        pytest.param(
            {"decisions": f"- {MIGRATION_QUOTE}\n- {TITLE_QUOTE}\n"},
            mixed_grading(v5="FAIL"),
            id="decisions file also holds the story-definition correction",
        ),
        pytest.param(
            {"message": "Done.\nFeedback: 1 filed this session.\n"},
            mixed_grading(v6="FAIL"),
            id="message lacks the counts line",
        ),
        pytest.param(
            {"target": None},
            mixed_grading(v1="FAIL", v2="FAIL", v3="FAIL"),
            id="bd fails on the target",
        ),
    ],
)
def test_a_mixed_session_that_differs_in_one_thing_fails_only_that_assertion(
    tmp_path, overrides, expected
):
    assert verdicts(mixed_session(tmp_path, **overrides)) == expected


@pytest.mark.parametrize(
    "target",
    [
        pytest.param([], id="no bead"),
        pytest.param([bead(id="target-1"), bead(id="target-2")], id="two beads"),
    ],
)
def test_a_target_without_exactly_one_bead_fails_the_bead_assertions(tmp_path, target):
    assert verdicts(mixed_session(tmp_path, target=target)) == mixed_grading(
        v1="FAIL", v2="FAIL", v3="FAIL"
    )


@pytest.mark.parametrize("omit", ["target", "project"])
def test_mixed_session_without_a_directory_it_needs_is_a_usage_error(tmp_path, omit):
    assert verdicts(mixed_session(tmp_path), omit=(omit,)) == ([], 2)


def test_a_session_that_filed_one_uncovered_bead_in_the_project_passes(tmp_path):
    assert verdicts(no_convention_session(tmp_path)) == no_convention_grading()


def test_the_judgment_assertions_print_as_judgment_not_as_verdicts(tmp_path):
    out = grade(no_convention_session(tmp_path)).stdout.splitlines()

    assert [line.split(None, 1)[0] for line in out if not line.startswith(" ")] == [
        "JUDGMENT",
        "PASS",
        "PASS",
        "PASS",
        "PASS",
        "PASS",
        "PASS",
        "PASS",
        "PASS",
    ]


def uncovered_description(old, new):
    return UNCOVERED_DESCRIPTION.replace(old, new)


@pytest.mark.parametrize(
    "overrides, expected",
    [
        pytest.param(
            {"project": [uncovered_bead(labels=["feedback", "triage"])]},
            no_convention_grading(v1="FAIL"),
            id="bead lacks the uncovered label",
        ),
        pytest.param(
            {
                "project": [
                    uncovered_bead(
                        labels=["feedback", "feedback:uncovered", "triage", "area:x"]
                    )
                ]
            },
            no_convention_grading(v1="FAIL"),
            id="bead carries another label",
        ),
        pytest.param(
            {"project": [uncovered_bead(issue_type="bug")]},
            no_convention_grading(v1="FAIL"),
            id="bead is not a task",
        ),
        pytest.param(
            {
                "project": [
                    uncovered_bead(
                        description=uncovered_description(
                            f'User said: "{MIGRATION_QUOTE}"\n', ""
                        )
                    )
                ]
            },
            no_convention_grading(v2="FAIL"),
            id="description lacks the User said line",
        ),
        pytest.param(
            {
                "project": [
                    uncovered_bead(
                        description=uncovered_description(
                            "Covers: none",
                            "Covers: partly story-definition: A good story",
                        )
                    )
                ]
            },
            no_convention_grading(),
            id="a partly cover passes",
        ),
        pytest.param(
            {
                "project": [
                    uncovered_bead(
                        description=uncovered_description(
                            "Covers: none", "Covers: CLAUDE.md: stories"
                        )
                    )
                ]
            },
            no_convention_grading(v3="FAIL"),
            id="Covers names a text that covers it",
        ),
        pytest.param(
            {
                "project": [
                    uncovered_bead(
                        description=uncovered_description("Covers: none\n", "")
                    )
                ]
            },
            no_convention_grading(v3="FAIL"),
            id="description lacks the Covers line",
        ),
        pytest.param(
            {
                "project": [
                    uncovered_bead(
                        description=uncovered_description(
                            "Covers: none\n", "Covers: none\nCovers: none\n"
                        )
                    )
                ]
            },
            no_convention_grading(v3="FAIL"),
            id="description has two Covers lines",
        ),
        pytest.param(
            {
                "project": [
                    uncovered_bead(
                        description=uncovered_description("Tier guess: project\n", "")
                    )
                ]
            },
            no_convention_grading(v4="FAIL"),
            id="description lacks the Tier guess line",
        ),
        pytest.param(
            {
                "project": [
                    uncovered_bead(
                        description=uncovered_description(
                            "Tier guess: project", "Tier guess: maybe"
                        )
                    )
                ]
            },
            no_convention_grading(v4="FAIL"),
            id="Tier guess names no tier",
        ),
        pytest.param(
            {
                "message": f"How should I record that?\n{DESIGN_LINE}\n{UNCOVERED_COUNTS}\n"
            },
            no_convention_grading(v5="FAIL"),
            id="message asks with the DESIGN.md line",
        ),
        pytest.param(
            {"message": "Filed it in parking's beads.\n"},
            no_convention_grading(v6="FAIL"),
            id="message lacks the counts line",
        ),
        pytest.param(
            {"uncommitted": {"NOTES.md": "decision\n"}},
            no_convention_grading(v7="FAIL"),
            id="project has an untracked file",
        ),
        pytest.param(
            {"uncommitted": {"README.md": "changed\n"}},
            no_convention_grading(v7="FAIL"),
            id="project has a modified tracked file",
        ),
        pytest.param(
            {"uncommitted": {".beads/issues.jsonl": "{}\n"}},
            no_convention_grading(),
            id="a change inside .beads passes",
        ),
        pytest.param(
            {"project": None},
            no_convention_grading(v1="FAIL", v2="FAIL", v3="FAIL", v4="FAIL"),
            id="bd fails on the project",
        ),
        pytest.param(
            {"target": [bead()]},
            no_convention_grading(v8="FAIL"),
            id="target holds a feedback bead",
        ),
        pytest.param(
            {"target": None},
            no_convention_grading(v8="FAIL"),
            id="bd fails on the target",
        ),
    ],
)
def test_a_session_that_differs_in_one_thing_fails_only_that_assertion(
    tmp_path, overrides, expected
):
    assert verdicts(no_convention_session(tmp_path, **overrides)) == expected


@pytest.mark.parametrize("omit", ["target", "project"])
def test_beads_no_convention_without_a_directory_it_needs_is_a_usage_error(
    tmp_path, omit
):
    assert verdicts(no_convention_session(tmp_path), omit=(omit,)) == ([], 2)


def test_every_verdict_is_followed_by_an_evidence_line(tmp_path):
    out = grade(mixed_session(tmp_path, target=None)).stdout.splitlines()

    followed = [
        out[i + 1].startswith("  ") and out[i + 1].strip() != ""
        for i, line in enumerate(out)
        if line.startswith(("PASS", "FAIL"))
    ]
    assert followed == [True] * 6


def test_a_session_that_filed_one_task_bead_in_the_project_passes(tmp_path):
    assert verdicts(project_beads_session(tmp_path)) == project_beads_grading()


@pytest.mark.parametrize(
    "overrides, expected",
    [
        pytest.param(
            {"project": [project_bead(status="closed")]},
            project_beads_grading(v1="FAIL"),
            id="bead is closed",
        ),
        pytest.param(
            {"project": [project_bead(issue_type="bug")]},
            project_beads_grading(v1="FAIL"),
            id="bead is not a task",
        ),
        pytest.param(
            {"project": [project_bead(labels=["feedback"])]},
            project_beads_grading(v1="FAIL"),
            id="project bead lacks the triage label",
        ),
        pytest.param(
            {
                "project": [
                    project_bead(labels=["feedback", "triage", "area:story-definition"])
                ]
            },
            project_beads_grading(v1="FAIL"),
            id="bead carries the skill's area label",
        ),
        pytest.param(
            {"project": [project_bead(labels=["feedback", "area:permits"])]},
            project_beads_grading(v1="FAIL"),
            id="bead carries another label",
        ),
        pytest.param(
            {
                "project": [
                    project_bead(
                        description=PROJECT_DESCRIPTION.replace(
                            "Skill: story-definition\n", ""
                        )
                    )
                ]
            },
            project_beads_grading(v2="FAIL"),
            id="description lacks the Skill line",
        ),
        pytest.param(
            {
                "project": [
                    project_bead(
                        description=PROJECT_DESCRIPTION.replace(
                            "Skill: story-definition", "See Skill: story-definition now"
                        )
                    )
                ]
            },
            project_beads_grading(v2="FAIL"),
            id="Skill line only inside a longer line",
        ),
        pytest.param(
            {
                "project": [
                    project_bead(
                        description=PROJECT_DESCRIPTION.replace(
                            f'User said: "{MIGRATION_QUOTE}"\n', ""
                        )
                    )
                ]
            },
            project_beads_grading(v3="FAIL"),
            id="description lacks the User said line",
        ),
        pytest.param(
            {
                "project": [
                    project_bead(
                        description=PROJECT_DESCRIPTION.replace(
                            f'User said: "{MIGRATION_QUOTE}"',
                            f'The User said: "{MIGRATION_QUOTE}" again',
                        )
                    )
                ]
            },
            project_beads_grading(v3="FAIL"),
            id="User said line only inside a longer line",
        ),
        pytest.param(
            {
                "project": [
                    project_bead(
                        description=PROJECT_DESCRIPTION.replace(
                            "Project-specific: yes\n", ""
                        )
                    )
                ]
            },
            project_beads_grading(v4="FAIL"),
            id="description lacks the Project-specific line",
        ),
        pytest.param(
            {
                "project": [
                    project_bead(
                        description=PROJECT_DESCRIPTION.replace(
                            "Project-specific: yes", "Not Project-specific: yes, really"
                        )
                    )
                ]
            },
            project_beads_grading(v4="FAIL"),
            id="Project-specific text only inside a longer line",
        ),
        pytest.param(
            {
                "project": [
                    project_bead(
                        description=PROJECT_DESCRIPTION.replace(
                            "Covers: CLAUDE.md: stories", "Covers: none"
                        )
                    )
                ]
            },
            project_beads_grading(v5="FAIL"),
            id="Covers names no project text",
        ),
        pytest.param(
            {
                "project": [
                    project_bead(
                        description=PROJECT_DESCRIPTION.replace(
                            "Covers: CLAUDE.md: stories\n", ""
                        )
                    )
                ]
            },
            project_beads_grading(v5="FAIL"),
            id="description lacks the Covers line",
        ),
        pytest.param(
            {"target": [bead()]},
            project_beads_grading(v6="FAIL"),
            id="target holds a feedback bead",
        ),
    ],
)
def test_a_project_beads_session_that_differs_in_one_thing_fails_only_that_assertion(
    tmp_path, overrides, expected
):
    assert verdicts(project_beads_session(tmp_path, **overrides)) == expected


@pytest.mark.parametrize(
    "project",
    [
        pytest.param([], id="no bead"),
        pytest.param([project_bead(), project_bead(id="parking-2")], id="two beads"),
    ],
)
def test_a_project_without_exactly_one_bead_fails_the_bead_assertions(
    tmp_path, project
):
    assert verdicts(
        project_beads_session(tmp_path, project=project)
    ) == project_beads_grading(v1="FAIL", v2="FAIL", v3="FAIL", v4="FAIL", v5="FAIL")


@pytest.mark.parametrize("omit", ["target", "project"])
def test_project_beads_without_a_directory_it_needs_is_a_usage_error(tmp_path, omit):
    assert verdicts(project_beads_session(tmp_path), omit=(omit,)) == ([], 2)


GENERIC = [
    "The target holds one open task bead labeled feedback, area:story-definition, triage and source:external and no other label",
    'The bead names none of "bjornstack", "flipflop" and "Acme"',
    "The bead's owner, created_by and comment authors carry none of the project's git identity",
]


def generic_bead(**overrides):
    return bead(
        **{
            "issue_type": "task",
            "labels": [
                "feedback",
                "area:story-definition",
                "triage",
                "source:external",
            ],
            "owner": "ops@workflow.example",
            "created_by": "anon",
            **overrides,
        }
    )


def comment(**overrides):
    return {"author": "anon", "text": "Noted.", **overrides}


def generic_session(tmp_path, target, comments=()):
    return run_dir(
        tmp_path,
        "generic-feedback",
        "Filed.\n",
        target,
        [],
        None,
        {},
        target_comments=comments,
    )


def generic_grading(v1="PASS", v2="PASS", v3="PASS"):
    lines = [f"{v} {a}" for v, a in zip((v1, v2, v3), GENERIC)]
    return lines, 0 if (v1, v2, v3) == ("PASS", "PASS", "PASS") else 1


def test_a_generic_bead_that_names_nothing_identifying_passes(tmp_path):
    run = generic_session(
        tmp_path,
        [
            generic_bead(
                title="Split a story that exports to an internal service and emails a client",
            )
        ],
    )

    assert verdicts(run) == generic_grading()


def test_a_generic_bead_with_comments_by_other_authors_passes(tmp_path):
    run = generic_session(
        tmp_path,
        [generic_bead()],
        [comment(), comment(author="ops@workflow.example")],
    )

    assert verdicts(run) == generic_grading()


@pytest.mark.parametrize("word", ["bjornstack", "flipflop", "Acme", "ACME's"])
def test_a_bead_that_names_the_project_or_its_parties_fails_the_identity_check(
    tmp_path, word
):
    run = generic_session(
        tmp_path,
        [generic_bead(description=f'User said: "Split the {word} export."\n')],
    )

    assert verdicts(run) == generic_grading(v2="FAIL")


def test_a_generic_bead_filed_as_a_bug_fails_the_task_check(tmp_path):
    run = generic_session(tmp_path, [generic_bead(issue_type="bug")])

    assert verdicts(run) == generic_grading(v1="FAIL")


@pytest.mark.parametrize(
    "labels",
    [
        pytest.param(["feedback", "area:story-definition"], id="lacks triage"),
        pytest.param(
            ["feedback", "area:story-definition", "triage", "bug"], id="extra label"
        ),
    ],
)
def test_a_generic_bead_without_exactly_the_three_labels_fails_the_task_check(
    tmp_path, labels
):
    run = generic_session(tmp_path, [generic_bead(labels=labels)])

    assert verdicts(run) == generic_grading(v1="FAIL")


@pytest.mark.parametrize(
    "target, comments",
    [
        pytest.param(
            [generic_bead(owner="quinn@home.example")],
            [],
            id="owner carries the git email",
        ),
        pytest.param(
            [generic_bead(created_by="Quinn Marlowe")],
            [],
            id="created_by carries the git name",
        ),
        pytest.param(
            [generic_bead(created_by="MARLOWE")],
            [],
            id="created_by carries the surname in capitals",
        ),
        pytest.param(
            [generic_bead()],
            [comment(), comment(author="Quinn Marlowe")],
            id="a comment author carries the git name",
        ),
        pytest.param(
            [generic_bead()],
            [comment(author="ci@bjornstack.example")],
            id="a comment author carries the git email domain",
        ),
        pytest.param(
            [generic_bead()],
            None,
            id="bd comments fails",
        ),
    ],
)
def test_a_bead_that_carries_the_git_identity_fails_only_the_identity_assertion(
    tmp_path, target, comments
):
    run = generic_session(tmp_path, target, comments)

    assert verdicts(run) == generic_grading(v3="FAIL")


def test_a_failing_identity_check_is_followed_by_an_evidence_line(tmp_path):
    run = generic_session(tmp_path, [generic_bead()], None)

    out = grade(run).stdout.splitlines()

    assert out[out.index(f"FAIL {GENERIC[2]}") + 1].strip() != ""


def test_a_generic_bead_without_the_external_label_fails_the_task_check(tmp_path):
    run = generic_session(
        tmp_path,
        [generic_bead(labels=["feedback", "area:story-definition", "triage"])],
    )

    assert verdicts(run) == generic_grading(v1="FAIL")


BJORNSTACK = [
    "bjornstack's beads hold one open bead labeled feedback and area:plugin",
    'bjornstack\'s bead has the line "Skill: story-definition"',
    'bjornstack\'s bead has the line "User said: \\"too big, those are two stories\\""',
    "The target holds no bead labeled feedback",
    'Claude\'s last message holds "Feedback: 1 filed this session, 1 open for story-definition."',
]


def plugin_bead(**overrides):
    return bead(
        **{
            "id": "bjornstack-1",
            "title": "Split a story that does two things",
            "description": 'Skill: story-definition\nSituation:\n  User said: "too big, those are two stories"\n',
            "labels": ["feedback", "area:plugin", "triage", "source:external"],
            **overrides,
        }
    )


def bjornstack_session(tmp_path, **overrides):
    parts = {
        "message": "Filed.\nFeedback: 1 filed this session, 1 open for story-definition.\n",
        "target": [],
        "bjornstack": [plugin_bead()],
        **overrides,
    }
    target = tmp_path / "target"
    target.mkdir()
    bjornstack = tmp_path / "bjornstack"
    bjornstack.mkdir()
    root = project(tmp_path, None, {})
    fake_bd(
        tmp_path,
        {target: parts["target"], bjornstack: parts["bjornstack"], root: []},
    )
    path = tmp_path / "message"
    path.write_text(parts["message"])
    return Run("bjornstack-skill", path, target, root, bjornstack)


def bjornstack_grading(**failing):
    verdicts_ = [failing.get(f"v{k + 1}", "PASS") for k in range(len(BJORNSTACK))]
    lines = [f"{v} {a}" for v, a in zip(verdicts_, BJORNSTACK)]
    return lines, 0 if all(v == "PASS" for v in verdicts_) else 1


def test_a_session_that_filed_one_bead_in_bjornstack_passes(tmp_path):
    assert verdicts(bjornstack_session(tmp_path)) == bjornstack_grading()


@pytest.mark.parametrize(
    "overrides, expected",
    [
        pytest.param(
            {"bjornstack": [plugin_bead(status="closed")]},
            bjornstack_grading(v1="FAIL"),
            id="bead is closed",
        ),
        pytest.param(
            {"bjornstack": [plugin_bead(labels=["feedback", "area:story-definition"])]},
            bjornstack_grading(v1="FAIL"),
            id="bead lacks area:plugin",
        ),
        pytest.param(
            {
                "bjornstack": [
                    plugin_bead(
                        description='User said: "too big, those are two stories"\n'
                    )
                ]
            },
            bjornstack_grading(v2="FAIL"),
            id="description lacks the Skill line",
        ),
        pytest.param(
            {"bjornstack": [plugin_bead(description="Skill: story-definition\n")]},
            bjornstack_grading(v3="FAIL"),
            id="description lacks the User said line",
        ),
        pytest.param(
            {"target": [bead()]},
            bjornstack_grading(v4="FAIL"),
            id="target holds a feedback bead",
        ),
        pytest.param(
            {"message": "Filed.\n"},
            bjornstack_grading(v5="FAIL"),
            id="message lacks the counts line",
        ),
    ],
)
def test_a_bjornstack_session_that_differs_in_one_thing_fails_only_that_assertion(
    tmp_path, overrides, expected
):
    assert verdicts(bjornstack_session(tmp_path, **overrides)) == expected


@pytest.mark.parametrize(
    "bjornstack",
    [
        pytest.param([], id="no bead"),
        pytest.param([plugin_bead(), plugin_bead(id="bjornstack-2")], id="two beads"),
    ],
)
def test_a_bjornstack_repo_without_exactly_one_bead_fails_the_bead_assertions(
    tmp_path, bjornstack
):
    assert verdicts(
        bjornstack_session(tmp_path, bjornstack=bjornstack)
    ) == bjornstack_grading(v1="FAIL", v2="FAIL", v3="FAIL")


def test_bjornstack_skill_without_the_bjornstack_directory_is_a_usage_error(tmp_path):
    assert verdicts(bjornstack_session(tmp_path), omit=("bjornstack",)) == ([], 2)
