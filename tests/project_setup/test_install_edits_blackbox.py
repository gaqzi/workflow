"""Black-box tests of script/install on a repo whose release-managed files were edited by hand.

Black-box only, with no unit layer beneath it: the installer is a sh script
with no functions to call, so its one entry point is the command line. Each
case writes a release chain (R1 <- R2 <- R3, only R2 migrates) into the
test's tmp dir, builds a repo stamped at R1 without using the installer,
changes what the case is about, runs the installer through
PROJECT_SETUP_RELEASES, and reads the repo back as one Edit.

On a stamped repo the installer hashes script/context, script/decisions and
the two marked blocks (".beads/PRIME.md#block", "CLAUDE.md#block") and
compares them with the stamp's files map before it walks the chain or runs
any migration. The cases are two tables, one over the Edit state and one
over a Kept state, plus three individual tests:

- refused: each edit to a checked key, a missing or malformed stamp map, a
  missing file; exit 1, the keys named, nothing run (a table).
- kept: edits to what the repo owns (text outside the blocks, script/local/*,
  the areas file) are never compared and survive an update (a table).
- a repo installed by the real shipped release passes the check, and an
  edited file's contents are never echoed (an individual test each).

The cases are few because the check is one rule over four keys: a row per
kind of mismatch, not per key times kind. The lower layers have nothing to
pin: the installer is a script, so there is no unit under this file.
"""
import hashlib
import json
import shutil
from dataclasses import dataclass, replace

import pytest

from project_setup import a
from project_setup.a.release_chain import CLOSE_MARKER, OPEN_MARKER, prime_block_of
from project_setup.installer import API_AND_WEB_AREAS, run_install
from project_setup.readback import migrated, refusal_keys, stamp_release, text_of
from project_setup.scripts import SKILL_DIR

REFUSAL = "refusing: these differ from release R1:"
CONTEXT, DECISIONS = "script/context", "script/decisions"
PRIME, CLAUDE = ".beads/PRIME.md#block", "CLAUDE.md#block"
ALL_KEYS = (PRIME, CLAUDE, CONTEXT, DECISIONS)
STAMP_PATH = ".beads/workflow-project-setup.json"
SECRET = "distinctive-secret-7f3a"


@dataclass(frozen=True)
class Edit:
    exit_code: int
    refusal_printed: bool
    differing: tuple
    migrated: object
    stamp_release: str


def edit(**overrides):
    """An untouched repo at R1 after an install: updated to R3, R2's migration run."""
    return replace(
        Edit(exit_code=0, refusal_printed=False, differing=(), migrated="R2\n", stamp_release="R3"),
        **overrides,
    )


def refused(*keys):
    """A repo at R1 after an install that refused naming exactly keys: exit 1, nothing run."""
    return edit(
        exit_code=1, refusal_printed=True, differing=tuple(sorted(keys)),
        migrated=None, stamp_release="R1",
    )


def chain_of(tmp_path):
    return a.release_chain().with_migration("R2").build(tmp_path / "releases")


def observe(root, chain):
    ran = run_install(root, "--areas", API_AND_WEB_AREAS, env={"PROJECT_SETUP_RELEASES": str(chain)})

    return Edit(
        exit_code=ran.exit_code,
        refusal_printed=REFUSAL in ran.output.splitlines(),
        differing=refusal_keys(ran.output, "R1"),
        migrated=migrated(root),
        stamp_release=stamp_release(root),
    )


def appended(relative, text):
    return lambda root: (root / relative).write_text((root / relative).read_text() + text)


def inside_block(relative, text):
    return lambda root: (root / relative).write_text(
        (root / relative).read_text().replace(CLOSE_MARKER, text + CLOSE_MARKER)
    )


def without_closing_marker(relative):
    return lambda root: (root / relative).write_text(
        (root / relative).read_text().replace(CLOSE_MARKER + "\n", "")
    )


def removed(relative):
    return lambda root: (root / relative).unlink()


def stamp_without_files(root):
    (root / STAMP_PATH).write_text(json.dumps({"release": "R1"}) + "\n")


def stamp_with_malformed_files(root):
    stamp = {"release": "R1", "files": {key: 5 for key in ALL_KEYS}}
    (root / STAMP_PATH).write_text(json.dumps(stamp) + "\n")


def nul_hidden_at_the_end_of_the_block(relative):
    """A NUL and text after the block's last line: awk reads that line as cut at the NUL."""
    return lambda root: (root / relative).write_text(
        (root / relative).read_text().replace("\n" + CLOSE_MARKER, "\0echo local\n" + CLOSE_MARKER)
    )


def both_scripts_edited(root):
    appended("script/context", "echo local\n")(root)
    appended("script/decisions", "echo local\n")(root)


def test_an_untouched_repo_at_an_older_release_is_updated_with_no_refusal(tmp_path):
    chain = chain_of(tmp_path)
    root = a.repo().with_release_installed(chain, "R1").build(tmp_path / "repo")

    got = observe(root, chain)

    assert got == edit()


EDITS = [
    pytest.param(appended("script/context", "echo local\n"), (CONTEXT,), id="script/context has a line appended"),
    pytest.param(appended("script/decisions", "echo local\n"), (DECISIONS,), id="script/decisions has a line appended"),
    pytest.param(both_scripts_edited, (CONTEXT, DECISIONS), id="script/context and script/decisions are both edited"),
    pytest.param(
        inside_block(".beads/PRIME.md", "Run fmt first.\n"), (PRIME,),
        id="a line is added inside the PRIME.md block",
    ),
    pytest.param(
        inside_block("CLAUDE.md", "Run fmt first.\n"), (CLAUDE,),
        id="a line is added inside the CLAUDE.md block",
    ),
    pytest.param(
        without_closing_marker(".beads/PRIME.md"), (PRIME,),
        id="the closing marker is deleted from PRIME.md",
    ),
    pytest.param(removed(".beads/PRIME.md"), (PRIME,), id="PRIME.md is missing"),
    pytest.param(stamp_without_files, ALL_KEYS, id="the stamp has no files map"),
    pytest.param(stamp_with_malformed_files, ALL_KEYS, id="the stamp's files map holds numbers, not hashes"),
    pytest.param(
        nul_hidden_at_the_end_of_the_block(".beads/PRIME.md"), (PRIME,),
        id="a NUL and text are hidden at the end of the PRIME.md block",
    ),
    pytest.param(
        nul_hidden_at_the_end_of_the_block("CLAUDE.md"), (CLAUDE,),
        id="a NUL and text are hidden at the end of the CLAUDE.md block",
    ),
]


@pytest.mark.parametrize("change, keys", EDITS)
def test_a_release_managed_file_that_differs_from_its_release_is_refused_naming_it_and_nothing_runs(
    tmp_path, change, keys,
):
    chain = chain_of(tmp_path)
    root = a.repo().with_release_installed(chain, "R1").build(tmp_path / "repo")
    change(root)

    got = observe(root, chain)

    assert got == refused(*keys)


def marked(body):
    return f"{OPEN_MARKER}\n{body}{CLOSE_MARKER}\n"


def local_context_script(root):
    (root / "script" / "local").mkdir()
    (root / "script" / "local" / "context.py").write_text("CONTEXT_EPIC_DESIGN=0\n")


WITH_OPS = a.areas().with_area("api").with_area("web").with_area("ops").text()


def areas_with_ops(root):
    (root / ".beads" / "workflow-project-areas.json").write_text(WITH_OPS)


KEPT = [
    pytest.param(
        ".beads/PRIME.md", appended(".beads/PRIME.md", "Label infra work area:ops.\n"),
        marked(prime_block_of("R3")) + "Label infra work area:ops.\n",
        id="text after the PRIME.md block",
    ),
    pytest.param(
        "script/local/context.py", local_context_script, "CONTEXT_EPIC_DESIGN=0\n",
        id="a script/local/context.py",
    ),
    pytest.param(
        ".beads/workflow-project-areas.json", areas_with_ops, WITH_OPS,
        id="an area added to the areas file",
    ),
]


@dataclass(frozen=True)
class Kept:
    exit_code: int
    stamp_release: str
    text: object


@pytest.mark.parametrize("relative, change, text", KEPT)
def test_an_edit_to_what_the_repo_owns_is_not_compared_and_survives_the_update(tmp_path, relative, change, text):
    chain = chain_of(tmp_path)
    root = a.repo().with_release_installed(chain, "R1").build(tmp_path / "repo")
    change(root)

    ran = run_install(root, "--areas", API_AND_WEB_AREAS, env={"PROJECT_SETUP_RELEASES": str(chain)})

    assert Kept(ran.exit_code, stamp_release(root), text_of(root / relative)) == Kept(0, "R3", text)


def test_an_edited_file_is_refused_without_echoing_its_contents(tmp_path):
    chain = chain_of(tmp_path)
    root = a.repo().with_release_installed(chain, "R1").build(tmp_path / "repo")
    appended("script/context", f"echo {SECRET}\n")(root)

    ran = run_install(root, "--areas", API_AND_WEB_AREAS, env={"PROJECT_SETUP_RELEASES": str(chain)})

    assert (ran.exit_code, SECRET in ran.output) == (1, False)


def child_of_the_real_release(chain):
    """chain holds the real shipped release and a child that changes script/context, hashed in its own release.json."""
    real = (SKILL_DIR / "releases" / "current").read_text().strip()
    shutil.copytree(SKILL_DIR / "releases" / real, chain / real)
    shutil.copytree(chain / real, chain / "child")
    context = chain / "child" / "files" / "script" / "context"
    context.write_text(context.read_text() + "# child release\n")
    manifest = json.loads((chain / "child" / "release.json").read_text())
    manifest["from"] = real
    manifest["files"]["script/context"] = hashlib.sha256(context.read_bytes()).hexdigest()
    (chain / "child" / "release.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (chain / "current").write_text("child\n")


@dataclass(frozen=True)
class RealInstall:
    installed_exit_code: int
    updated_exit_code: int
    stamp_release: str


def test_a_repo_installed_by_the_real_shipped_release_passes_the_check_and_is_updated(tmp_path):
    root = a.repo().build(tmp_path / "repo")
    installed = run_install(root, "--areas", API_AND_WEB_AREAS)
    chain = tmp_path / "releases"
    chain.mkdir()
    child_of_the_real_release(chain)

    updated = run_install(root, "--areas", API_AND_WEB_AREAS, env={"PROJECT_SETUP_RELEASES": str(chain)})

    assert RealInstall(installed.exit_code, updated.exit_code, stamp_release(root)) == RealInstall(0, 0, "child")


LATIN_1_LINE = "caf\xe9 outside the block\n".encode("latin-1")


def test_latin_1_text_outside_an_intact_block_is_not_an_edit_even_in_a_utf_8_locale(tmp_path):
    chain = chain_of(tmp_path)
    root = a.repo().with_release_installed(chain, "R1").build(tmp_path / "repo")
    with (root / "CLAUDE.md").open("ab") as claude:
        claude.write(LATIN_1_LINE)

    ran = run_install(
        root, "--areas", API_AND_WEB_AREAS,
        env={"PROJECT_SETUP_RELEASES": str(chain), "LC_ALL": "en_US.UTF-8"},
    )

    assert Kept(ran.exit_code, stamp_release(root), (root / "CLAUDE.md").read_bytes().endswith(LATIN_1_LINE)) == Kept(0, "R3", True)
