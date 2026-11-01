"""Black-box tests of script/context, run as a subprocess against a fake bd.

The entry point `script/context --area <area>` is run as a subprocess; it
prints the decisions section for listed areas and refuses an unlisted one
with exit 2. Only wiring gets a row here;
rules are proved in unit tests of the script's pure functions
(test_context_unit.py), which is why this file is small. One decision
superseded by another proves the script reads `bd export`: the line it
prints comes only from the exported records.
"""
import shutil
import subprocess
from dataclasses import dataclass, replace

from project_setup import a
from project_setup.scripts import script_path, env_with_first_on_path


@dataclass(frozen=True)
class Run:
    exit_code: int
    stdout: str
    stderr: str


def run(**overrides):
    return replace(
        Run(
            exit_code=0,
            stdout=(
                "━━ Decisions for: api\n"
                "\n"
                "Read a decision in full, with its rationale: bd show <id>\n"
            ),
            stderr="",
        ),
        **overrides,
    )


def run_script(repo, fake_bin, tmp_path, *args, answer=""):
    records = tmp_path / "answer"
    records.write_text(answer)
    shutil.copy(script_path("context"), repo / "script" / "context")
    (repo / "script" / "context").chmod(0o755)
    done = subprocess.run(
        ["script/context", *args],
        cwd=repo, env=env_with_first_on_path(fake_bin, BD_FAKE_RECORDS=str(records)),
        capture_output=True, text=True,
    )
    return Run(exit_code=done.returncode, stdout=done.stdout, stderr=done.stderr)


def test_an_area_with_no_decisions_prints_the_decisions_heading_and_how_to_read_one(
    repo, fake_bin, tmp_path
):
    got = run_script(repo, fake_bin, tmp_path, "--area", "api")

    assert got == run()


def test_a_decision_superseded_by_another_is_left_out_of_the_areas_decisions(
    repo, fake_bin, tmp_path
):
    d1 = a.decision().with_id("rb-d1").with_title("Amounts are stored in cents").accepted()
    d2 = (
        a.decision().with_id("rb-d2").with_title("Amounts are stored as floats")
        .accepted().superseded_by("rb-d1")
    )

    got = run_script(
        repo, fake_bin, tmp_path, "--area", "api",
        answer=a.jsonl(d1.build(), d2.build()),
    )

    assert got == run(
        stdout=(
            "━━ Decisions for: api\n"
            "\n"
            "rb-d1  Amounts are stored in cents\n"
            "\n"
            "Read a decision in full, with its rationale: bd show <id>\n"
        ),
    )


def test_an_area_the_areas_file_does_not_list_is_refused_and_no_decision_is_printed(
    repo, fake_bin, tmp_path
):
    d1 = a.decision().with_id("rb-d1").with_title("Amounts are stored in cents").accepted()

    got = run_script(
        repo, fake_bin, tmp_path, "--area", "billing",
        answer=a.jsonl(d1.build()),
    )

    assert got == run(
        exit_code=2,
        stdout="",
        stderr="billing is not listed; valid areas: api, web\n",
    )
