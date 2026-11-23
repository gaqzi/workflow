"""Black-box: script/weekly-review run as a process in a temp git repo against the fake bd.

Four cases, each driven through the real entry point, with bd the fake from
tests/project_setup/fake_bd.py (its covered `bd export` call):

- "a period is reviewed": the page and its labels sidecar (empty with no
  transcripts) exist, "## Your decisions" is last, exit 0 (the invariant test);
- "bd cannot be read": the refusal line, exit 1, and the pages directory
  exactly as it was;
- "the feedback pile is listed by area", run with --from and --to;
- "--help prints the crontab line", with the repo's resolved path as the root
  and nothing written.

The file is small because every other behaviour is tested in the lowest layer
that can see it. Argument parsing, the period rules, the page name and the
four refused ranges are period.py's solitary tests and, for what main does
with them (nothing written, status 2), cli.py's sociable test. The pile's
rules (ordering, no area, two areas, closed beads, ages, "none") are pile.py's
solitary tests. The page layout is page.py's. The default period, the second
run replacing a page, what --help prints and the order of reading are cli.py's
sociable test; only the root it prints, taken from the real working
directory, is proven here. bd's failure wording and unreadable output are beads.py's solitary
tests. The temp file and rename are store.py's tests against a real
directory. The copied study files are pinned by
test_weekly_review_study_files.py. All run in the slow set so that
script/test --full proves the wiring (decisions wf-38x, wf-ml0).
"""

from datetime import datetime, timedelta, timezone

import pytest
import wr
from wr_resources import Project

pytestmark = pytest.mark.slow

PERIOD_ARGS = ("--from", "2026-11-09", "--to", "2026-11-15")
PAGE = "2026-11-09T0000Z_2026-11-16T0000Z.md"
SIDECAR = "2026-11-09T0000Z_2026-11-16T0000Z.labels.jsonl"


def observed_review(project, done):
    page = project.pages()[PAGE]
    sections = [line for line in page.splitlines() if line.startswith("## ")]
    return {
        "exit_code": done.returncode,
        "stderr": done.stderr,
        "page_names": sorted(project.pages()),
        "last_section": sections[-1],
    }


def waiting_section(page):
    start = page.index("## Waiting on you\n") + len("## Waiting on you\n")
    return page[start : page.index("\n## ", start)].strip()


def test_a_period_is_reviewed(tmp_path):
    project = Project(tmp_path)
    project.export(wr.bead().build())

    done = project.run(*PERIOD_ARGS)

    assert observed_review(project, done) == {
        "exit_code": 0,
        "stderr": "",
        "page_names": [SIDECAR, PAGE],
        "last_section": "## Your decisions",
    }


def test_bd_cannot_be_read_and_the_pages_directory_is_as_it_was(tmp_path):
    project = Project(tmp_path)
    project.hold_page(PAGE, "old")

    done = project.run(*PERIOD_ARGS, bd_fails=True)

    assert (done.returncode, done.stderr, project.pages()) == (
        1,
        "weekly-review: bd export failed with exit code 1\n",
        {PAGE: "old"},
    )


def test_the_feedback_pile_is_listed_by_area(tmp_path):
    project = Project(tmp_path)
    twenty_days_and_an_hour_ago = datetime.now(timezone.utc) - timedelta(
        days=20, hours=1
    )
    project.export(
        wr.bead().build(),
        wr.bead()
        .with_id("wf-a2")
        .with_title("Shorter asks")
        .with_created_at("2026-11-10T09:00:00Z")
        .build(),
        wr.bead()
        .with_id("wf-a3")
        .with_title("Tidy")
        .with_labels("feedback", "triage", "area:dispatch")
        .with_created_at("2026-11-05T09:00:00Z")
        .build(),
        wr.bead()
        .with_id("wf-a4")
        .with_labels("feedback", "triage", "area:dispatch")
        .closed()
        .build(),
        wr.bead()
        .awaiting_use()
        .with_updated_at(twenty_days_and_an_hour_ago.strftime("%Y-%m-%dT%H:%M:%SZ"))
        .build(),
    )

    project.run(*PERIOD_ARGS)

    assert waiting_section(project.pages()[PAGE]).splitlines() == [
        "### Feedback to triage",
        'majordomo: 2 (oldest wf-a1 "Ask fewer", 2026-11-02)',
        'dispatch: 1 (oldest wf-a3 "Tidy", 2026-11-05)',
        "",
        "### Awaiting use",
        'awaiting use: wf-b1 "Commit freely", 20 days since updated',
    ]


def test_help_prints_the_crontab_line_with_the_repo_path_and_writes_nothing(tmp_path):
    project = Project(tmp_path)

    done = project.run("--help")

    assert (done.stdout, done.stderr, done.returncode, project.pages()) == (
        (
            "Run weekly from crontab:\n"
            f"0 7 * * 1 cd {project.root.resolve()} && script/weekly-review\n"
        ),
        "",
        0,
        {},
    )
