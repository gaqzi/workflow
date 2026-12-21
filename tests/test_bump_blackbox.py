"""script/bump, black-box: the real script, run by subprocess in a tmp tree.

script/bump finds the repo root from its own path, so each case copies the
real script next to copies of the two manifests it rewrites and runs it from
an unrelated directory. The file is small because there is no lower layer:
the script is a thin coordinator over a version string and two files. Every
case is one run compared as one Outcome.
"""

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

REAL_SCRIPT = Path(__file__).resolve().parents[1] / "script" / "bump"
PLUGIN = "workflow/.claude-plugin/plugin.json"
MARKETPLACE = ".claude-plugin/marketplace.json"
USAGE = "usage: script/bump major|minor|patch"


@dataclass(frozen=True)
class Outcome:
    exit_code: int
    plugin: str
    marketplace: str
    prints_usage: bool
    names_marketplace_path: bool


def plugin_manifest(version):
    return (
        "{\n"
        '  "name": "workflow",\n'
        '  "description": "Personal workflow skills.",\n'
        f'  "version": "{version}",\n'
        '  "author": {\n'
        '    "name": "gaqzi"\n'
        "  }\n"
        "}\n"
    )


def marketplace_entry(name, version):
    version_line = "" if version is None else f'      "version": "{version}",\n'
    return (
        "    {\n"
        f'      "name": "{name}",\n'
        '      "source": "./workflow",\n'
        f"{version_line}"
        '      "category": "productivity"\n'
        "    }"
    )


def marketplace_manifest(
    *, version="1.6.0", metadata_version=None, entry_versions=None
):
    entries = [version] if entry_versions is None else entry_versions
    metadata = (
        ""
        if metadata_version is None
        else f'  "metadata": {{\n    "version": "{metadata_version}"\n  }},\n'
    )
    plugins = ",\n".join(
        marketplace_entry(f"workflow{i}", v) for i, v in enumerate(entries)
    )
    return (
        "{\n"
        '  "name": "gaqzi--private",\n'
        '  "owner": {\n'
        '    "name": "gaqzi"\n'
        "  },\n"
        f"{metadata}"
        '  "plugins": [\n'
        f"{plugins}\n"
        "  ]\n"
        "}\n"
    )


def outcome(version="1.6.1", **overrides):
    clean = Outcome(
        exit_code=0,
        plugin=plugin_manifest(version),
        marketplace=marketplace_manifest(version=version),
        prints_usage=False,
        names_marketplace_path=False,
    )
    return replace(clean, **overrides)


def bump(tmp_path, args, *, start="1.6.0", marketplace=None):
    root = tmp_path / "repo"
    (root / "script").mkdir(parents=True)
    shutil.copy2(REAL_SCRIPT, root / "script" / "bump")
    for path, text in (
        (PLUGIN, plugin_manifest(start)),
        (MARKETPLACE, marketplace or marketplace_manifest(version=start)),
    ):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    done = subprocess.run(
        [sys.executable, str(root / "script" / "bump"), *args],
        cwd=elsewhere,
        env={**os.environ, "FLAKE_DEV_SHELL": "skills-private"},
        capture_output=True,
        text=True,
        check=False,
    )
    return Outcome(
        exit_code=done.returncode,
        plugin=(root / PLUGIN).read_text(),
        marketplace=(root / MARKETPLACE).read_text(),
        prints_usage=USAGE in done.stderr,
        names_marketplace_path=str(root / MARKETPLACE) in done.stderr,
    )


def test_patch_sets_both_manifests_to_the_next_patch_and_changes_nothing_else(tmp_path):
    assert bump(tmp_path, ["patch"]) == outcome()


@pytest.mark.parametrize(
    ("start", "part", "want"),
    [
        pytest.param("1.6.0", "major", "2.0.0", id="major resets minor and patch"),
        pytest.param(
            "1.6.0", "minor", "1.7.0", id="minor raises minor and keeps patch at zero"
        ),
        pytest.param(
            "1.9.9", "major", "2.0.0", id="major from nines resets minor and patch"
        ),
        pytest.param(
            "1.9.9",
            "minor",
            "1.10.0",
            id="minor past nine goes to ten and resets patch",
        ),
        pytest.param(
            "1.9.9",
            "patch",
            "1.9.10",
            id="patch past nine goes to ten without carrying",
        ),
    ],
)
def test_each_part_bumps_both_manifests_to_the_literal_version(
    tmp_path, start, part, want
):
    assert bump(tmp_path, [part], start=start) == outcome(version=want)


@pytest.mark.parametrize(
    "args",
    [
        pytest.param([], id="no argument"),
        pytest.param(["release"], id="an unknown argument"),
        pytest.param(["major", "minor"], id="two arguments"),
        pytest.param(["Patch"], id="the right word in the wrong case"),
    ],
)
def test_rejected_arguments_exit_with_usage_and_leave_both_manifests_untouched(
    tmp_path, args
):
    assert bump(tmp_path, args) == outcome(
        version="1.6.0", exit_code=2, prints_usage=True
    )


def test_patch_moves_every_plugins_entry_and_leaves_metadata_version_alone(tmp_path):
    before = marketplace_manifest(
        metadata_version="1.6.0", entry_versions=["1.6.0", "1.6.0"]
    )

    assert bump(tmp_path, ["patch"], marketplace=before) == outcome(
        marketplace=marketplace_manifest(
            metadata_version="1.6.0", entry_versions=["1.6.1", "1.6.1"]
        )
    )


def test_a_plugins_entry_without_version_refuses_and_writes_neither_manifest(tmp_path):
    before = marketplace_manifest(entry_versions=["1.6.0", None])

    assert bump(tmp_path, ["patch"], marketplace=before) == outcome(
        version="1.6.0", exit_code=1, marketplace=before, names_marketplace_path=True
    )


def test_a_marketplace_without_plugins_refuses_naming_its_path_and_writes_neither_manifest(
    tmp_path,
):
    before = '{\n  "name": "gaqzi--private"\n}\n'

    assert bump(tmp_path, ["patch"], marketplace=before) == outcome(
        version="1.6.0", exit_code=1, marketplace=before, names_marketplace_path=True
    )
