"""script/publish-split and script/publish-check, black-box, by subprocess.

There is no lower layer: both scripts are glue over git, git-filter-repo, bd
and grep, so every scenario is here. They are one-off, so nothing is faked:
real git, git-filter-repo and bd run on a fixture repo and embedded databases
in the test's own folders, never on the shared server. All of it is slow and
needs git-filter-repo on PATH. The flake guard is the exception: nix is a fake
that logs how it was called.
"""

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

pytestmark = pytest.mark.slow

SCRIPTS = Path(__file__).resolve().parents[1] / "script"
SKILL = "secret-skill"
SKILL_DIR = "workflow/skills/secret-skill/"
OPEN_DIR = "workflow/skills/open-skill/"
PUBLIC_REMOTE = "git+ssh://git@github.com/gaqzi/workflow.git"
PRIVATE_REMOTE = "git+ssh://git@github.com/gaqzi/skills--private.git"


def clean_env(home):
    """No identity, redirect or bd variables of the caller; no shared server."""
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("GIT_", "BEADS_", "BD_")) and k != "EMAIL"
    }
    return {
        **env,
        "HOME": str(home),
        "BEADS_DOLT_SHARED_SERVER": "false",
        "BD_DISABLE_METRICS": "1",
        "FLAKE_DEV_SHELL": "skills-private",
    }


def sh(env, cwd, *argv):
    done = subprocess.run(
        [str(a) for a in argv],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert done.returncode == 0, f"{argv} failed:\n{done.stdout}{done.stderr}"
    return done.stdout


def script(env, cwd, name, *args):
    return subprocess.run(
        [str(SCRIPTS / name), *(str(a) for a in args)],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=300,
    )


def write(repo, path, text):
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    (repo / path).write_text(text)


def commit(env, repo, message):
    sh(env, repo, "git", "add", "-A")
    sh(env, repo, "git", "commit", "-qm", message)


def new_repo(env, repo):
    repo.mkdir()
    sh(env, repo, "git", "init", "-q")
    write(repo, "README.md", "a repo\n")
    commit(env, repo, "Start")
    return repo


def bd_init(env, repo, prefix="wf"):
    sh(
        env,
        repo,
        *("bd", "init", "--non-interactive", "--prefix", prefix),
        *("--skip-agents", "--skip-hooks"),
    )


def create_bead(env, repo, title, *labels, description="nothing to see"):
    return sh(
        env,
        repo,
        *("bd", "create", title, "-d", description),
        *("-l", ",".join(labels), "--silent"),
    ).strip()


def export(env, repo):
    out = sh(env, repo, "bd", "export", "--all", "--include-memories")
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def beads_of(env, clone, scratch):
    """The beads in a built clone's refs/dolt/data, read in a database of our own."""
    mirror = scratch / "mirror.git"
    sh(env, scratch, "git", "clone", "-q", "--mirror", clone, mirror)
    reader = scratch / "reader"
    reader.mkdir()
    sh(env, reader, "git", "init", "-q")
    write(reader, ".beads/config.yaml", f'sync:\n    remote: "git+file://{mirror}"\n')
    sh(env, reader, "bd", "bootstrap", "--yes")
    return export(env, reader)


def by_title(records):
    return {r["title"]: r for r in records if r.get("_type") == "issue"}


@dataclass(frozen=True)
class Source:
    repo: Path
    secret_only: str
    shared: str
    depends_on_secret: str


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    home = tmp_path_factory.mktemp("home")
    (home / ".gitconfig").write_text(
        "[user]\n\tname = Test Author\n\temail = author@example.com\n"
        "[init]\n\tdefaultBranch = main\n"
    )
    return clean_env(home)


@pytest.fixture(scope="module")
def template(env, tmp_path_factory):
    repo = new_repo(env, tmp_path_factory.mktemp("template") / "source")
    bd_init(env, repo)
    write(repo, "skills/secret-skill/SKILL.md", "secret v0\n")
    write(repo, "README.md", "skills: open-skill, secret-skill\n")
    commit(env, repo, "Add the first skills")
    (repo / "workflow/skills").mkdir(parents=True)
    sh(env, repo, "git", "mv", "skills/secret-skill", SKILL_DIR.rstrip("/"))
    write(repo, f"{OPEN_DIR}SKILL.md", "open\n")
    write(repo, "README.md", "skills: open-skill\n")
    commit(env, repo, "Move the skills")
    write(repo, f"{SKILL_DIR}SKILL.md", "secret v1\n")
    commit(env, repo, "Tune secret-skill evals")
    sh(env, repo, "git", "tag", "v1")
    sh(env, repo, "git", "branch", "side")

    secret_only = create_bead(env, repo, "Secret only", "area:secret-skill")
    shared = create_bead(env, repo, "Shared", "area:secret-skill", "area:repo")
    depends = create_bead(env, repo, "Depends", "area:repo")
    sh(env, repo, "bd", "dep", "add", depends, secret_only)
    sh(env, repo, "bd", "dep", "add", depends, shared)
    sh(env, repo, "bd", "update", shared, "--notes", "what we found")
    sh(env, repo, "bd", "comments", "add", shared, "a remark")
    sh(env, repo, "bd", "close", shared, "--reason", "shipped")
    sh(env, repo, "bd", "remember", "tabs are fine", "--key", "kept")
    return Source(repo, secret_only, shared, depends)


@pytest.fixture
def source(template, tmp_path):
    repo = tmp_path / "source"
    shutil.copytree(template.repo, repo, symlinks=True)
    return Source(
        repo, template.secret_only, template.shared, template.depends_on_secret
    )


def listing(directory, text=f"{SKILL}\n"):
    path = directory / "private-list"
    path.write_text(text)
    return path


def snapshot(env, repo):
    return {
        "refs": sh(env, repo, "git", "for-each-ref"),
        "head": sh(env, repo, "git", "symbolic-ref", "HEAD"),
        "status": sh(env, repo, "git", "status", "--porcelain"),
        "config": sh(env, repo, "git", "config", "--local", "--list"),
        "beads": export(env, repo),
    }


@dataclass(frozen=True)
class Split:
    source: Source
    out: Path
    done: subprocess.CompletedProcess
    before: dict
    after: dict

    @property
    def public(self):
        return self.out / "workflow"

    @property
    def private(self):
        return self.out / "skills--private"


@pytest.fixture(scope="module")
def split(env, template, tmp_path_factory):
    """One publish-split run of the default source, shared by the read-only tests."""
    work = tmp_path_factory.mktemp("split")
    repo = work / "source"
    shutil.copytree(template.repo, repo, symlinks=True)
    source = Source(
        repo, template.secret_only, template.shared, template.depends_on_secret
    )
    out = work / "out"
    before = snapshot(env, repo)
    done = script(env, repo, "publish-split", ".", listing(work), out)
    return Split(source, out, done, before, snapshot(env, repo))


@pytest.fixture(scope="module")
def built(split):
    done = split.done
    assert done.returncode == 0, f"publish-split failed:\n{done.stdout}{done.stderr}"
    return split


@pytest.fixture(scope="module")
def public_export(env, built, tmp_path_factory):
    return beads_of(env, built.public, tmp_path_factory.mktemp("public-beads"))


@pytest.fixture(scope="module")
def public_beads(public_export):
    return by_title(public_export)


@pytest.fixture(scope="module")
def private_beads(env, built, tmp_path_factory):
    records = beads_of(env, built.private, tmp_path_factory.mktemp("private-beads"))
    return by_title(records)


def committed_beads_settings(env, clone, remote):
    metadata = json.loads(sh(env, clone, "git", "show", "HEAD:.beads/metadata.json"))
    config = sh(env, clone, "git", "show", "HEAD:.beads/config.yaml")
    pattern = rf'^(sync\.remote:|sync:\n\s+remote:)\s*"?{re.escape(remote)}"?\s*$'
    return {
        "database": metadata["dolt_database"],
        "names the sync remote": bool(re.search(pattern, config, re.MULTILINE)),
        "origin": sh(env, clone, "git", "remote", "get-url", "origin").strip(),
        "has dolt data": bool(sh(env, clone, "git", "for-each-ref", "refs/dolt/data")),
    }


def test_the_public_clone_holds_nothing_on_the_list(
    env, built, public_export, tmp_path
):
    check = script(env, tmp_path, "publish-check", built.public, listing(tmp_path))
    history = sh(
        env,
        built.public,
        *("git", "log", "--branches", "--tags", "--name-only", "-p", "--format=%D%n%B"),
    )
    tree = sh(env, built.public, "git", "ls-tree", "-r", "--name-only", "HEAD")

    assert (check.returncode, check.stdout) == (0, "clean\n"), check.stderr
    assert SKILL not in history.lower()
    assert SKILL not in json.dumps(public_export).lower()
    assert f"{OPEN_DIR}SKILL.md" in tree.splitlines()


def test_the_public_beads_drop_what_belongs_only_to_the_list(built, public_beads):
    got = {
        title: (
            bead["id"],
            bead.get("labels", []),
            [d["depends_on_id"] for d in bead.get("dependencies", [])],
        )
        for title, bead in public_beads.items()
    }

    assert got == {
        "Shared": (built.source.shared, ["area:repo"], []),
        "Depends": (
            built.source.depends_on_secret,
            ["area:repo"],
            [built.source.shared],
        ),
    }


def carried_over(records, left_out):
    """What a kept bead and a memory must take across unchanged."""
    fields = ("status", "notes", "close_reason", "closed_at", "comments")
    beads = {
        title: {
            **{field: bead.get(field) for field in fields},
            "dependencies": [
                d
                for d in bead.get("dependencies", [])
                if d["depends_on_id"] != left_out
            ],
        }
        for title, bead in by_title(records).items()
        if bead["id"] != left_out
    }
    return beads, [r for r in records if r.get("_type") == "memory"]


def test_the_public_beads_keep_the_rest_unchanged(built, public_export):
    want = carried_over(built.before["beads"], built.source.secret_only)

    got = carried_over(public_export, built.source.secret_only)

    assert got == want, "expected the source's kept beads and memories"


def test_the_public_clone_is_ready_to_push(env, built):
    got = {
        **committed_beads_settings(env, built.public, PUBLIC_REMOTE),
        "branches": sh(
            env,
            built.public,
            "git",
            "for-each-ref",
            "--format=%(refname)",
            "refs/heads",
        ).split(),
        "tags": sh(env, built.public, "git", "tag").split(),
    }

    assert got == {
        "database": "workflow",
        "names the sync remote": True,
        "origin": "git@github.com:gaqzi/workflow.git",
        "has dolt data": True,
        "branches": ["refs/heads/main"],
        "tags": ["v1"],
    }


def test_the_private_clone_is_ready_to_push(env, built):
    got = committed_beads_settings(env, built.private, PRIVATE_REMOTE)

    assert got == {
        "database": "sp",
        "names the sync remote": True,
        "origin": "git@github.com:gaqzi/skills--private.git",
        "has dolt data": True,
    }


def skill_tree(env, repo, rev):
    return sh(env, repo, "git", "ls-tree", "-r", rev, "--", SKILL_DIR)


def test_the_private_clone_holds_only_the_listed_skills(env, built):
    want = skill_tree(env, built.source.repo, "main")

    paths = sh(env, built.private, "git", "ls-tree", "-r", "--name-only", "HEAD")

    assert skill_tree(env, built.private, "HEAD") == want
    assert [
        p for p in paths.splitlines() if not p.startswith((SKILL_DIR, ".beads/"))
    ] == []


def test_the_private_clone_keeps_the_history_from_a_skills_old_path(env, built):
    added = sh(
        env,
        built.private,
        *("git", "log", "--diff-filter=A", "--format=%H", "--"),
        "skills/secret-skill/SKILL.md",
    ).split()

    got = [
        sh(env, built.private, "git", "show", f"{sha}:skills/secret-skill/SKILL.md")
        for sha in added
    ]

    assert got == ["secret v0\n"]


def test_the_private_beads_hold_the_listed_skills_bead_refiled(built, private_beads):
    bead = private_beads.get("Secret only", {})

    assert bead.get("id", "").startswith("sp-"), private_beads
    assert bead.get("labels", []) == []
    assert (
        f"refiled {built.source.secret_only} as {bead['id']}"
        in built.done.stdout.splitlines()
    )


def test_the_source_repo_is_left_as_it_was(built):
    assert built.after == built.before


def test_the_private_clone_keeps_a_skill_the_source_has_deleted(env, source, tmp_path):
    sh(env, source.repo, "git", "rm", "-qr", SKILL_DIR)
    commit(env, source.repo, "Drop a skill")
    out = tmp_path / "out"

    done = script(env, tmp_path, "publish-split", source.repo, listing(tmp_path), out)

    assert done.returncode == 0, done.stdout + done.stderr
    want = skill_tree(env, source.repo, "main~1")
    assert skill_tree(env, out / "skills--private", "HEAD") == want


def test_a_kept_bead_that_names_a_listed_skill_stops_the_run(env, source, tmp_path):
    bead = create_bead(
        env, source.repo, "Names it", "area:repo", description=f"see {SKILL}"
    )

    done = script(
        env,
        tmp_path,
        "publish-split",
        source.repo,
        listing(tmp_path),
        tmp_path / "out",
    )

    assert done.returncode == 1, done.stdout + done.stderr
    assert f"bead {bead} description: {SKILL}" in done.stdout.splitlines()


def test_a_rerun_into_a_used_output_directory_is_refused(env, template, tmp_path):
    out = tmp_path / "out"
    write(out, "earlier", "from an earlier run\n")

    done = script(env, tmp_path, "publish-split", template.repo, listing(tmp_path), out)

    assert done.returncode != 0
    assert str(out) in done.stderr
    assert {p.name: p.read_text() for p in out.iterdir()} == {
        "earlier": "from an earlier run\n"
    }


def test_an_output_directory_inside_the_source_is_refused(env, source, tmp_path):
    out = source.repo / "out"

    done = script(env, tmp_path, "publish-split", source.repo, listing(tmp_path), out)

    assert done.returncode == 2, done.stdout + done.stderr
    assert not out.exists()


def test_a_listed_name_that_main_never_held_is_refused(env, source, tmp_path):
    sh(env, source.repo, "git", "checkout", "-q", "side")
    write(source.repo, "workflow/skills/side-skill/SKILL.md", "side\n")
    commit(env, source.repo, "Add a skill on a side branch")
    sh(env, source.repo, "git", "checkout", "-q", "main")
    names = listing(tmp_path, f"{SKILL}\nside-skill\n")
    out = tmp_path / "out"

    done = script(env, tmp_path, "publish-split", source.repo, names, out)

    assert done.returncode == 2, done.stdout + done.stderr
    assert "side-skill" in done.stderr
    assert not out.exists()


BAD_LISTS = [
    pytest.param(None, "cannot read the list", id="a missing list"),
    pytest.param("", "the list names no skill", id="an empty list"),
    pytest.param("a b/../c\n", "not a skill name: a b/../c", id="not a name"),
]


def bad_list(directory, content):
    if content is None:
        return directory / "no-such-list"
    return listing(directory, content)


@pytest.mark.parametrize(("content", "reason"), BAD_LISTS)
def test_publish_check_refuses_a_bad_list_before_reading_the_repo(
    env, tmp_path, content, reason
):
    names = bad_list(tmp_path, content)

    done = script(env, tmp_path, "publish-check", tmp_path / "no-such-repo", names)

    assert done.returncode == 2, done.stdout + done.stderr
    assert reason in done.stderr


@pytest.mark.parametrize(("content", "reason"), BAD_LISTS)
def test_publish_split_refuses_a_bad_list_before_its_first_write(
    env, template, tmp_path, content, reason
):
    names = bad_list(tmp_path, content)
    out = tmp_path / "out"

    done = script(env, tmp_path, "publish-split", template.repo, names, out)

    assert done.returncode == 2, done.stdout + done.stderr
    assert reason in done.stderr
    assert not out.exists()


def test_publish_split_stops_on_a_tag_whose_text_it_cannot_rewrite(
    env, source, tmp_path
):
    sh(env, source.repo, "git", "tag", "odd", loose_blob(env, source.repo))

    done = script(
        env,
        tmp_path,
        "publish-split",
        source.repo,
        listing(tmp_path),
        tmp_path / "out",
    )

    assert done.returncode == 2, done.stdout + done.stderr
    assert "refs/tags/odd" in done.stderr


def path_without_git_filter_repo(directory):
    """git, bash, bd, jq and coreutils, and nothing else."""
    bin_dir = directory / "bin"
    bin_dir.mkdir()
    coreutils = Path(shutil.which("cat")).resolve().parent
    tools = {p.name: p for p in coreutils.iterdir()}
    for name in ("sh", "bash", "git", "bd", "jq"):
        tools[name] = shutil.which(name)
    for name, target in tools.items():
        # by the name it is found under: coreutils picks the tool from argv[0]
        (bin_dir / name).symlink_to(shutil.which(name) or target)
    return str(bin_dir)


def test_publish_split_refuses_to_run_without_git_filter_repo(env, template, tmp_path):
    env = {**env, "PATH": path_without_git_filter_repo(tmp_path)}
    out = tmp_path / "out"

    done = script(env, tmp_path, "publish-split", template.repo, listing(tmp_path), out)

    assert done.returncode == 2, done.stdout + done.stderr
    assert "git-filter-repo not found on PATH" in done.stderr
    assert not out.exists()


def add_then_delete(env, repo, path, text):
    write(repo, path, text)
    commit(env, repo, "Add a note")
    sh(env, repo, "git", "rm", "-q", path)
    commit(env, repo, "Drop a note")


def path_in_an_old_commit(env, repo):
    add_then_delete(env, repo, "docs/secret-skill.md", "a note\n")


def text_in_an_old_commit(env, repo):
    add_then_delete(env, repo, "docs/note.md", "see Secret-Skill\n")


def a_commit_message(env, repo):
    sh(env, repo, "git", "commit", "-q", "--allow-empty", "-m", f"Tune {SKILL}")


def a_branch_name(env, repo):
    sh(env, repo, "git", "branch", f"topic/{SKILL}")


def check_hits(env, directory, repo, where, names=f"{SKILL}\n"):
    done = script(env, directory, "publish-check", repo, listing(directory, names))

    assert done.returncode == 1, done.stdout + done.stderr
    lines = done.stdout.splitlines()
    assert lines, "expected a hit line"
    pattern = rf"{where}: {SKILL}"
    assert [line for line in lines if not re.fullmatch(pattern, line)] == []


@pytest.mark.parametrize(
    ("appear", "where"),
    [
        pytest.param(
            path_in_an_old_commit,
            r"path docs/secret-skill\.md at [0-9a-f]{7,}",
            id="a path in an old commit",
        ),
        pytest.param(
            text_in_an_old_commit,
            r"text docs/note\.md at [0-9a-f]{7,}",
            id="text in an old commit, in another case",
        ),
        pytest.param(a_commit_message, r"message [0-9a-f]{7,}", id="a commit message"),
        pytest.param(
            a_branch_name,
            r"ref (refs/heads/)?topic/secret-skill",
            id="a branch name",
        ),
    ],
)
def test_publish_check_reports_a_hit_in_git(env, tmp_path, appear, where):
    repo = new_repo(env, tmp_path / "repo")
    appear(env, repo)

    check_hits(env, tmp_path, repo, where)


def test_publish_check_reads_a_list_with_blank_lines_and_crlf(env, tmp_path):
    repo = new_repo(env, tmp_path / "repo")
    a_commit_message(env, repo)

    check_hits(env, tmp_path, repo, r"message [0-9a-f]{7,}", f"\r\n\n{SKILL}\r\n")


def a_beads_description(env, repo):
    bead = create_bead(env, repo, "A bead", "area:repo", description=f"see {SKILL}")
    return rf"bead {bead} description"


def a_bead_comment(env, repo):
    bead = create_bead(env, repo, "A bead", "area:repo")
    sh(env, repo, "bd", "comments", "add", bead, f"see {SKILL}")
    return rf"bead {bead} \S+"


def a_memory(env, repo):
    sh(env, repo, "bd", "remember", f"see {SKILL}", "--key", "note")
    return r"memory note"


@pytest.mark.parametrize(
    "appear",
    [
        pytest.param(a_beads_description, id="a bead's description"),
        pytest.param(a_bead_comment, id="a bead comment"),
        pytest.param(a_memory, id="a memory"),
    ],
)
def test_publish_check_reports_a_hit_in_the_beads(env, tmp_path, appear):
    work = new_repo(env, tmp_path / "work")
    bd_init(env, work)
    remote = tmp_path / "remote.git"
    sh(env, tmp_path, "git", "init", "-q", "--bare", remote)
    sh(env, work, "git", "push", "-q", remote, "main")
    where = appear(env, work)
    sh(env, work, "bd", "dolt", "remote", "add", "origin", f"git+file://{remote}")
    sh(env, work, "bd", "dolt", "push")

    check_hits(env, tmp_path, remote, where)


def loose_blob(env, repo):
    """A blob holding the name that no commit reaches."""
    write(repo, "loose.md", f"see {SKILL}\n")
    sha = sh(env, repo, "git", "hash-object", "-w", "loose.md").strip()
    (repo / "loose.md").unlink()
    return sha


def loose_tree(env, repo):
    """A tree with a file holding the name that no commit reaches."""
    write(repo, "loose.md", f"see {SKILL}\n")
    sh(env, repo, "git", "add", "loose.md")
    sha = sh(env, repo, "git", "write-tree").strip()
    sh(env, repo, "git", "reset", "-q", "--hard")
    return sha


def annotated_tag(env, repo, name, target, message="a note"):
    sh(env, repo, "git", "tag", "-a", name, "-m", message, target)


def tag_of_a_tag(env, repo, target, inner_message="a note"):
    """refs/tags/odd on an annotated tag that has no ref of its own."""
    annotated_tag(env, repo, "inner", target, inner_message)
    inner = sh(env, repo, "git", "rev-parse", "refs/tags/inner").strip()
    annotated_tag(env, repo, "odd", inner)
    sh(env, repo, "git", "tag", "-d", "inner")
    return inner


def an_annotated_tag_on_a_blob(env, repo):
    annotated_tag(env, repo, "odd", loose_blob(env, repo))
    return "refs/tags/odd"


def an_annotated_tag_on_a_tree(env, repo):
    annotated_tag(env, repo, "odd", loose_tree(env, repo))
    return "refs/tags/odd"


def a_lightweight_tag_on_a_blob(env, repo):
    sh(env, repo, "git", "tag", "odd", loose_blob(env, repo))
    return "refs/tags/odd"


def a_tag_of_a_tag_on_a_blob(env, repo):
    tag_of_a_tag(env, repo, loose_blob(env, repo))
    return "refs/tags/odd"


def another_dolt_ref(env, repo):
    sh(env, repo, "git", "update-ref", "refs/dolt/other", "HEAD")
    return "refs/dolt/other"


def a_dolt_ref_that_differs_from_the_beads_only_in_case(env, repo):
    """refs/dolt/DATA on a commit that no other ref reaches."""
    sha = sh(
        env, repo, "git", "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", SKILL
    ).strip()
    sh(env, repo, "git", "update-ref", "refs/dolt/DATA", sha)
    return "refs/dolt/DATA"


@pytest.mark.parametrize(
    "appear",
    [
        pytest.param(an_annotated_tag_on_a_blob, id="an annotated tag on a blob"),
        pytest.param(an_annotated_tag_on_a_tree, id="an annotated tag on a tree"),
        pytest.param(a_lightweight_tag_on_a_blob, id="a lightweight tag on a blob"),
        pytest.param(a_tag_of_a_tag_on_a_blob, id="a tag of a tag on a blob"),
        pytest.param(another_dolt_ref, id="a dolt ref other than the beads"),
        pytest.param(
            a_dolt_ref_that_differs_from_the_beads_only_in_case,
            id="a dolt ref that differs from the beads only in case",
        ),
    ],
)
def test_publish_check_stops_on_a_ref_it_cannot_read_in_full(env, tmp_path, appear):
    repo = new_repo(env, tmp_path / "repo")
    ref = appear(env, repo)

    done = script(env, tmp_path, "publish-check", repo, listing(tmp_path))

    assert done.returncode == 2, done.stdout + done.stderr
    assert ref in done.stderr
    assert "clean" not in done.stdout.splitlines()


def test_publish_check_reads_the_message_of_a_tag_under_a_tag(env, tmp_path):
    repo = new_repo(env, tmp_path / "repo")
    inner = tag_of_a_tag(env, repo, "HEAD", f"see {SKILL}")

    done = script(env, tmp_path, "publish-check", repo, listing(tmp_path))

    assert done.returncode == 1, done.stdout + done.stderr
    assert done.stdout.splitlines() == [f"message {inner}: {SKILL}"]


def under_another_annotated_tag(env, repo, inner):
    annotated_tag(env, repo, "v1", inner)


def under_a_lightweight_ref(env, repo, inner):
    sh(env, repo, "git", "update-ref", "refs/tags/v1", inner)


@pytest.mark.parametrize(
    "point_at",
    [
        pytest.param(under_another_annotated_tag, id="a tag under a tag"),
        pytest.param(under_a_lightweight_ref, id="a tag under another ref name"),
    ],
)
def test_publish_check_reports_the_name_a_tag_object_stores(env, tmp_path, point_at):
    repo = new_repo(env, tmp_path / "repo")
    annotated_tag(env, repo, SKILL, "HEAD")
    inner = sh(env, repo, "git", "rev-parse", f"refs/tags/{SKILL}").strip()
    point_at(env, repo, inner)
    sh(env, repo, "git", "tag", "-d", SKILL)

    done = script(env, tmp_path, "publish-check", repo, listing(tmp_path))

    assert done.returncode == 1, done.stdout + done.stderr
    assert done.stdout.splitlines() == [f"ref refs/tags/v1: {SKILL}"]


@dataclass(frozen=True)
class Guarded:
    code: int
    stderr: str
    nix_call: tuple


def launch_guarded(tmp_path, name, *args, shell_env, nix_installed=True):
    """Run a copy of the script from another directory, with a fake nix on PATH.

    The fake logs its working directory, then each argument on a line of its own.
    """
    root = (tmp_path / "repo").resolve()
    shutil.copytree(SCRIPTS, root / "script")
    somewhere = (tmp_path / "somewhere").resolve()
    somewhere.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for tool in ("bash", "dirname"):
        (bin_dir / tool).symlink_to(shutil.which(tool))
    log = tmp_path / "nix-call"
    log.touch()
    if nix_installed:
        nix = bin_dir / "nix"
        nix.write_text(f'#!/bin/sh\nprintf "%s\\n" "$(pwd -P)" "$@" >>"{log}"\n')
        nix.chmod(0o755)
    done = subprocess.run(
        [str(root / "script" / name), *args],
        cwd=somewhere,
        env={"PATH": str(bin_dir), "HOME": str(tmp_path), **shell_env},
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )

    def named(text):
        return text.replace(str(root), "<root>").replace(str(somewhere), "<somewhere>")

    call = tuple(named(line) for line in log.read_text().splitlines())
    return Guarded(done.returncode, named(done.stderr), call)


@pytest.mark.parametrize(
    ("name", "shell_env", "args"),
    [
        pytest.param(
            "publish-check",
            {},
            ("a repo", "../private list"),
            id="publish-check with the shell unset",
        ),
        pytest.param(
            "publish-split",
            {"FLAKE_DEV_SHELL": "bjornstack"},
            ("a repo", "../private list", "out dir"),
            id="publish-split from another project's shell",
        ),
    ],
)
def test_outside_the_shell_a_publish_script_reruns_through_nix_develop(
    tmp_path, name, shell_env, args
):
    got = launch_guarded(tmp_path, name, *args, shell_env=shell_env)

    assert got == Guarded(
        0,
        "",
        ("<somewhere>", "develop", "<root>", "-c", f"<root>/script/{name}", *args),
    )


@pytest.mark.parametrize("name", ["publish-check", "publish-split"])
def test_outside_the_shell_without_nix_a_publish_script_refuses(tmp_path, name):
    got = launch_guarded(tmp_path, name, shell_env={}, nix_installed=False)

    assert got == Guarded(
        2,
        f"script/{name}: nix not found; install it from https://nixos.org/download"
        " and enable flakes\n",
        (),
    )
