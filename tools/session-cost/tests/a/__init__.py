"""The suite's model of session-cost's data: one builder per noun.

`a.output()` is the wrapper's output model; `a.show()` and `a.log()` are the
ccli JSON it is built from. The defaults are the recorded session (S): two
human turns on claude-opus-5-5, the same numbers in both directions, so
`build_output(a.show().build(), a.log().build(), a.models().build()) == a.output().build()`.
"""

from a.ccli import (
    IMPL_PATH,
    MAIN_PATH,
    TEST_PATH,
    log,
    log_turn,
    models,
    show,
    show_file,
    show_model,
)
from a.output import MODEL, SONNET, agent, output, session, tokens, turn

__all__ = [
    "IMPL_PATH",
    "MAIN_PATH",
    "MODEL",
    "SONNET",
    "TEST_PATH",
    "agent",
    "log",
    "log_turn",
    "models",
    "output",
    "session",
    "show",
    "show_file",
    "show_model",
    "tokens",
    "turn",
]
