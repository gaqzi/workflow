"""The losing phrases and where they come back. Pure, but for loading the phrase file."""

from pathlib import Path
from typing import NamedTuple

from .shape import Refusal

WINNERS = {
    "C1": "majordomo",
    "C2": "commit-style",
    "S4": "decision wf-f8qc",
    "F2": "majordomo",
}


class Hit(NamedTuple):
    pair: str
    phrase: str
    path: str
    line: int


def parse_phrases(text):
    phrases = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        pair, tab, phrase = line.partition("\t")
        if not tab:
            raise Refusal(
                f"losing-phrases.txt line {number}: no tab between the pair and the phrase",
                1,
            )
        if pair not in WINNERS:
            raise Refusal(
                f"losing-phrases.txt line {number}: pair {pair} has no winner", 1
            )
        phrases.append((pair, phrase))
    return phrases


def load_phrases():
    path = Path(__file__).parent.parent / "losing-phrases.txt"
    return parse_phrases(path.read_text("utf-8"))


def winner(pair):
    return WINNERS[pair]


def phrase_hits(texts, phrases):
    hits = []
    for path in sorted(texts):
        text = texts[path]
        found = []
        for order, (pair, phrase) in enumerate(phrases):
            start = text.find(phrase)
            while start != -1:
                found.append((text.count("\n", 0, start) + 1, order, pair, phrase))
                start = text.find(phrase, start + 1)
        hits += [
            Hit(pair, phrase, path, line) for line, _, pair, phrase in sorted(found)
        ]
    return hits
