"""The bulk read (`bd export`) answers the same record from the fake and from real bd."""
import json
import os
import subprocess

from project_setup import a
from project_setup.scripts import env_with_first_on_path

D2_AS_READ = {
    "_type": "issue",
    "id": "D2",
    "title": "Old decision",
    "description": "o",
    "status": "closed",
    "priority": 2,
    "issue_type": "decision",
    "owner": "OWNER",
    "created_at": "TIME",
    "created_by": "AUTHOR",
    "updated_at": "TIME",
    "closed_at": "TIME",
    "close_reason": "accepted",
    "labels": ["area:api"],
    "dependencies": [
        {
            "issue_id": "D2",
            "depends_on_id": "D1",
            "type": "supersedes",
            "created_at": "TIME",
            "created_by": "AUTHOR",
            "metadata": "{}",
        }
    ],
    "dependency_count": 0,
    "dependent_count": 0,
    "comment_count": 0,
}

TIME_KEYS = ("created_at", "updated_at", "closed_at")
PEOPLE = {"owner": "OWNER", "created_by": "AUTHOR"}


def normalised(record, ids):
    def walk(value):
        if isinstance(value, dict):
            return {k: scrub(k, walk(v)) for k, v in value.items()}
        if isinstance(value, list):
            return [walk(v) for v in value]
        return ids.get(value, value) if isinstance(value, str) else value

    def scrub(key, value):
        if key in TIME_KEYS:
            return "TIME"
        return PEOPLE.get(key, value)

    return walk(record)


def read_by_id(answer, id):
    records = [json.loads(line) for line in answer.splitlines() if line.strip()]
    return next(r for r in records if r["id"] == id)


def bd(real_bd_dir, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("BEADS_")}
    done = subprocess.run(
        ["bd", *args], cwd=real_bd_dir, env=env,
        capture_output=True, text=True, check=True,
    )
    return done.stdout


def test_the_fake_bd_answers_decision_d2_closed_accepted_and_superseded_by_d1(fake_bin, tmp_path):
    d1 = a.decision().with_id("rb-d1").with_title("New decision")
    d2 = (
        a.decision().with_id("rb-d2").with_title("Old decision").with_description("o")
        .accepted().superseded_by("rb-d1")
    )
    records = tmp_path / "records"
    records.write_text(a.jsonl(d1.build(), d2.build()))

    done = subprocess.run(
        ["bd", "export"],
        env=env_with_first_on_path(fake_bin, BD_FAKE_RECORDS=str(records)),
        capture_output=True, text=True,
    )

    assert normalised(read_by_id(done.stdout, "rb-d2"), {"rb-d1": "D1", "rb-d2": "D2"}) == D2_AS_READ


def test_a_real_bd_answers_decision_d2_closed_accepted_and_superseded_by_d1(real_bd_dir):
    create = ["create", "--type", "decision", "--silent"]
    d1 = bd(real_bd_dir, *create, "New decision", "--labels", "area:api", "--description", "n").splitlines()[-1]
    d2 = bd(real_bd_dir, *create, "Old decision", "--labels", "area:api", "--description", "o").splitlines()[-1]
    bd(real_bd_dir, "close", d2, "--reason", "accepted")
    bd(real_bd_dir, "supersede", d2, "--with", d1)

    answer = bd(real_bd_dir, "export")

    assert normalised(read_by_id(answer, d2), {d1: "D1", d2: "D2"}) == D2_AS_READ
