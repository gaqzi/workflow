"""git-filter-repo callbacks' work: replaces what the patterns match.

The patterns are term-patterns' output, in the file named by PUBLISH_PATTERNS,
matched on bytes ignoring ASCII case. Matches that overlap or touch, of one
pattern or of several, are replaced as one span.
"""

import functools
import os
import re
from pathlib import Path

REMOVED = b"***REMOVED***"


@functools.cache
def lookaheads():
    patterns = Path(os.environ["PUBLISH_PATTERNS"]).read_bytes().splitlines()
    # a lookahead consumes nothing, so matches that overlap are all found
    return [
        re.compile(b"(?=(" + pattern + b"))", re.IGNORECASE) for pattern in patterns
    ]


def merged_spans(data):
    spans = sorted(
        match.span(1) for regex in lookaheads() for match in regex.finditer(data)
    )
    merged = []
    for start, end in spans:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged


def redact(data):
    kept = []
    after_last = 0
    for start, end in merged_spans(data):
        kept.append(data[after_last:start])
        after_last = end
    kept.append(data[after_last:])
    return REMOVED.join(kept)


def redact_blob(blob):
    # as --replace-text does, leave binary data, a NUL byte early on, alone
    if b"\0" not in blob.data[:8192]:
        blob.data = redact(blob.data)
