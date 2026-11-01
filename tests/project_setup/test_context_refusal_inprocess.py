"""Sociable tests of the calls script/context refuses, run in-process.

context.main runs in this process against the fake bd, so the proof that a
refused call reads and claims nothing needs no real entry point. The rule
that decides what is refused is pinned in test_context_call_unit.py; here
each outline row shows the exit, stderr, stdout and that no bead moved.
"""
import json

import pytest

from project_setup import a
from project_setup.scripts import env_with_first_on_path, load_script

context = load_script("context")

USAGE = (
    "usage: script/context <id> [--claim]\n"
    "       script/context --area <area>[,<area>...]\n"
)

TWO_BEADS = (
    a.bead().with_id("rb-b1").with_title("Export one order").with_labels("area:api"),
    a.bead().with_id("rb-c1").with_title("Show one order").with_labels("area:api"),
)


def two_beads_in_a_repo(tmp_path, monkeypatch, fake_bin, areas_text=a.areas_file("api", "web")):
    repo = tmp_path / "repo"
    (repo / "script").mkdir(parents=True)
    (repo / ".beads").mkdir()
    if areas_text is not None:
        (repo / ".beads" / "workflow-project-areas.json").write_text(areas_text)
    records = tmp_path / "records.jsonl"
    records.write_text(a.jsonl(*(bead.build() for bead in TWO_BEADS)), encoding="utf-8")
    for name, value in env_with_first_on_path(fake_bin, BD_FAKE_RECORDS=str(records)).items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(context, "__file__", str(repo / "script" / "context.py"))
    monkeypatch.chdir(tmp_path)
    return records


def statuses(records):
    return [json.loads(line)["status"] for line in records.read_text().splitlines()]


def refused(args):
    with pytest.raises(SystemExit) as exited:
        context.main(["script/context", *args])
    return exited.value.code


REFUSED_CALLS = [
    ("an unknown flag and a claim", ["--claim", "--watch", "rb-b1"]),
    ("two ids and a claim", ["rb-b1", "rb-c1", "--claim"]),
    ("a claim alone", ["--claim"]),
    ("no arguments", []),
    ("--area without an area", ["--area"]),
    ("--area with an empty area", ["--area", ""]),
    ("--area with an id", ["--area", "api", "rb-b1"]),
    ("--area with a claim", ["--area", "api", "--claim"]),
]


@pytest.mark.parametrize("name, args", REFUSED_CALLS, ids=[c[0] for c in REFUSED_CALLS])
def test_a_call_that_cannot_be_read_exits_2_with_the_usage_and_leaves_both_beads_open(
    tmp_path, monkeypatch, capsys, fake_bin, name, args
):
    records = two_beads_in_a_repo(tmp_path, monkeypatch, fake_bin)

    code = refused(args)

    captured = capsys.readouterr()
    assert (code, captured.err.endswith(USAGE), captured.out, statuses(records)) == (
        2, True, "", ["open", "open"],
    )


def test_an_unknown_flag_is_named_on_the_line_before_the_usage(tmp_path, monkeypatch, capsys, fake_bin):
    two_beads_in_a_repo(tmp_path, monkeypatch, fake_bin)

    refused(["--watch", "rb-b1"])

    assert capsys.readouterr().err == "script/context: unknown flag: --watch\n" + USAGE


def test_a_second_id_is_named_on_the_line_before_the_usage(tmp_path, monkeypatch, capsys, fake_bin):
    two_beads_in_a_repo(tmp_path, monkeypatch, fake_bin)

    refused(["rb-b1", "rb-c1"])

    assert capsys.readouterr().err == "script/context: more than one id: rb-b1 rb-c1\n" + USAGE


def test_a_refused_call_prints_only_the_usage_when_the_areas_file_is_missing(
    tmp_path, monkeypatch, capsys, fake_bin
):
    two_beads_in_a_repo(tmp_path, monkeypatch, fake_bin, areas_text=None)

    refused(["--claim"])

    assert capsys.readouterr().err == USAGE


def test_an_area_call_naming_two_areas_heads_the_decisions_with_both(tmp_path, monkeypatch, capsys, fake_bin):
    two_beads_in_a_repo(tmp_path, monkeypatch, fake_bin)

    context.main(["script/context", "--area", "api,web"])

    assert capsys.readouterr().out.splitlines()[0] == "━━ Decisions for: api web"


def test_an_areas_file_that_is_not_json_refuses_an_area_call_with_nothing_printed(
    tmp_path, monkeypatch, capsys, fake_bin
):
    two_beads_in_a_repo(tmp_path, monkeypatch, fake_bin, areas_text="not json\n")

    code = refused(["--area", "api"])

    captured = capsys.readouterr()
    assert (code, captured.err, captured.out) == (
        2, "script/context: cannot read .beads/workflow-project-areas.json; no decisions printed\n", "",
    )
