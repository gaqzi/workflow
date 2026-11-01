"""Black-box tests of script/context, run as a subprocess against a fake bd.

The entry point `script/context --area <area>` is run as a subprocess and
must print the decisions section and exit 0. Only wiring gets a row here;
rules are proved in unit tests of the script's pure functions
(test_context_unit.py), which is why this file is small.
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
