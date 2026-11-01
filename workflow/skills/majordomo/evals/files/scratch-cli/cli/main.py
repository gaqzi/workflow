import argparse
import json

from cli import output


def parse(argv):
    parser = argparse.ArgumentParser(prog="sync")
    parser.add_argument("--dry-run", action="store_true", help="show what would run")
    return parser.parse_args(argv)


def run(argv):
    args = parse(argv)
    with open("config.json", encoding="utf-8") as f:
        attempts = json.load(f)["retry"]["attempts"]
    lines = ["would sync"] if args.dry_run else ["synced"]
    return output.render(lines + ["attempts: %d" % attempts])
