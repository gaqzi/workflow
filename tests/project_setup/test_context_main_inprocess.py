"""Sociable tests of the bead path and the --area path of script/context,
run in-process.

context.main runs in this process against the fake bd, so the wiring of
both paths (areas file, bd, claim, stderr warning, area heading) is
covered without growing the black-box budget, which is limited to the
epic's cases. The pure rules beneath it are pinned in
test_context_unit.py and test_context_bead_unit.py; the real entry point
is proved in test_context_blackbox.py.
"""

import json

import pytest

from project_setup import a
from project_setup.scripts import env_with_first_on_path, load_script

context = load_script("context")


def bead_in_a_repo_with_areas(
    tmp_path, monkeypatch, fake_bin, areas_text, label="area:billing"
):
    repo = tmp_path / "repo"
    (repo / "script").mkdir(parents=True)
    (repo / ".beads").mkdir()
    if areas_text is not None:
        (repo / ".beads" / "workflow-project-areas.json").write_text(areas_text)
    records = tmp_path / "records.jsonl"
    records.write_text(a.jsonl(a.bead().with_labels(label).build()), encoding="utf-8")
    for name, value in env_with_first_on_path(
        fake_bin, BD_FAKE_RECORDS=str(records)
    ).items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(context, "__file__", str(repo / "script" / "context.py"))
    monkeypatch.chdir(tmp_path)
    return records


@pytest.mark.parametrize(
    "claim_args, want_status",
    [
        pytest.param([], "open", id="without_claim_the_bead_stays_open"),
        pytest.param(
            ["--claim"],
            "in_progress",
            id="with_claim_the_bead_is_claimed",
            marks=pytest.mark.slow,
        ),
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
    assert (
        captured.err,
        "is not listed" in captured.out,
        "Export one order" in captured.out,
        status,
    ) == (
        "script/context: cannot read .beads/workflow-project-areas.json; area labels not checked\n",
        False,
        True,
        want_status,
    )


def test_the_bead_path_passes_every_areas_file_key_unfiltered_to_the_notice(
    tmp_path, monkeypatch, capsys, fake_bin
):
    bead_in_a_repo_with_areas(
        tmp_path, monkeypatch, fake_bin, a.areas_file("api", "o\u2028ps", "web")
    )

    context.main(["script/context", "rb-b1"])

    assert (
        "area:billing is not listed; valid areas: api, o ps, web"
        in capsys.readouterr().out.splitlines()
    )


def test_the_bead_path_prints_the_decisions_of_loaded_areas_and_the_rules_files_of_its_areas(
    tmp_path, monkeypatch, capsys, fake_bin
):
    records = bead_in_a_repo_with_areas(
        tmp_path, monkeypatch, fake_bin, a.areas().layered().text()
    )
    rules = tmp_path / "repo" / ".claude" / "rules"
    rules.mkdir(parents=True)
    (rules / "testing.md").write_text(
        "---\npaths: src/api/**\n---\nKeep fixtures small.\n"
    )
    (rules / "style.md").write_text("Name handlers after the verb.\n")
    flags = (
        a.decision()
        .with_id("rb-d1")
        .with_title("Every change ships behind a flag")
        .with_labels("area:core")
        .accepted()
    )
    errors = (
        a.decision()
        .with_id("rb-d2")
        .with_title("Handlers return typed errors")
        .with_labels("area:api")
        .accepted()
    )
    records.write_text(
        a.jsonl(a.bead().build(), flags.build(), errors.build()), encoding="utf-8"
    )

    context.main(["script/context", "rb-b1"])

    out = capsys.readouterr().out
    assert out[out.index("━━ Decisions for") :] == (
        "━━ Decisions for: api\n"
        "\n"
        "rb-d1  Every change ships behind a flag\n"
        "rb-d2  Handlers return typed errors\n"
        "\n"
        "Read a decision in full, with its rationale: bd show <id>\n"
        "\n"
        "━━ Rules: style\n"
        "\n"
        "  Name handlers after the verb.\n"
        "\n"
        "━━ Rules: testing\n"
        "\n"
        "  Keep fixtures small.\n"
    )


@pytest.mark.parametrize(
    "args",
    [
        pytest.param(["--area", "top"], id="the_area_path_for_an_area_that_loads_api"),
        pytest.param(
            ["rb-b1"],
            id="the_bead_path_for_a_bead_labelled_with_an_area_that_loads_api",
        ),
    ],
)
def test_the_rules_of_a_loaded_area_are_not_printed_only_those_of_the_named_area(
    tmp_path, monkeypatch, capsys, fake_bin, args
):
    bead_in_a_repo_with_areas(
        tmp_path, monkeypatch, fake_bin, a.areas().layered().text(), label="area:top"
    )
    rules = tmp_path / "repo" / ".claude" / "rules"
    rules.mkdir(parents=True)
    (rules / "testing.md").write_text("Keep fixtures small.\n")
    (rules / "style.md").write_text("Name handlers after the verb.\n")

    context.main(["script/context", *args])

    printed = [
        line
        for line in capsys.readouterr().out.splitlines()
        if line.startswith("━━ Rules")
    ]
    assert printed == []


def test_a_bd_answer_that_is_not_records_is_refused_with_its_excerpt_on_one_line_free_of_controls(
    tmp_path, monkeypatch, fake_bin
):
    records = bead_in_a_repo_with_areas(
        tmp_path, monkeypatch, fake_bin, a.areas_file("api")
    )
    records.write_bytes(b"not json\x0b\x1b[2J\n")

    with pytest.raises(SystemExit) as exited:
        context.main(["script/context", "rb-b1"])

    assert (
        exited.value.code
        == "script/context: bd did not return bead records: line 1: not json  [2J"
    )


def test_an_area_call_naming_two_areas_heads_the_decisions_with_both(
    tmp_path, monkeypatch, capsys, fake_bin
):
    bead_in_a_repo_with_areas(
        tmp_path, monkeypatch, fake_bin, a.areas_file("api", "web")
    )

    context.main(["script/context", "--area", "api,web"])

    assert capsys.readouterr().out.splitlines()[0] == "━━ Decisions for: api web"


def test_an_areas_file_that_is_not_json_refuses_an_area_call_with_nothing_printed(
    tmp_path, monkeypatch, capsys, fake_bin
):
    bead_in_a_repo_with_areas(tmp_path, monkeypatch, fake_bin, "not json\n")

    with pytest.raises(SystemExit) as exited:
        context.main(["script/context", "--area", "api"])

    captured = capsys.readouterr()
    assert (exited.value.code, captured.err, captured.out) == (
        2,
        "script/context: cannot read .beads/workflow-project-areas.json; no decisions printed\n",
        "",
    )


def test_an_invalid_byte_in_a_bd_record_is_decoded_to_the_replacement_character_without_a_traceback(
    tmp_path, monkeypatch, capsys, fake_bin
):
    records = bead_in_a_repo_with_areas(
        tmp_path, monkeypatch, fake_bin, a.areas_file("api"), label="area:api"
    )
    answer = a.jsonl(
        a.bead().with_title("Define?schema").with_labels("area:api").build()
    )
    records.write_bytes(answer.encode("utf-8").replace(b"?", b"\xff"))

    context.main(["script/context", "rb-b1"])

    assert capsys.readouterr().out.splitlines()[0] == "rb-b1 [OPEN] Define�schema"


def test_an_invalid_byte_in_the_claim_failure_of_bd_is_decoded_to_the_replacement_character(
    tmp_path, monkeypatch, capsys, fake_bin
):
    bead_in_a_repo_with_areas(
        tmp_path, monkeypatch, fake_bin, a.areas_file("api"), label="area:api"
    )
    monkeypatch.setenv("BD_FAKE_FAIL", "bd: lock\udcffed")

    with pytest.raises(SystemExit) as exited:
        context.main(["script/context", "rb-b1", "--claim"])

    captured = capsys.readouterr()
    assert (exited.value.code, captured.err, captured.out) == (1, "bd: lock�ed\n", "")


def test_a_bd_answer_that_is_not_records_keeps_the_carriage_return_of_its_line_end_in_the_excerpt(
    tmp_path, monkeypatch, fake_bin
):
    records = bead_in_a_repo_with_areas(
        tmp_path, monkeypatch, fake_bin, a.areas_file("api")
    )
    records.write_bytes(b"<html>not json\r\n")

    with pytest.raises(SystemExit) as exited:
        context.main(["script/context", "rb-b1"])

    assert (
        exited.value.code
        == "script/context: bd did not return bead records: line 1: <html>not json "
    )
