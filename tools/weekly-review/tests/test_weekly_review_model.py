"""Units: model.Claude, the one call of `claude -p --model sonnet` with tools, MCP, settings and session off.

The subprocess runner is passed in as `run` (like beads.read_records), so no
claude is started. The fake runner answers from the call it receives: its
stdout names the argv and the stdin text it was given, so the answer proves
the call. Whether the real claude honours that call is the contract test's
job (test_weekly_review_claude_contract.py).

Assumed shape of the runner call: `run(argv, input=<prompt str>, ...)` returning
an object with `returncode`, `stdout` (str) and `stderr` (str), as subprocess.run
does with text=True.
"""

from types import SimpleNamespace

import pytest
from weekly_review.model import Claude, ModelFailed


def echoing(argv, input=None, **kwargs):
    return SimpleNamespace(returncode=0, stdout=f"{argv} <- {input}", stderr="")


def exiting(code):
    def run(argv, input=None, **kwargs):
        return SimpleNamespace(returncode=code, stdout="", stderr="boom")

    return run


def missing(argv, input=None, **kwargs):
    raise FileNotFoundError(2, "No such file or directory: 'claude'")


def failed(call):
    with pytest.raises(ModelFailed) as caught:
        call()
    return str(caught.value)


def test_the_prompt_goes_to_claude_dash_p_with_the_sonnet_model_and_no_tools_on_stdin_and_stdout_is_the_answer():
    got = Claude(run=echoing).answer("the prompt")

    assert got == (
        "['claude', '-p', '--model', 'sonnet', '--tools', '', '--strict-mcp-config', "
        "'--setting-sources', '', '--no-session-persistence'] <- the prompt"
    )


def test_a_claude_that_exits_non_zero_fails_with_its_exit_code():
    assert failed(lambda: Claude(run=exiting(3)).answer("p")) == (
        "claude failed with exit code 3"
    )


def test_a_claude_that_cannot_start_fails_with_the_reason():
    assert failed(lambda: Claude(run=missing).answer("p")) == (
        "cannot run claude: [Errno 2] No such file or directory: 'claude'"
    )
