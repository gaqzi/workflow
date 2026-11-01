"""Black-box tests of script/context, run as a subprocess against a fake bd.

This file is the walking skeleton: script/context ports no rule yet, so it
holds the one scenario that proves the wiring (script copied into the repo,
bd read through the single bulk call `bd export`, the decisions section
printed for the requested area). It is small by design; each rule added
later is proved in unit tests of the script's pure functions, and only
wiring gets a row here.
"""
import shutil
import subprocess
from dataclasses import dataclass, replace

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


def run_script(repo, fake_bin, *args):
    shutil.copy(script_path("context"), repo / "script" / "context")
    (repo / "script" / "context").chmod(0o755)
    done = subprocess.run(
        ["script/context", *args],
        cwd=repo, env=env_with_first_on_path(fake_bin),
        capture_output=True, text=True,
    )
    return Run(exit_code=done.returncode, stdout=done.stdout, stderr=done.stderr)


def test_an_area_with_no_decisions_prints_the_decisions_heading_and_how_to_read_one(
    repo, fake_bin
):
    got = run_script(repo, fake_bin, "--area", "api")

    assert got == run()
