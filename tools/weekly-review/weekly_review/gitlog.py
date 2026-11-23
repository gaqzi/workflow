"""Parsers of git's log and blame output, and the choice of commits for a period. Pure."""

from typing import NamedTuple


class Commit(NamedTuple):
    sha: str
    time: int
    files: list


def parse_log(text):
    commits = []
    for chunk in text.split("\x01")[1:]:
        head, *rest = chunk.split("\n")
        sha, time = head.split("\t")
        commits.append(Commit(sha, int(time), [line for line in rest if line]))
    return commits


def parse_blame(text):
    times, current = [], None
    for line in text.split("\n"):
        if line.startswith("\t"):
            times.append(current)
        elif line.startswith("committer-time "):
            current = int(line.split(" ", 1)[1])
    return times


def period_commits(commits, start, end):
    return [c for c in commits if start.timestamp() <= c.time < end.timestamp()]


def end_commit(commits, end):
    for commit in commits:
        if commit.time < end.timestamp():
            return commit
    return None
