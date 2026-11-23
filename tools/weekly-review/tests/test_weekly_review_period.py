"""Solitary units: period.parse_args, period.resolve_period, period.page_name.

All pure: arguments in, value or Refusal out. `now` is passed in, and the
earlier pages are a list of names, so no clock and no directory is read.
"""

from datetime import date

import pytest
import wr
from weekly_review.period import (
    labels_name,
    labels_sidecars,
    page_name,
    parse_args,
    previous_run,
    resolve_period,
)
from weekly_review.shape import Refusal

EARLIER = "2026-11-16T0700Z_2026-11-23T0500Z.md"


def refused(call):
    with pytest.raises(Refusal) as caught:
        call()
    return caught.value.code, caught.value.message


def parsed(argv):
    return parse_args(argv)._asdict()


def test_no_arguments_parse_to_the_default():
    assert parsed([]) == wr.args()._asdict()


@pytest.mark.parametrize(
    "argv, want",
    [
        pytest.param(["--help"], wr.args(help=True), id="help is asked for"),
        pytest.param(
            ["--from", "2026-11-09"],
            wr.args(from_date=date(2026, 11, 9)),
            id="a start date is read",
        ),
        pytest.param(
            ["--from", "2026-11-09", "--to", "2026-11-15"],
            wr.args(from_date=date(2026, 11, 9), to_date=date(2026, 11, 15)),
            id="a start and an end date are read",
        ),
    ],
)
def test_arguments_are_parsed(argv, want):
    assert parsed(argv) == want._asdict()


@pytest.mark.parametrize(
    "argv, message",
    [
        pytest.param(
            ["--from", "2026-13-01"],
            "--from must be a date like 2026-11-09, got 2026-13-01",
            id="a start date with month 13 is refused",
        ),
        pytest.param(
            ["--from", "9 Nov"],
            "--from must be a date like 2026-11-09, got 9 Nov",
            id="a start date in words is refused",
        ),
        pytest.param(
            ["--from", "2026-11-09", "--to", "2026-02-30"],
            "--to must be a date like 2026-11-09, got 2026-02-30",
            id="an end date that does not exist is refused",
        ),
        pytest.param(
            ["--to", "2026-11-15"],
            "--to needs --from",
            id="an end date alone is refused",
        ),
        pytest.param(
            ["--from"], "--from needs a value", id="a start flag without a value"
        ),
        pytest.param(
            ["--from", "2026-11-09", "--to"],
            "--to needs a value",
            id="an end flag without a value",
        ),
        pytest.param(["--bogus"], "unknown argument --bogus", id="an unknown flag"),
        pytest.param(["extra"], "unknown argument extra", id="a stray word"),
    ],
)
def test_bad_arguments_are_refused_with_status_2(argv, message):
    assert refused(lambda: parse_args(argv)) == (2, message)


def test_the_default_period_starts_where_the_previous_run_ended():
    got = resolve_period(wr.args(), wr.NOW, [EARLIER])

    assert got == (wr.utc(2026, 11, 23, 5, 0), wr.NOW)


@pytest.mark.parametrize(
    "names, start",
    [
        pytest.param([], wr.utc(2026, 11, 16, 7, 0), id="a first run covers 7 days"),
        pytest.param(
            [EARLIER, "2026-11-01T0000Z_2026-11-08T0000Z.md"],
            wr.utc(2026, 11, 23, 5, 0),
            id="the page whose end is latest wins, an earlier explicit range does not move it",
        ),
        pytest.param(
            ["2026-11-01T0000Z_2026-11-08T0000Z.md", EARLIER],
            wr.utc(2026, 11, 23, 5, 0),
            id="the order of the names does not matter",
        ),
        pytest.param(
            [EARLIER, "2026-11-23T0600Z_2026-11-23T0650Z.labels.jsonl"],
            wr.utc(2026, 11, 23, 5, 0),
            id="a labels sidecar is not a page",
        ),
        pytest.param(
            [EARLIER, "notes.md", ".gitkeep", "2026-11-23T0600Z.md"],
            wr.utc(2026, 11, 23, 5, 0),
            id="files that are not pages are ignored",
        ),
    ],
)
def test_the_default_start_comes_from_the_pages_present(names, start):
    got = resolve_period(wr.args(), wr.NOW, names)

    assert got == (start, wr.NOW)


@pytest.mark.parametrize(
    "args, start, end",
    [
        pytest.param(
            wr.args(from_date=date(2026, 11, 9), to_date=date(2026, 11, 15)),
            wr.utc(2026, 11, 9),
            wr.utc(2026, 11, 16),
            id="the end day is included",
        ),
        pytest.param(
            wr.args(from_date=date(2026, 11, 15), to_date=date(2026, 11, 15)),
            wr.utc(2026, 11, 15),
            wr.utc(2026, 11, 16),
            id="one day is a period",
        ),
        pytest.param(
            wr.args(from_date=date(2026, 11, 9)),
            wr.utc(2026, 11, 9),
            wr.NOW,
            id="without an end the period ends now",
        ),
        pytest.param(
            wr.args(from_date=date(2026, 11, 23)),
            wr.utc(2026, 11, 23),
            wr.NOW,
            id="today as the start is not in the future",
        ),
    ],
)
def test_an_explicit_range_ignores_the_pages_present(args, start, end):
    got = resolve_period(args, wr.NOW, [EARLIER])

    assert got == (start, end)


@pytest.mark.parametrize(
    "args, message",
    [
        pytest.param(
            wr.args(from_date=date(2026, 11, 24)),
            "--from 2026-11-24 is in the future",
            id="a start after now",
        ),
        pytest.param(
            wr.args(from_date=date(2026, 11, 15), to_date=date(2026, 11, 9)),
            "--to 2026-11-09 is before --from 2026-11-15",
            id="an end before the start",
        ),
    ],
)
def test_a_range_that_cannot_be_reviewed_is_refused_with_status_2(args, message):
    assert refused(lambda: resolve_period(args, wr.NOW, [])) == (2, message)


def test_a_page_is_named_by_its_start_and_end():
    got = page_name(wr.utc(2026, 11, 16, 7, 0), wr.utc(2026, 11, 23, 7, 0))

    assert got == "2026-11-16T0700Z_2026-11-23T0700Z.md"


def test_the_labels_sidecar_is_named_by_the_pages_start_and_end():
    got = labels_name(wr.utc(2026, 11, 9), wr.utc(2026, 11, 16))

    assert got == "2026-11-09T0000Z_2026-11-16T0000Z.labels.jsonl"


NOV2_WEEK = "2026-11-02T0000Z_2026-11-09T0000Z.md"
OCT26_WEEK = "2026-10-26T0000Z_2026-11-02T0000Z.md"
NOV9_WEEK = "2026-11-09T0000Z_2026-11-16T0000Z.md"


def test_the_previous_run_is_the_page_that_ends_latest_before_the_start():
    got = previous_run([OCT26_WEEK, NOV2_WEEK], wr.utc(2026, 11, 16))

    assert got == ("2026-11-02T0000Z", "2026-11-09T0000Z")


@pytest.mark.parametrize(
    "names, start",
    [
        pytest.param([], wr.utc(2026, 11, 9), id="no page at all"),
        pytest.param(
            [NOV2_WEEK], wr.utc(2026, 11, 8), id="no page ends at or before the start"
        ),
        pytest.param(
            [NOV2_WEEK.replace(".md", ".labels.jsonl"), "notes.md"],
            wr.utc(2026, 11, 9),
            id="sidecars and other files are not pages",
        ),
    ],
)
def test_there_is_no_previous_run_when_no_page_qualifies(names, start):
    assert previous_run(names, start) is None


def test_a_page_ending_exactly_at_the_start_is_the_previous_run():
    got = previous_run([NOV2_WEEK], wr.utc(2026, 11, 9))

    assert got == ("2026-11-02T0000Z", "2026-11-09T0000Z")


def test_a_page_ending_after_the_start_is_not_the_previous_run():
    got = previous_run([OCT26_WEEK, NOV9_WEEK], wr.utc(2026, 11, 9))

    assert got == ("2026-10-26T0000Z", "2026-11-02T0000Z")


def test_pages_with_the_same_end_give_the_one_with_the_later_start():
    names = ["2026-10-26T0000Z_2026-11-09T0000Z.md", NOV2_WEEK]

    assert previous_run(names, wr.utc(2026, 11, 9)) == (
        "2026-11-02T0000Z",
        "2026-11-09T0000Z",
    )


def test_the_labels_sidecars_are_listed_by_start_then_name_and_pages_are_left_out():
    names = [
        "2026-11-09T0000Z_2026-11-16T0000Z.labels.jsonl",
        "2026-11-09T0000Z_2026-11-16T0000Z.md",
        "notes.labels.jsonl",
        "2026-11-02T0000Z_2026-11-09T0000Z.labels.jsonl",
        "2026-11-09T0000Z_2026-11-10T0000Z.labels.jsonl",
        "README.md",
    ]

    got = labels_sidecars(names)

    assert got == [
        (wr.utc(2026, 11, 2), "2026-11-02T0000Z_2026-11-09T0000Z.labels.jsonl"),
        (wr.utc(2026, 11, 9), "2026-11-09T0000Z_2026-11-10T0000Z.labels.jsonl"),
        (wr.utc(2026, 11, 9), "2026-11-09T0000Z_2026-11-16T0000Z.labels.jsonl"),
    ]


def test_no_names_give_no_sidecars():
    assert labels_sidecars([]) == []
