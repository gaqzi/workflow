"""ccli's JSON as the wrapper reads it: show, log and their nested groups."""

from typing import ClassVar

from a.builder import Builder
from a.output import MODEL, Tokens

SESSION_TOKENS = Tokens(input=18, output=2937, cache_read=322300, cache_write=35426)


class ShowModel(Builder):
    DEFAULTS: ClassVar[dict] = {"name": MODEL, "tokens": SESSION_TOKENS.build()}

    def with_name(self, value):
        return self._with(name=value)

    def with_tokens(self, value):
        return self._with(tokens=value)


def show_model():
    return ShowModel()


class ShowFile(Builder):
    DEFAULTS: ClassVar[dict] = {
        "path": "/sessions/42c4bb07.jsonl",
        "kind": "main",
        "tokens": SESSION_TOKENS.build(),
    }

    def with_path(self, value):
        return self._with(path=value)

    def with_kind(self, value):
        return self._with(kind=value)

    def with_tokens(self, value):
        return self._with(tokens=value)


def show_file():
    return ShowFile()


class Show(Builder):
    DEFAULTS: ClassVar[dict] = {
        "id": "42c4bb07-92d9-4623-920b-16106dd84199",
        "title": "Whole-skill eval check for majordomo",
        "live": False,
        "by_model": [ShowModel().build()],
        "cost": {"usd": 0.65, "unlogged_usd": 0.25},
        "files": [ShowFile().build()],
    }

    def with_title(self, value):
        return self._with(title=value)

    def with_live(self, value):
        return self._with(live=value)

    def with_by_model(self, value):
        return self._with(by_model=value)

    def with_files(self, value):
        return self._with(files=value)


def show():
    return Show()


class LogTurn(Builder):
    DEFAULTS: ClassVar[dict] = {
        "seq": 1,
        "kind": "human",
        "headline": "Load workflow:majordomo. Goal: run the whole-skill eval",
        "tokens": Tokens().build(),
        "cost": 0.29,
    }

    def with_seq(self, value):
        return self._with(seq=value)

    def with_kind(self, value):
        return self._with(kind=value)

    def with_headline(self, value):
        return self._with(headline=value)

    def with_tokens(self, value):
        return self._with(tokens=value)

    def with_cost(self, value):
        return self._with(cost=value)

    def bead(self):
        return self._with(
            seq=2,
            headline="the evals are supposed to be run because of a bead",
            tokens=Tokens(
                input=10, output=2093, cache_read=184083, cache_write=4288
            ).build(),
            cost=0.11,
        )


def log_turn():
    return LogTurn()


class Log(Builder):
    DEFAULTS: ClassVar[dict] = {"turns": [LogTurn().build(), LogTurn().bead().build()]}

    def with_turns(self, value):
        return self._with(turns=value)


def log():
    return Log()
