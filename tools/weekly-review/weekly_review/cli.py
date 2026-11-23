"""The coordinator: reads the arguments, the pages, bd and the transcripts, then writes one page and its labels."""

import shlex
import sys
from datetime import datetime, timezone
from pathlib import Path

from .asks import Previous, landed_stories, own_project, render_asks
from .beads import Bd
from .labels import classify, parse_sidecar, sidecar_rows, sidecar_text
from .model import Claude
from .page import render_page
from .period import labels_name, page_name, parse_args, previous_run, resolve_period
from .pile import waiting_pile
from .shape import Refusal
from .store import PageStore
from .transcripts import Transcripts

PAGES_DIR = Path("tmp") / "weekly-review"


def help_text(root):
    return f"Run weekly from crontab:\n0 7 * * 1 cd {shlex.quote(str(root))} && script/weekly-review\n"


def previous_labels(store, names, start):
    """The previous run's period, sidecar path and rows; rows are None when unreadable."""
    found = previous_run(names, start)
    if found is None:
        return None
    begin, end = found
    name = f"{begin}_{end}.labels.jsonl"
    try:
        rows = parse_sidecar(store.read_text(name))
    except (OSError, ValueError):
        rows = None
    return Previous(f"{begin} to {end}", (PAGES_DIR / name).as_posix(), rows)


def review(args, now, bd, store, transcripts, model, root):
    names = store.page_names()
    start, end = resolve_period(args, now, names)
    records = bd.read_records()
    pile = waiting_pile(records, now)
    own = own_project(root)
    points = transcripts.read(start, end, own)
    answers, failures = classify(points, model)
    rows = sidecar_rows(points, answers)
    asks = render_asks(
        rows,
        landed_stories(records, start, end),
        own,
        previous_labels(store, names, start),
        failures,
    )
    files = {
        page_name(start, end): render_page(start, end, pile, asks),
        labels_name(start, end): sidecar_text(rows),
    }
    try:
        store.write_files(files)
    except OSError as err:
        raise Refusal(f"cannot write the page: {err}", 1) from err


def main(argv, now, bd, store, transcripts, model, out, err, root):
    try:
        args = parse_args(argv)
        if args.help:
            out.write(help_text(root))
        else:
            review(args, now, bd, store, transcripts, model, root)
    except Refusal as refusal:
        err.write(f"weekly-review: {refusal.message}\n")
        return refusal.code
    return 0


def run(argv):
    root = Path.cwd()
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    return main(
        argv,
        now=now,
        bd=Bd(),
        store=PageStore(root / PAGES_DIR),
        transcripts=Transcripts(Path.home()),
        model=Claude(),
        out=sys.stdout,
        err=sys.stderr,
        root=root,
    )
