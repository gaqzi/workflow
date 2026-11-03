"""PATH shims that fail one command, for the install failure tests."""

import os
import shutil


def command_failing_on(tmp_path, command, *globs):
    """An env whose PATH starts with a command that fails when any argument matches a glob and runs the real one otherwise."""
    shim = tmp_path / f"{command}-shim"
    shim.mkdir()
    (shim / command).write_text(
        "#!/bin/sh\n"
        f'for arg in "$@"; do case "$arg" in {"|".join(globs)}) exit 1;; esac; done\n'
        f"exec '{shutil.which(command)}' \"$@\"\n"
    )
    (shim / command).chmod(0o755)
    return {"PATH": f"{shim}:{os.environ['PATH']}"}


def commands_failing_on(tmp_path, *shims):
    """An env whose PATH starts with every given (command, globs) shim, each failing on its globs."""
    dirs = [
        command_failing_on(tmp_path, command, *globs)["PATH"].split(":")[0]
        for command, globs in shims
    ]
    return {"PATH": ":".join([*dirs, os.environ["PATH"]])}

