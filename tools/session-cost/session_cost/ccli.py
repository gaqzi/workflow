"""The only module that runs a subprocess: ccli, with the environment unchanged."""

import json
import subprocess

from session_cost.shape import Refusal


def show(ref):
    return _run(["show", ref, "--json"])


def log(session_id):
    return _run(["log", session_id, "--json"])


def _run(args):
    command = ["ccli", *args]
    try:
        done = subprocess.run(command, check=False, capture_output=True, text=True)
    except OSError as error:
        raise Refusal(f"cannot run {' '.join(command)}: {error}") from error
    if done.returncode != 0:
        raise Refusal(done.stderr.rstrip("\n"))
    try:
        return json.loads(done.stdout)
    except ValueError as error:
        raise Refusal(f"{' '.join(command)} printed invalid JSON: {error}") from error
