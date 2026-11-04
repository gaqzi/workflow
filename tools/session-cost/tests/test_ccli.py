"""ccli.failure_message: what the Refusal says when ccli exits non-zero (solitary, pure)."""

import pytest
from session_cost import ccli


def failure(**overrides):
    return {
        "command": ["ccli", "show", "abc", "--json"],
        "returncode": 3,
        "stderr": "no such session: abc\n",
        **overrides,
    }


def test_a_failure_with_stderr_text_reads_as_that_text_without_its_trailing_newline():
    got = ccli.failure_message(**failure())

    assert got == "no such session: abc"


@pytest.mark.parametrize(
    "stderr",
    [
        pytest.param("", id="stderr is empty"),
        pytest.param("\n", id="stderr is only a newline"),
        pytest.param("  \t\n", id="stderr is only whitespace"),
    ],
)
def test_a_failure_with_blank_stderr_names_the_command_and_exit_code(stderr):
    got = ccli.failure_message(**failure(stderr=stderr))

    assert got == "ccli show abc --json exited 3 with no message"


def test_the_exit_code_in_the_message_is_the_one_ccli_returned():
    got = ccli.failure_message(
        **failure(command=["ccli", "log", "xyz", "--json"], returncode=127, stderr="")
    )

    assert got == "ccli log xyz --json exited 127 with no message"
