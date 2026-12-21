"""Solitary unit tests of the flake guard's decision in script/context and script/decisions.

flake_guard_decision(flake_text, shell, has_nix, rerun) says what the script
does first: "run", "marker", "nix", "loop" or "rerun". Literals in, literals
out; rerun says the re-run sentinel is already set. The order is: no
flake.nix is "run"; marker lines that are not exactly one distinct value are
"marker"; a shell equal to that value is "run"; no nix is "nix"; a set
sentinel is "loop"; else "rerun". A marker line is leading spaces or tabs, then exactly
FLAKE_DEV_SHELL = "<name>"; with a non-empty name, trailing text allowed.
The wiring (exit codes, messages, the nix call) is proved in
test_flake_guard_scripts_blackbox.py.
"""

import pytest

from project_setup.scripts import load_script

DECISION = {
    name: load_script(name).flake_guard_decision for name in ("context", "decisions")
}
MARKER = 'FLAKE_DEV_SHELL = "demo";\n'


@pytest.fixture(params=sorted(DECISION))
def decide(request):
    return DECISION[request.param]


@pytest.mark.parametrize(
    "flake_text, shell, has_nix, rerun, want",
    [
        (None, None, False, False, "run"),
        (MARKER, "demo", False, False, "run"),
        (MARKER, None, False, False, "nix"),
        (MARKER, "other", False, False, "nix"),
        (MARKER, None, True, False, "rerun"),
        (MARKER, "other", True, False, "rerun"),
        ("{ }\n", "demo", True, False, "marker"),
        (MARKER + 'FLAKE_DEV_SHELL = "two";\n', "demo", True, False, "marker"),
        (MARKER + MARKER, "demo", False, False, "run"),
        (None, None, True, True, "run"),
        ("{ }\n", "demo", True, True, "marker"),
        (MARKER, "demo", True, True, "run"),
        (MARKER, None, False, True, "nix"),
        (MARKER, None, True, True, "loop"),
        (MARKER, "other", True, True, "loop"),
    ],
    ids=[
        "no flake.nix runs",
        "matching shell runs",
        "unset shell without nix is nix",
        "other shell without nix is nix",
        "unset shell with nix reruns",
        "other shell with nix reruns",
        "no marker is marker",
        "two values is marker",
        "one value twice is one marker",
        "no flake.nix runs with the sentinel set",
        "no marker is marker with the sentinel set",
        "matching shell runs with the sentinel set",
        "no nix is nix before the sentinel",
        "unset shell with the sentinel set loops",
        "other shell with the sentinel set loops",
    ],
)
def test_order(decide, flake_text, shell, has_nix, rerun, want):
    got = decide(flake_text, shell, has_nix, rerun)

    assert got == want, "expected the decision for this step of the order"


@pytest.mark.parametrize(
    "flake_text, want",
    [
        ('  FLAKE_DEV_SHELL = "demo";\n', "run"),
        ('\t\tFLAKE_DEV_SHELL = "demo";\n', "run"),
        ('FLAKE_DEV_SHELL = "demo"; # the shell\n', "run"),
        ('# FLAKE_DEV_SHELL = "demo";\n', "marker"),
        ('FLAKE_DEV_SHELL = "";\n', "marker"),
        ('FLAKE_DEV_SHELL = "demo"\n', "marker"),
        ('FLAKE_DEV_SHELL="demo";\n', "marker"),
        ("FLAKE_DEV_SHELL = demo;\n", "marker"),
        ('x FLAKE_DEV_SHELL = "demo";\n', "marker"),
    ],
    ids=[
        "leading spaces",
        "leading tabs",
        "trailing text",
        "comment is no marker",
        "empty name",
        "no semicolon",
        "no spaces around equals",
        "unquoted name",
        "text before the marker",
    ],
)
def test_marker_definition(decide, flake_text, want):
    got = decide(flake_text, "demo", True, False)

    assert got == want, "expected this line to be a marker or not"
