"""Where the rex-review helper and its vim script live, and how tests reach them."""

import importlib.machinery
import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO_ROOT / "workflow" / "skills" / "rex-review"
HELPER_PATH = SKILL_DIR / "scripts" / "review"
VIM_SCRIPT_PATH = SKILL_DIR / "scripts" / "review.vim"


def load_helper():
    """Load the extensionless python helper as a module."""
    loader = importlib.machinery.SourceFileLoader("rex_review_helper", str(HELPER_PATH))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
