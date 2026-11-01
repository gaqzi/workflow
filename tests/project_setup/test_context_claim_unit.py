"""Solitary unit tests of the claim half of script/context.

bead_arguments turns what follows `script/context` for a bead into
(bead id, claim flag), the flag in either position; claim_command is the
argv of the one write, with the id after `--` so an id can never be read
as a flag. Argument validation is another story and is not tested here.
"""
import pytest

from project_setup.scripts import load_script

context = load_script("context")

ARGUMENTS = [
    ("the id alone", ["wf-1"], ("wf-1", False)),
    ("the id then --claim", ["wf-1", "--claim"], ("wf-1", True)),
    ("--claim then the id", ["--claim", "wf-1"], ("wf-1", True)),
]


@pytest.mark.parametrize("name, argv_tail, expected", ARGUMENTS, ids=[c[0] for c in ARGUMENTS])
def test_the_bead_arguments_are_the_id_and_whether_to_claim(name, argv_tail, expected):
    assert context.bead_arguments(argv_tail) == expected


def test_the_claim_command_updates_the_bead_with_the_id_after_the_option_terminator():
    assert context.claim_command("wf-1") == ["bd", "update", "--claim", "--", "wf-1"]
