"""Black-box tests of script/install on a repo already at the current release.

Black-box only, with no unit layer beneath it: the installer is a sh script
with no functions to call, so its one entry point is the command line. Each
case builds a repo installed at the current release and committed, runs the
installer a second time as a subprocess, and reads the repo back.

Two cases, so no table: the second install as the maintainer runs it, and
the same install with an areas argument naming a new area. The expected
release name is read from releases/current, the independent oracle the
installer's own output is compared against.
"""
import json
from dataclasses import dataclass, replace

from project_setup import a
from project_setup.installer import install_with_areas, run_install
from project_setup.readback import git_status, temp_files
from project_setup.scripts import release_dir

RELEASE = release_dir().name


@dataclass(frozen=True)
class SecondInstall:
    exit_code: int
    first_output_line: str
    git_status: str
    area_keys: tuple
    temp_files: int


def second_install(**overrides):
    return replace(
        SecondInstall(
            exit_code=0,
            first_output_line=f"already at release {RELEASE[:12]}",
            git_status="",
            area_keys=("api", "web"),
            temp_files=0,
        ),
        **overrides,
    )


def observe(root, install):
    a.repo().with_committed_install().build(root)

    ran = install(root)

    areas = json.loads((root / ".beads" / "workflow-project-areas.json").read_text())
    return SecondInstall(
        exit_code=ran.exit_code,
        first_output_line=ran.output.splitlines()[0],
        git_status=git_status(root),
        area_keys=tuple(areas["areas"]),
        temp_files=temp_files(root),
    )


def test_a_second_install_changes_nothing_and_names_the_release(tmp_path):
    got = observe(tmp_path / "repo", install_with_areas)

    assert got == second_install()


def test_a_second_install_with_a_new_area_ignores_it(tmp_path):
    ops = a.areas().with_area("ops", dirs=["src/ops/"]).text()

    got = observe(tmp_path / "repo", lambda root: run_install(root, "--areas", ops))

    assert got == second_install()
