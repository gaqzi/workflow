"""Contract: the recorded job records still match the real ~/.claude/jobs.

The black-box tests of `dispatch-status start-mode` run against the one record
set in tests/fixtures/job_records.json (the fake run). A job record is Claude
Code's own file, so this suite checks that fixture against the real records,
and that the script reads the real ones as an independent reading does. It needs
real Claude Code state, so it is marked `real_claude` and `slow`; the human or
the coordinator runs it once per feature (decision wf-hvf):

    uv run --frozen pytest tests/test_job_record_contract.py -m real_claude

On a machine where no `claude --bg` job has run there are no records to
compare, so the suite skips, saying the contract is unverified.

The reading the script is compared with is written differently from the
script's: a literal lookup of the value after the flag, via list.index.
"""

import importlib.machinery
import importlib.util
import json
from pathlib import Path

import pytest

pytestmark = [pytest.mark.slow, pytest.mark.real_claude]

REAL_JOBS = Path.home() / ".claude/jobs"
RECORDING = Path(__file__).resolve().parent / "fixtures/job_records.json"
SCRIPT = (
    Path(__file__).resolve().parent.parent
    / "workflow/skills/majordomo/script/dispatch-status"
)
FLAG = "--permission-mode"


def load_script():
    loader = importlib.machinery.SourceFileLoader("dispatch_status_script", str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


ds = load_script()


@pytest.fixture(scope="module")
def real_records():
    records = []
    for path in sorted(REAL_JOBS.glob("*/state.json")):
        try:
            record = json.loads(path.read_text())
        except OSError, ValueError:
            continue
        if isinstance(record, dict) and isinstance(record.get("sessionId"), str):
            records.append(record)
    if not records:
        pytest.skip(
            f"no job records under {REAL_JOBS}: no claude --bg job has run on this "
            "machine, so the contract is unverified; run one, then rerun this"
        )
    return records


def flags_of(record):
    flags = record.get("respawnFlags")
    return flags if isinstance(flags, list) else None


def start_mode(session_id, monkeypatch, capsys):
    monkeypatch.setenv("DISPATCH_STATUS_JOBS_DIR", str(REAL_JOBS))
    code = 0
    try:
        ds.main(["start-mode", session_id])
    except SystemExit as exit_:
        code = exit_.code
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_a_real_record_carries_a_respawn_flags_list_of_strings(real_records):
    carrying = [
        r
        for r in real_records
        if flags_of(r) is not None and all(isinstance(f, str) for f in flags_of(r))
    ]

    assert carrying, (
        f"expected at least one record under {REAL_JOBS} with a respawnFlags list of strings"
    )


def test_every_key_in_the_fixture_is_a_key_the_real_records_carry(real_records):
    real_keys = set().union(*(r.keys() for r in real_records))
    fixture_keys = set().union(
        *(r.keys() for r in json.loads(RECORDING.read_text()).values())
    )

    assert fixture_keys - real_keys == set()


def test_start_mode_reads_back_the_value_after_permission_mode_in_a_real_record(
    real_records, monkeypatch, capsys
):
    with_flag = [r for r in real_records if FLAG in (flags_of(r) or [])]
    assert with_flag, f"expected at least one record under {REAL_JOBS} holding {FLAG}"

    for record in with_flag[:3]:
        flags = record["respawnFlags"]

        got = start_mode(record["sessionId"], monkeypatch, capsys)

        assert got == (0, flags[flags.index(FLAG) + 1] + "\n", ""), (
            f"expected start-mode to print the value after {FLAG} for {record['sessionId']}"
        )


def test_start_mode_prints_none_for_a_real_record_without_the_flag(
    real_records, monkeypatch, capsys
):
    without = [
        r
        for r in real_records
        if not any(
            isinstance(f, str) and f.startswith(FLAG) for f in (flags_of(r) or [])
        )
    ]
    assert without, f"expected at least one record under {REAL_JOBS} without {FLAG}"

    for record in without[:3]:
        got = start_mode(record["sessionId"], monkeypatch, capsys)

        assert got == (0, "none\n", ""), (
            f"expected start-mode to print none for {record['sessionId']}"
        )
