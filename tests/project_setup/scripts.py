"""Where the project-setup scripts live, and how tests reach them."""
import importlib.util
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = REPO_ROOT / "workflow" / "skills" / "project-setup" / "src"
SCRIPT_PATH = SRC_DIR / "decisions.py"


def load_script(name):
    path = SRC_DIR / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"project_setup_src_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def env_with_first_on_path(bin_dir, **extra):
    return {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", **extra}
