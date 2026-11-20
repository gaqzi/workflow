"""Resources and markers: the loaded helper, the `rex_review` marker, the real-rex skip."""

import os
from pathlib import Path

import pytest

from rex_review.scripts import load_helper

HERE = Path(__file__).parent


@pytest.fixture(scope="session")
def helper():
    """The helper module, loaded once; a missing helper fails every test that asks for it."""
    return load_helper()


def pytest_collection_modifyitems(items):
    # every case under this folder is marked `rex_review`, so
    # script/test --include=rex_review can select its slow ones; the hook
    # sees the whole session's items, so the path decides
    for item in items:
        if HERE in item.path.parents:
            item.add_marker(pytest.mark.rex_review)
    # cases that need the real rex tool never run unless asked for
    real_rex = os.environ.get("REX_REVIEW_REAL_REX") == "1"
    for item in items:
        if (
            HERE in item.path.parents
            and item.get_closest_marker("needs_rex")
            and not real_rex
        ):
            item.add_marker(
                pytest.mark.skip(reason="needs the real rex: set REX_REVIEW_REAL_REX=1")
            )
