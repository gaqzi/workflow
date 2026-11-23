"""The study files are copied byte for byte, so each is pinned by its sha256.

The digests are literals taken from the originals in
tmp/judgement-review-2026-11/, which worktrees do not hold. Later stories
adapt these files and change the digests on purpose.
"""

import hashlib
from pathlib import Path

import pytest

STUDY = Path(__file__).resolve().parents[1] / "study"


@pytest.mark.parametrize(
    "name, digest",
    [
        pytest.param(
            "chats/extract.py",
            "46b32cd4804480f800ebac77a102bde1d7ef68ce64822637ae033222377b487d",
            id="chats/extract.py",
        ),
        pytest.param(
            "chats/mkbatches.py",
            "601d63e8c00a46a6c3049b9168c13c2097cadfac188bff53e46fdd076b6cead9",
            id="chats/mkbatches.py",
        ),
        pytest.param(
            "chats/rubric.md",
            "8048603aeefadd3808103be3fe3b8e1c1e73c54449e7afc68bac8a82a38b2a56",
            id="chats/rubric.md",
        ),
        pytest.param(
            "chats/analyze.py",
            "9864ac863a230a836796ffb339c1c55c4d391ca2c3b9da0c2dfe17816e2f472d",
            id="chats/analyze.py",
        ),
        pytest.param(
            "reach.py",
            "8e2433f24854febd5d4d7c006b05e32e5055e5751c21453df5caed11611e6e30",
            id="reach.py",
        ),
    ],
)
def test_a_study_file_is_the_byte_for_byte_copy(name, digest):
    assert hashlib.sha256((STUDY / name).read_bytes()).hexdigest() == digest
