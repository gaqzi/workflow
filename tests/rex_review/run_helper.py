#!/usr/bin/env python3
"""Runs the real review helper with a FakeTerminal, for the black-box tests.

The helper's own entry point builds RexTerminal. This launcher is the tests'
way to run the same code, through its main(), with the fake whose state file
is named by REVIEW_FAKE_STATE. It passes its own interpreter and path as the
helper's command, as the entry point does, so the tab command and vim's `end` call come back to the fake too.
The state root comes from REVIEW_TEST_STATE_ROOT, passed as main(root=...).
Production code has no hook for this.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rex_review.fake_terminal import FakeTerminal
from rex_review.scripts import load_helper


def run():
    helper = load_helper()
    terminal = FakeTerminal(os.environ["REVIEW_FAKE_STATE"])
    return helper.main(
        sys.argv[1:],
        dict(os.environ),
        terminal,
        helper_command=[sys.executable, str(Path(__file__).resolve())],
        out=sys.stdout,
        err=sys.stderr,
        root=Path(os.environ["REVIEW_TEST_STATE_ROOT"]),
    )


if __name__ == "__main__":
    sys.exit(run())
