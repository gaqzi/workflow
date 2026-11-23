"""The builder namespace `wr`: the weekly-review suite's model of its inputs.

Named `wr`, not `a`, because tools/session-cost/tests already owns the package
`a` on the same pytest pythonpath. One module per noun, re-exported here:

    wr.bead()          a bead record as `bd export` writes it
    wr.pile()          the waiting pile as pile.waiting_pile returns it
    wr.area_row()      one feedback row of the pile
    wr.awaiting_row()  one awaiting-use row of the pile
    wr.args()          parsed command-line arguments
    wr.point()         a decision point as transcripts.number returns it
    wr.answer()        one label as the model answers it
    wr.sidecar_row()   one row of the labels sidecar
    wr.unlabelled_row()  a sidecar row the model did not label
    wr.accepted_row()  a sidecar row of an ask whose recommendation was accepted
    wr.accepted_asks(n)  n such rows, one per line
    wr.group()         an accepted.Group, the listed asks of one category
    wr.utc(...)       an aware UTC datetime
    wr.NOW             2026-11-23 07:00 UTC, the story's background time
"""

from .accepted_state import accepted_asks, accepted_row, group
from .args_state import args
from .bead_builder import bead
from .clock import NOW, utc
from .label_state import answer, point, sidecar_row, unlabelled_row
from .pile_state import area_row, awaiting_row, pile

__all__ = [
    "NOW",
    "accepted_asks",
    "accepted_row",
    "answer",
    "area_row",
    "args",
    "awaiting_row",
    "bead",
    "group",
    "pile",
    "point",
    "sidecar_row",
    "unlabelled_row",
    "utc",
]
