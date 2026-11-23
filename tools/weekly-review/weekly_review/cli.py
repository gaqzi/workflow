"""The coordinator: reads the arguments, the pages, bd and the transcripts, then writes one page and its labels."""

import shlex
import sys
from datetime import datetime, timezone
from pathlib import Path

from .accepted import (
    accepted_groups,
    accepted_proposals,
    lead_line,
    render_accepted,
)
from .asks import Previous, landed_stories, own_project, render_asks
from .beads import Bd
from .decisions import render_decisions, reword_proposal
from .labels import classify, parse_sidecar, sidecar_rows, sidecar_text
from .loaded import changed_rules
from .loaded_section import render_loaded
from .model import Claude
from .page import render_page
from .period import (
    labels_name,
    labels_sidecars,
    page_name,
    parse_args,
    previous_run,
    resolve_period,
)
from .phrases import load_phrases, phrase_hits
from .pile import waiting_pile
from .reach import changed_rows, reach_line
from .repo import Repo
from .sayback import say_back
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


def history_rows(store, names, own_name):
    """Rows of every other readable sidecar, their starts, and the unreadable paths."""
    rows, starts, skipped = [], [], []
    for begin, name in labels_sidecars(names):
        if name == own_name:
            continue
        try:
            rows += parse_sidecar(store.read_text(name))
        except (OSError, ValueError):
            skipped.append((PAGES_DIR / name).as_posix())
        else:
            starts.append(begin)
    return rows, starts, skipped


def skill_loads_by_path(rows, transcripts):
    return {
        path: transcripts.skill_loads(path)
        for path in sorted({row["path"] for row in changed_rows(rows)})
    }


def loaded_texts(start, end, texts, model, rows, transcripts, phrases):
    """The "## Loaded texts" section and the proposals the losing phrases make."""
    changes = texts.changes(start, end)
    said, not_said = say_back(changed_rules(changes.files, start, end), model)
    hits = phrase_hits(texts.texts(), phrases)
    reach = reach_line(rows, skill_loads_by_path(rows, transcripts))
    section = render_loaded(changes.touched, said, not_said, hits, reach)
    return section, [reword_proposal(hit) for hit in hits]


def review(args, now, bd, store, transcripts, texts, model, root):
    phrases = load_phrases()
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
    loaded, proposals = loaded_texts(
        start, end, texts, model, rows, transcripts, phrases
    )
    older, starts, skipped = history_rows(store, names, labels_name(start, end))
    groups = accepted_groups(rows + older, end)
    lead = lead_line(min([start, *starts]), end)
    accepted = render_accepted(groups, skipped, lead)
    proposals += accepted_proposals(groups)
    page = render_page(
        start, end, pile, asks, accepted, loaded, render_decisions(proposals)
    )
    files = {
        page_name(start, end): page,
        labels_name(start, end): sidecar_text(rows),
    }
    try:
        store.write_files(files)
    except OSError as err:
        raise Refusal(f"cannot write the page: {err}", 1) from err


def main(argv, now, bd, store, transcripts, texts, model, out, err, root):
    try:
        args = parse_args(argv)
        if args.help:
            out.write(help_text(root))
        else:
            review(args, now, bd, store, transcripts, texts, model, root)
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
        texts=Repo(root),
        model=Claude(),
        out=sys.stdout,
        err=sys.stderr,
        root=root,
    )
