"""The bulk read (`bd export`) writes U+0085 raw inside a JSON string; the fake does the same.

str.splitlines() breaks a line at U+0085, so a reader that splits the export
with it cuts a record in two. Both answers go through context.parse_bulk_read
and meet one literal: the record's title, whole.
"""
import json
import subprocess

from project_setup import a
from project_setup.contract.real_bd import bd
from project_setup.scripts import env_with_first_on_path, load_script

context = load_script("context")

TITLE = "Define\x85schema"


def title_read(answer):
    return [record["title"] for record in context.parse_bulk_read(answer)]


def test_the_fake_bd_answers_a_title_holding_a_next_line_character_raw(fake_bin, tmp_path):
    records = tmp_path / "records"
    records.write_bytes(
        (json.dumps(a.bead().with_id("rb-t1").with_title(TITLE).build(), ensure_ascii=False) + "\n").encode("utf-8")
    )

    done = subprocess.run(
        ["bd", "export"],
        env=env_with_first_on_path(fake_bin, BD_FAKE_RECORDS=str(records)),
        capture_output=True, text=True,
    )

    assert title_read(done.stdout) == [TITLE]


def test_a_real_bd_answers_a_title_holding_a_next_line_character_raw(real_bd_dir):
    bd(real_bd_dir, "create", "--silent", TITLE)

    answer = bd(real_bd_dir, "export")

    assert title_read(answer) == [TITLE]
