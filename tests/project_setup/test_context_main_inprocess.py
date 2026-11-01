"""Sociable tests of the bead path of script/context, run in-process.

context.main runs in this process against the fake bd, so the bead
path's wiring (areas file, bd, claim, stderr warning) is covered without
growing the black-box budget, which is limited to the epic's cases. The
pure rules beneath it are pinned in test_context_unit.py and
test_context_bead_unit.py; the real entry point is proved in
test_context_blackbox.py.
"""
import json

import pytest

from project_setup import a
from project_setup.scripts import env_with_first_on_path, load_script

context = load_script("context")


def bead_in_a_repo_with_areas(tmp_path, monkeypatch, fake_bin, areas_text):
    repo = tmp_path / "repo"
    (repo / "script").mkdir(parents=True)
    (repo / ".beads").mkdir()
    if areas_text is not None:
        (repo / ".beads" / "workflow-project-areas.json").write_text(areas_text)
    records = tmp_path / "records.jsonl"
    records.write_text(a.jsonl(a.bead().with_labels("area:billing").build()))
    for name, value in env_with_first_on_path(fake_bin, BD_FAKE_RECORDS=str(records)).items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(context, "__file__", str(repo / "script" / "context.py"))
    monkeypatch.chdir(tmp_path)
    return records


@pytest.mark.parametrize(
    "claim_args, want_status",
    [
        pytest.param([], "open", id="without_claim_the_bead_stays_open"),
        pytest.param(["--claim"], "in_progress", id="with_claim_the_bead_is_claimed"),
    ],
)
@pytest.mark.parametrize(
    "areas_text",
    [
        pytest.param(None, id="a_missing_areas_file"),
        pytest.param("not json\n", id="an_areas_file_that_is_not_json"),
    ],
)
def test_an_unreadable_areas_file_warns_and_leaves_the_bead_printed_unchecked(
    tmp_path, monkeypatch, capsys, fake_bin, areas_text, claim_args, want_status
):
    records = bead_in_a_repo_with_areas(tmp_path, monkeypatch, fake_bin, areas_text)

    context.main(["script/context", "rb-b1", *claim_args])

    captured = capsys.readouterr()
    status = json.loads(records.read_text().splitlines()[0])["status"]
    assert (captured.err, "is not listed" in captured.out, "Export one order" in captured.out, status) == (
        "script/context: cannot read .beads/workflow-project-areas.json; area labels not checked\n",
        False,
        True,
        want_status,
    )


def test_the_bead_path_passes_every_areas_file_key_unfiltered_to_the_notice(
    tmp_path, monkeypatch, capsys, fake_bin
):
    bead_in_a_repo_with_areas(tmp_path, monkeypatch, fake_bin, a.areas_file("api", "o ps", "web"))

    context.main(["script/context", "rb-b1"])

    assert "area:billing is not listed; valid areas: api, o ps, web" in capsys.readouterr().out.splitlines()
