"""The suite's model of session-cost's data: one builder per noun.

`a.output()` is the wrapper's output model; `a.show()` and `a.log()` are the
ccli JSON it is built from. The defaults are the recorded session (S): two
human turns on claude-opus-5-5, the same numbers in both directions, so
`build_output(a.show().build(), a.log().build(), MODEL) == a.output().build()`.
"""

from a.ccli import log, log_turn, show, show_file, show_model
from a.output import MODEL, output, session, tokens, turn

__all__ = [
    "MODEL",
    "log",
    "log_turn",
    "output",
    "session",
    "show",
    "show_file",
    "show_model",
    "tokens",
    "turn",
]
