"""Mark a few unittest-based tests `slow`.

Each test below takes over 50 ms alone. The unittest files stay
pytest-free (the fixture-service test_app.py must run under plain
`python3 -m unittest`), so the marker is applied here at collection time
from an explicit list of (file, class, name) triples.
"""

import pytest

SLOW = {
    (
        "test_drive.py",
        "TestRunSessionFeeding",
        "test_no_turn_is_sent_before_a_result_follows_the_one_before",
    ),
    (
        "test_drive.py",
        "TestRunSessionUsage",
        "test_the_wakeup_marker_holds_the_commit_main_pointed_at",
    ),
    (
        "test_drive.py",
        "TestRunSessionUsage",
        "test_a_human_turn_marked_record_main_holds_the_commit_main_pointed_at",
    ),
    (
        "test_drive.py",
        "TestPrepareWorkspace",
        "test_a_dispatch_seed_becomes_an_untracked_dispatch_directory",
    ),
    (
        "test_drive.py",
        "TestPrepareWorkspace",
        "test_a_fixture_without_a_seed_has_no_dispatch_directory",
    ),
    ("test_drive.py", "TestMainHead", "test_a_repo_gives_the_commit_main_points_at"),
    ("test_app.py", "TestPing", "test_ping_answers_200_json_pong"),
    ("test_app.py", "TestPing", "test_unknown_path_answers_404"),
}


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config, items):
    keys = {
        (item.path.name, item.cls.__name__ if item.cls else None, item.name)
        for item in items
    }
    # A node id or -k selects part of a file, so an entry missing from it is no proof of staleness.
    whole_files = not config.option.keyword and not any("::" in a for a in config.args)
    collected = {key[0] for key in keys}
    stale = sorted(
        entry for entry in SLOW - keys if whole_files and entry[0] in collected
    )
    if stale:
        raise pytest.UsageError(
            "SLOW entries in evals/conftest.py match no collected test: "
            + ", ".join("::".join(map(str, entry)) for entry in stale)
        )
    for item in items:
        key = (item.path.name, item.cls.__name__ if item.cls else None, item.name)
        if key in SLOW:
            item.add_marker(pytest.mark.slow)
