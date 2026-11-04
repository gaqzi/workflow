"""show <ref> [--json]: runs ccli, builds the model, then prints."""

import argparse
import json
import sys

from session_cost import ccli, model, render, transcript
from session_cost.shape import Refusal


def main(argv):
    args = _parser().parse_args(argv)
    try:
        output = _build(args.ref)
    except Refusal as refusal:
        print(refusal, file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(output, indent=2))
    else:
        sys.stdout.write(render.render(output))
    return 0


def _parser():
    parser = argparse.ArgumentParser(prog="session-cost")
    commands = parser.add_subparsers(dest="command", required=True)
    show = commands.add_parser("show")
    show.add_argument("ref")
    show.add_argument("--json", action="store_true")
    return parser


def _build(ref):
    show = ccli.show(ref)
    session_id = model.build_session(show)["id"]
    log = ccli.log(session_id)
    models = {
        t["path"]: transcript.model_of(t["path"], t["tokens"])
        for t in model.transcripts(show)
    }
    return model.build_output(show, log, models)
