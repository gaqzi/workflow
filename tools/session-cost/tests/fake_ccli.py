"""A fake ccli that answers only what the recorded v0.1.0 output shows.

Copied into a tmp bin dir as `ccli` by the fake_ccli fixture. It serves the
files in $FAKE_CCLI_DIR: show.json, log.json, unknown.err,
unknown.exit (the exit code alone). Anything else is refused, so a call
nobody recorded fails loudly.
"""

import json
import os
import sys
from pathlib import Path

UNKNOWN_REF = "zzzzzzzz"

data = Path(os.environ["FAKE_CCLI_DIR"])
args = sys.argv[1:]
session_id = json.loads((data / "show.json").read_text())["id"]

if args[:1] in (["show"], ["log"]) and args[2:] == ["--json"] and len(args) == 3:
    command, ref = args[0], args[1]
    if ref == UNKNOWN_REF:
        sys.stderr.write((data / "unknown.err").read_text())
        sys.exit(int((data / "unknown.exit").read_text()))
    served = session_id.startswith(ref) if command == "show" else ref == session_id
    if not served:
        sys.stderr.write("fake ccli: not recorded: " + " ".join(args) + "\n")
        sys.exit(64)
    sys.stdout.write((data / f"{command}.json").read_text())
else:
    sys.stderr.write("fake ccli: not recorded: " + " ".join(args) + "\n")
    sys.exit(64)
