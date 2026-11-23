"""The coordinator: reads the arguments, the pages and bd, then writes one page."""

import shlex
import sys
from datetime import datetime, timezone
from pathlib import Path

from .beads import Bd
from .page import render_page
from .period import page_name, parse_args, resolve_period
from .pile import waiting_pile
from .shape import Refusal
from .store import PageStore

PAGES_DIR = Path("tmp") / "weekly-review"


def help_text(root):
    return f"Run weekly from crontab:\n0 7 * * 1 cd {shlex.quote(str(root))} && script/weekly-review\n"


def review(args, now, bd, store):
    start, end = resolve_period(args, now, store.page_names())
    pile = waiting_pile(bd.read_records(), now)
    try:
        store.write_page(page_name(start, end), render_page(start, end, pile))
    except OSError as err:
        raise Refusal(f"cannot write the page: {err}", 1) from err


def main(argv, now, bd, store, out, err, root):
    try:
        args = parse_args(argv)
        if args.help:
            out.write(help_text(root))
        else:
            review(args, now, bd, store)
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
        out=sys.stdout,
        err=sys.stderr,
        root=root,
    )
