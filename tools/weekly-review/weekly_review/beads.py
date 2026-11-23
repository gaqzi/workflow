"""Every bead, from one `bd export`; the reading follows script/context."""

import json
import subprocess

from .shape import Refusal

EXCERPT_LIMIT = 200


def one_line(text):
    return " ".join(text.split())


def failure_message(code, stderr):
    message = f"bd export failed with exit code {code}"
    detail = one_line(stderr.decode("utf-8", errors="replace"))[:EXCERPT_LIMIT]
    return f"{message}: {detail}" if detail else message


def not_records(line_number, line):
    excerpt = one_line(line)[:EXCERPT_LIMIT]
    return Refusal(f"bd did not return bead records: line {line_number}: {excerpt}", 1)


def parse_records(text):
    records = []
    # Split on "\n" only: bd export writes U+0085 raw inside JSON strings.
    for line_number, line in enumerate(text.split("\n"), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except ValueError:
            raise not_records(line_number, line) from None
        if not isinstance(record, dict) or not isinstance(record.get("id"), str):
            raise not_records(line_number, line)
        records.append(record)
    return records


def read_records(run=subprocess.run):
    try:
        done = run(["bd", "export"], capture_output=True, check=False)
    except OSError as err:
        raise Refusal(f"cannot run bd: {err}", 1) from err
    if done.returncode != 0:
        raise Refusal(failure_message(done.returncode, done.stderr), 1)
    try:
        text = done.stdout.decode("utf-8")
    except UnicodeDecodeError:
        raise Refusal("bd output is not UTF-8", 1) from None
    return parse_records(text)


class Bd:
    """The real bd, as cli.main takes it."""

    def read_records(self):
        return read_records()
