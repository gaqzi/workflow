"""Where the project-setup scripts live, and how tests reach them."""
import importlib.util
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = REPO_ROOT / "workflow" / "skills" / "project-setup" / "src"


def script_path(name):
    return SRC_DIR / f"{name}.py"


def env_without_beads():
    return {k: v for k, v in os.environ.items() if not k.startswith("BEADS_")}


def load_script(name):
    path = script_path(name)
    spec = importlib.util.spec_from_file_location(f"project_setup_src_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def env_with_first_on_path(bin_dir, **extra):
    return {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", **extra}
