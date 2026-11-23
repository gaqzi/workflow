"""Sociable: cli.main with bd and the page store replaced by hand-written fakes.

main parses the arguments, resolves the period from the store's page names,
reads bd, builds the pile, renders the page and writes ONE page. Every
answer comes from the test: the fakes have no defaults, and a collaborator the
case never reaches raises when it is touched (`unreachable`).

The one read-back of a collaborator: the written page is read from the fake
store's files. The page is main's only effect and main returns just an exit
status, so no output carries it; the store's files are that effect's record.
"""

import io
from dataclasses import dataclass, replace
from pathlib import Path

import pytest
import wr
from weekly_review.cli import main
from wr_resources import FakeBd, FakeStore, refusal

ROOT = Path("/srv/weekly")
EARLIER = "2026-11-16T0700Z_2026-11-23T0500Z.md"
NOV9_WEEK = "2026-11-09T0000Z_2026-11-16T0000Z.md"

DEFAULT_PAGE = (
    "# Review 2026-11-16T0700Z to 2026-11-23T0700Z\n"
    "\n"
    "## Waiting on you\n"
    "\n"
    "### Feedback to triage\n"
    'zebra: 1 (oldest wf-q7 "Distinct title", 2026-11-04)\n'
    "\n"
    "### Awaiting use\n"
    "none\n"
    "\n"
    "## Your decisions\n"
    "\n"
    "Nothing to decide.\n"
)

NOV9_PAGE = DEFAULT_PAGE.replace(
    "2026-11-16T0700Z to 2026-11-23T0700Z", "2026-11-09T0000Z to 2026-11-16T0000Z"
)


@dataclass(frozen=True)
class Run:
    exit_code: int
    stdout: str
    stderr: str
    pages: dict


def run(**overrides):
    """What main leaves behind by default: the first run's page, nothing said."""
    return replace(
        Run(
            exit_code=0,
            stdout="",
            stderr="",
            pages={"2026-11-16T0700Z_2026-11-23T0700Z.md": DEFAULT_PAGE},
        ),
        **overrides,
    )


def zebra_bead():
    return (
        wr.bead()
        .with_id("wf-q7")
        .with_title("Distinct title")
        .with_labels("feedback", "triage", "area:zebra")
        .with_created_at("2026-11-04T09:00:00Z")
    )


def invocation(**overrides):
    return {
        "argv": [],
        "now": wr.NOW,
        "bd": FakeBd.answering([zebra_bead().build()]),
        "store": FakeStore.holding({}),
        "root": ROOT,
        **overrides,
    }


def observed(**overrides):
    call = invocation(**overrides)
    out, err = io.StringIO(), io.StringIO()
    code = main(
        call["argv"],
        now=call["now"],
        bd=call["bd"],
        store=call["store"],
        out=out,
        err=err,
        root=call["root"],
    )
    return Run(code, out.getvalue(), err.getvalue(), dict(call["store"].files))


def written_names(done):
    return sorted(n for n, text in done.pages.items() if text != "earlier")


def test_a_run_with_every_collaborator_answering_writes_the_page_and_says_nothing():
    assert observed() == run()


@pytest.mark.parametrize(
    "argv, files, name",
    [
        pytest.param(
            [],
            {EARLIER: "earlier"},
            "2026-11-23T0500Z_2026-11-23T0700Z.md",
            id="a run starts where the previous run ended",
        ),
        pytest.param(
            [],
            {},
            "2026-11-16T0700Z_2026-11-23T0700Z.md",
            id="the first run covers the last 7 days",
        ),
        pytest.param(
            ["--from", "2026-11-09", "--to", "2026-11-15"],
            {},
            NOV9_WEEK,
            id="an explicit range",
        ),
        pytest.param(
            [],
            {EARLIER: "earlier", "2026-11-01T0000Z_2026-11-08T0000Z.md": "earlier"},
            "2026-11-23T0500Z_2026-11-23T0700Z.md",
            id="an explicit range does not move the start of the next default run",
        ),
    ],
)
def test_one_page_is_written_named_for_the_period_the_store_and_the_arguments_give(
    argv, files, name
):
    done = observed(argv=argv, store=FakeStore.holding(files))

    assert written_names(done) == [name]


def test_a_second_run_over_the_same_range_replaces_the_page():
    done = observed(
        argv=["--from", "2026-11-09", "--to", "2026-11-15"],
        store=FakeStore.holding({NOV9_WEEK: "old"}),
    )

    assert done == run(pages={NOV9_WEEK: NOV9_PAGE})


@pytest.mark.parametrize(
    "argv, message",
    [
        pytest.param(
            ["--from", "2026-11-15", "--to", "2026-11-09"],
            "--to 2026-11-09 is before --from 2026-11-15",
            id="an end before the start",
        ),
        pytest.param(
            ["--from", "2026-11-24"],
            "--from 2026-11-24 is in the future",
            id="a start in the future",
        ),
        pytest.param(["--to", "2026-11-15"], "--to needs --from", id="an end alone"),
        pytest.param(
            ["--from", "2026-13-01"],
            "--from must be a date like 2026-11-09, got 2026-13-01",
            id="a start that is not a date",
        ),
    ],
)
def test_a_range_that_cannot_be_reviewed_is_refused_and_nothing_is_written(
    argv, message
):
    done = observed(
        argv=argv,
        bd=FakeBd.unreachable(),
        store=FakeStore.holding({EARLIER: "earlier"}),
    )

    assert done == run(
        exit_code=2, stderr=f"weekly-review: {message}\n", pages={EARLIER: "earlier"}
    )


def test_a_bd_that_cannot_be_read_is_refused_and_nothing_is_written():
    done = observed(
        bd=FakeBd.refusing(refusal("bd export failed with exit code 1", 1)),
        store=FakeStore.holding({EARLIER: "earlier"}),
    )

    assert done == run(
        exit_code=1,
        stderr="weekly-review: bd export failed with exit code 1\n",
        pages={EARLIER: "earlier"},
    )


def test_a_bead_without_a_usable_time_is_refused_and_nothing_is_written():
    done = observed(
        bd=FakeBd.answering([zebra_bead().without("created_at").build()]),
        store=FakeStore.holding({EARLIER: "earlier"}),
    )

    assert done == run(
        exit_code=1,
        stderr="weekly-review: bead wf-q7 has no usable created_at\n",
        pages={EARLIER: "earlier"},
    )


def test_the_waiting_pile_is_the_state_at_the_run_whatever_the_period():
    done = observed(
        argv=["--from", "2026-11-09", "--to", "2026-11-15"],
        bd=FakeBd.answering(
            [zebra_bead().with_created_at("2026-11-20T09:00:00Z").build()]
        ),
    )

    assert done == run(pages={NOV9_WEEK: NOV9_PAGE.replace("2026-11-04", "2026-11-20")})


def test_help_prints_the_crontab_line_with_the_repo_root_and_does_nothing_else():
    done = observed(
        argv=["--help"], bd=FakeBd.unreachable(), store=FakeStore.unreachable()
    )

    assert done == run(
        stdout="Run weekly from crontab:\n0 7 * * 1 cd /srv/weekly && script/weekly-review\n",
        pages={},
    )


def test_help_shell_quotes_a_repo_root_that_contains_a_space():
    done = observed(
        argv=["--help"],
        root=Path("/srv/my weekly"),
        bd=FakeBd.unreachable(),
        store=FakeStore.unreachable(),
    )

    assert done == run(
        stdout="Run weekly from crontab:\n0 7 * * 1 cd '/srv/my weekly' && script/weekly-review\n",
        pages={},
    )
