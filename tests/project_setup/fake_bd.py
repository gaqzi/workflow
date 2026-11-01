"""A stand-in for `bd` that answers only the calls the contract suite covers.

The conftest installs this file's source as an executable named `bd`.
BD_FAKE_RECORDS names a file whose bytes are the answer of `bd export`.
BD_FAKE_FAIL, when set, makes a covered call print that text on stderr and
exit 1. Any call not in COVERED exits 97 and names itself on stderr.
"""
import os
import sys


def export():
    path = os.environ.get("BD_FAKE_RECORDS")
    if path:
        with open(path, "rb") as answer:
            sys.stdout.buffer.write(answer.read())
    return 0


COVERED = {("export",): export}


def main(argv):
    call = COVERED.get(tuple(argv))
    if call is None:
        sys.stderr.write("fake bd: call not covered by the contract: " + " ".join(argv) + "\n")
        return 97
    failure = os.environ.get("BD_FAKE_FAIL")
    if failure is not None:
        sys.stderr.write(failure + "\n")
        return 1
    return call()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
