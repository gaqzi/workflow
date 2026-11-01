"""Where the project-setup scripts live, and how tests reach them."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO_ROOT / "workflow" / "skills" / "project-setup"


def release_dir():
    current = (SKILL_DIR / "releases" / "current").read_text().strip()
    return SKILL_DIR / "releases" / current


def script_path(name):
    if name == "decisions":
        return release_dir() / "files" / "script" / name
    return SKILL_DIR / "src" / f"{name}.py"


def env_without_beads():
    return {k: v for k, v in os.environ.items() if not k.startswith("BEADS_")}


def load_script(name):
    path = script_path(name)
    loader = importlib.machinery.SourceFileLoader(f"project_setup_src_{name}", str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def env_with_first_on_path(bin_dir, **extra):
    return {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", **extra}
