"""Arguments and the review period: pure, `now` and the page names come in."""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta, timezone
from typing import NamedTuple

from .shape import Refusal

TIME_FORMAT = "%Y-%m-%dT%H%MZ"
PAGE_NAME = re.compile(r"(\d{4}-\d{2}-\d{2}T\d{4}Z)_(\d{4}-\d{2}-\d{2}T\d{4}Z)\.md")
LABELS_NAME = re.compile(
    r"(\d{4}-\d{2}-\d{2}T\d{4}Z)_\d{4}-\d{2}-\d{2}T\d{4}Z\.labels\.jsonl"
)
FIRST_RUN_DAYS = 7


class Args(NamedTuple):
    help: bool
    from_date: date | None
    to_date: date | None


def parse_date(flag, text):
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise Refusal(f"{flag} must be a date like 2026-11-09, got {text}", 2) from None


def parse_args(argv):
    help_asked, from_date, to_date = False, None, None
    rest = list(argv)
    while rest:
        flag = rest.pop(0)
        if flag == "--help":
            help_asked = True
        elif flag in ("--from", "--to"):
            if not rest:
                raise Refusal(f"{flag} needs a value", 2)
            value = parse_date(flag, rest.pop(0))
            if flag == "--from":
                from_date = value
            else:
                to_date = value
        else:
            raise Refusal(f"unknown argument {flag}", 2)
    if to_date is not None and from_date is None:
        raise Refusal("--to needs --from", 2)
    return Args(help_asked, from_date, to_date)


def midnight(day):
    return datetime.combine(day, time(), tzinfo=timezone.utc)


def previous_end(names):
    ends = [
        datetime.strptime(m.group(2), TIME_FORMAT).replace(tzinfo=timezone.utc)
        for m in map(PAGE_NAME.fullmatch, names)
        if m
    ]
    return max(ends, default=None)


def resolve_period(args, now, names):
    """The half-open [start, end) the run reviews."""
    if args.from_date is None:
        start = previous_end(names)
        if start is None:
            start = now - timedelta(days=FIRST_RUN_DAYS)
        return start, now
    start = midnight(args.from_date)
    if start > now:
        raise Refusal(f"--from {args.from_date.isoformat()} is in the future", 2)
    if args.to_date is None:
        return start, now
    if args.to_date < args.from_date:
        raise Refusal(
            f"--to {args.to_date.isoformat()} is before"
            f" --from {args.from_date.isoformat()}",
            2,
        )
    return start, midnight(args.to_date + timedelta(days=1))


def page_name(start, end):
    return f"{start.strftime(TIME_FORMAT)}_{end.strftime(TIME_FORMAT)}.md"


def labels_name(start, end):
    return f"{start.strftime(TIME_FORMAT)}_{end.strftime(TIME_FORMAT)}.labels.jsonl"


def previous_run(names, start):
    """The (start, end) texts of the page ending latest at or before `start`."""
    ended = [
        (end, begin)
        for begin, end in (m.groups() for m in map(PAGE_NAME.fullmatch, names) if m)
        if datetime.strptime(end, TIME_FORMAT).replace(tzinfo=timezone.utc) <= start
    ]
    if not ended:
        return None
    end, begin = max(ended)
    return begin, end


def labels_sidecars(names):
    """The (start, name) of each labels sidecar, ordered by start then name."""
    found = []
    for name in names:
        match = LABELS_NAME.fullmatch(name)
        if match:
            start = datetime.strptime(match.group(1), TIME_FORMAT)
            found.append((start.replace(tzinfo=timezone.utc), name))
    return sorted(found)
