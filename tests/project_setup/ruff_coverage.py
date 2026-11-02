"""Which Python scripts in script/ the files ruff checks leave out."""

import subprocess
import sys
from pathlib import Path, PurePosixPath

RUFF = Path(sys.executable).parent / "ruff"


def uncovered_scripts(scripts, ruff_files):
    """Paths of extensionless scripts with a python shebang that ruff does not list, sorted."""
    return sorted(
        path
        for path, first_line in scripts.items()
        if not PurePosixPath(path).suffix
        and first_line.startswith("#!")
        and "python" in first_line
        and path not in ruff_files
    )


def found_scripts(root):
    """Map 'script/<name>' to the first line of each file directly in root/script."""
    scripts = {}
    for path in sorted((Path(root) / "script").iterdir()):
        if path.is_file():
            with path.open(errors="replace") as handle:
                scripts[f"script/{path.name}"] = handle.readline().rstrip("\n")
    return scripts


def ruff_files(root):
    """Paths, relative to root, of the files the session's locked ruff would check there."""
    resolved_root = Path(root).resolve()
    done = subprocess.run(
        [str(RUFF), "check", "--show-files"],
        cwd=resolved_root,
        check=False,
        capture_output=True,
        text=True,
    )
    if done.returncode != 0:
        raise RuntimeError(
            f"ruff check --show-files failed in {resolved_root} "
            f"with exit {done.returncode}: {done.stderr.strip()}"
        )
    return [
        str((resolved_root / line).resolve().relative_to(resolved_root))
        for line in done.stdout.splitlines()
        if line.strip()
    ]
