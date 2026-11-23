"""The one model call: `claude -p --model sonnet`, the prompt on stdin."""

import subprocess

# No tools and no ambient config: the prompt holds transcript text that may
# carry injected instructions.
COMMAND = [
    "claude",
    "-p",
    "--model",
    "sonnet",
    "--tools",
    "",
    "--strict-mcp-config",
    "--setting-sources",
    "",
    "--no-session-persistence",
]


class ModelFailed(Exception):
    """The model call did not produce an answer."""


class Claude:
    def __init__(self, run=subprocess.run):
        self._run = run

    def answer(self, prompt):
        try:
            done = self._run(
                COMMAND,
                input=prompt,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
        except OSError as err:
            raise ModelFailed(f"cannot run claude: {err}") from err
        if done.returncode != 0:
            raise ModelFailed(f"claude failed with exit code {done.returncode}")
        return done.stdout
