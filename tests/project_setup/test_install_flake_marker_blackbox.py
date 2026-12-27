"""Black-box tests of script/install refusing a flake.nix that sets no single FLAKE_DEV_SHELL.

Black-box only, with no unit layer beneath it: the installer is a sh script
with no functions to call, so its one entry point is the command line.
Each row builds a committed repo with a flake.nix, runs the installer as a
subprocess and reads the repo back as one Flaked state.

A marker is a line that, after optional spaces or tabs, reads
`FLAKE_DEV_SHELL = "<name>";` with a non-empty name; text after the `;` is
allowed. The same value on two lines is one marker; two values, or none, is
no single marker. One table over the flake.nix text and the install state:
the two refusals the story names (a fresh repo with no marker, a stamped
repo with two values), the precedence over the uv refusal, and the
installs that go ahead (one marker, the same value twice, an indented
marker with trailing text, a repo already at the current release, which is
not refused even with no marker). The precedence row installs the newest
release that ships the formatter, since only such a release asks for uv;
the other rows install the current release or a test chain. A repo with no
flake.nix installs as before, which the other install tests already cover.

The expected release name is read from releases/current, the independent
oracle the installer's own output is compared against.
"""

from dataclasses import dataclass, replace

import pytest

from project_setup import a
from project_setup.installer import (
    API_AND_WEB_AREAS,
    install_formatter_release,
    run_install,
    run_install_on_chain,
)
from project_setup.readback import git_status, stamp_release
from project_setup.scripts import release_dir

pytestmark = pytest.mark.slow

RELEASE = release_dir().name
REFUSAL = (
    "refusing: flake.nix sets no single FLAKE_DEV_SHELL; "
    'add a line FLAKE_DEV_SHELL = "<name>"; to its dev shell, '
    "then run install again; nothing was written\n"
)
ALREADY_CURRENT = "already at release "
NO_MARKER = "{\n  outputs = _: { };\n}\n"
ONE_MARKER = '{\n  FLAKE_DEV_SHELL = "demo";\n}\n'
SAME_TWICE = '{\n  FLAKE_DEV_SHELL = "demo";\n  FLAKE_DEV_SHELL = "demo";\n}\n'
TWO_VALUES = '{\n  FLAKE_DEV_SHELL = "demo";\n  FLAKE_DEV_SHELL = "x";\n}\n'
INDENTED_WITH_TRAILING = '{\n \t \tFLAKE_DEV_SHELL = "demo"; # the dev shell\n}\n'


@dataclass(frozen=True)
class Flaked:
    exit_code: int
    output: str
    git_status: str
    stamp_release: object


def flaked(**overrides):
    """A refused install: the refusal alone, the tree clean, the stamp as it was (none)."""
    return replace(
        Flaked(exit_code=1, output=REFUSAL, git_status="", stamp_release=None),
        **overrides,
    )


def read_stamp(root):
    try:
        return stamp_release(root)
    except FileNotFoundError:
        return None


def observe(root, chain=None):
    if chain is None:
        ran = run_install(root, "--areas", API_AND_WEB_AREAS)
    else:
        ran = run_install_on_chain(root, chain, "--areas", API_AND_WEB_AREAS)

    return read_back(root, ran)


def read_back(root, ran):
    return Flaked(
        exit_code=ran.exit_code,
        output=ran.output,
        git_status=git_status(root),
        stamp_release=read_stamp(root),
    )


def goes_ahead(got):
    """The installed state with the output left out, which the story does not pin."""
    return replace(got, output="")


def fresh_repo(tmp_path, flake):
    return (
        a.repo()
        .with_tool_versions("uv 0.9.0\n")
        .with_file_text("flake.nix", flake)
        .with_everything_committed()
        .build(tmp_path / "repo")
    )


def test_a_fresh_repo_with_a_flake_that_names_no_dev_shell_is_refused_and_nothing_is_written(
    tmp_path,
):
    root = fresh_repo(tmp_path, NO_MARKER)

    got = observe(root)

    assert got == flaked()


def test_a_stamped_repo_with_a_flake_that_names_two_dev_shells_is_refused_and_keeps_its_stamp(
    tmp_path,
):
    chain = (
        a.release_chain()
        .with_migration("R2")
        .with_migration("R3")
        .build(tmp_path / "releases")
    )
    root = (
        a.repo()
        .with_tool_versions("uv 0.9.0\n")
        .with_release_installed(chain, "R2")
        .with_file_text("flake.nix", TWO_VALUES)
        .with_everything_committed()
        .build(tmp_path / "repo")
    )

    got = observe(root, chain)

    assert got == flaked(stamp_release="R2")


def test_a_flake_with_no_marker_is_refused_before_a_missing_uv_is(tmp_path):
    root = (
        a.repo()
        .without_tool_versions()
        .with_file_text("flake.nix", NO_MARKER)
        .with_everything_committed()
        .build(tmp_path / "repo")
    )

    got = read_back(root, install_formatter_release(root))

    assert got == flaked()


@pytest.mark.parametrize(
    "flake",
    [
        pytest.param(ONE_MARKER, id="one marker"),
        pytest.param(SAME_TWICE, id="the same value on two lines is one marker"),
        pytest.param(
            INDENTED_WITH_TRAILING,
            id="a marker after spaces and tabs, with text after the semicolon",
        ),
    ],
)
def test_a_flake_with_a_single_marker_goes_ahead_and_stamps_the_current_release(
    tmp_path, flake
):
    root = fresh_repo(tmp_path, flake)

    got = observe(root)

    assert goes_ahead(got) == flaked(
        exit_code=0, output="", git_status=got.git_status, stamp_release=RELEASE
    )


def test_a_repo_already_at_the_current_release_is_not_refused_for_a_flake_with_no_marker(
    tmp_path,
):
    root = (
        a.repo()
        .with_committed_install()
        .with_file_text("flake.nix", NO_MARKER)
        .with_everything_committed()
        .build(tmp_path / "repo")
    )

    got = observe(root)

    assert (got.exit_code, got.output.startswith(ALREADY_CURRENT)) == (0, True)
