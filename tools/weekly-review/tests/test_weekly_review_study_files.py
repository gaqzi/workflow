"""The study files still copied byte for byte are pinned by their sha256.

The digests are literals taken from the originals in
tmp/judgement-review-2026-11/, which worktrees do not hold. The rest of the
study's chats code was adapted into weekly_review/ and left study/.
"""

import hashlib
from pathlib import Path

import pytest

STUDY = Path(__file__).resolve().parents[1] / "study"


@pytest.mark.parametrize(
    "name, digest",
    [
        pytest.param(
            "reach.py",
            "8e2433f24854febd5d4d7c006b05e32e5055e5751c21453df5caed11611e6e30",
            id="reach.py",
        ),
    ],
)
def test_a_study_file_is_the_byte_for_byte_copy(name, digest):
    assert hashlib.sha256((STUDY / name).read_bytes()).hexdigest() == digest
