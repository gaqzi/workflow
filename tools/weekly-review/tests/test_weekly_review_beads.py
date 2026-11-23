"""Solitary units: beads.read_records, with `run` injected.

read_records runs `bd export` through the `run` it is given and parses the
answer as script/context does. The injected run is a stand-in for
subprocess.run that answers bytes, as `capture_output=True` without `text`
does, so the unit touches no process.
"""

import json
import subprocess

import pytest
import wr
from weekly_review.beads import read_records
from weekly_review.shape import Refusal


class Run:
    """Answers `bd export` with what the test gives, and refuses any other call."""

    def __init__(self, answer):
        self._answer = answer

    @classmethod
    def exiting(cls, code, stdout, stderr):
        return cls(
            lambda: subprocess.CompletedProcess(
                ["bd", "export"], code, stdout=stdout, stderr=stderr
            )
        )

    @classmethod
    def failing_to_start(cls, error):
        def fail():
            raise error

        return cls(fail)

    def __call__(self, argv, *args, **kwargs):
        assert list(argv) == ["bd", "export"], f"unexpected call: {argv}"
        return self._answer()


def lines(*records):
    return "".join(json.dumps(r) + "\n" for r in records).encode("utf-8")


def refused(run):
    with pytest.raises(Refusal) as caught:
        read_records(run=run)
    return caught.value.code, caught.value.message


def test_the_records_bd_exports_are_returned_in_order():
    first, second = wr.bead().build(), wr.bead().awaiting_use().build()
    run = Run.exiting(0, lines(first, second), b"")

    assert read_records(run=run) == [first, second]


def test_blank_lines_are_skipped():
    record = wr.bead().build()
    run = Run.exiting(0, b"\n" + lines(record) + b"  \n\n", b"")

    assert read_records(run=run) == [record]


def test_a_raw_next_line_character_inside_a_string_does_not_split_the_record():
    record = wr.bead().with_title("one\u0085two").build()
    run = Run.exiting(0, json.dumps(record, ensure_ascii=False).encode() + b"\n", b"")

    assert read_records(run=run) == [record]


@pytest.mark.parametrize(
    "run, message",
    [
        pytest.param(
            Run.exiting(1, b"", b""),
            "bd export failed with exit code 1",
            id="a failure with nothing on stderr",
        ),
        pytest.param(
            Run.exiting(3, b"", b"Error: database locked\n"),
            "bd export failed with exit code 3: Error: database locked",
            id="a failure with a message on stderr",
        ),
        pytest.param(
            Run.failing_to_start(OSError("no such file")),
            "cannot run bd: no such file",
            id="bd cannot be started",
        ),
        pytest.param(
            Run.exiting(0, b"\xff\xfe", b""),
            "bd output is not UTF-8",
            id="output that is not UTF-8",
        ),
        pytest.param(
            Run.exiting(0, b'{"id": "wf-a1"}\nnot json\n', b""),
            "bd did not return bead records: line 2: not json",
            id="a line that is not JSON",
        ),
        pytest.param(
            Run.exiting(0, b'["wf-a1"]\n', b""),
            'bd did not return bead records: line 1: ["wf-a1"]',
            id="a line that is JSON but not a record",
        ),
    ],
)
def test_a_bd_that_cannot_be_read_is_refused_with_status_1(run, message):
    assert refused(run) == (1, message)
