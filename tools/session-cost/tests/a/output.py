"""The output model: tokens, turn, session, output."""

from typing import ClassVar

from a.builder import Builder

MODEL = "claude-opus-5-5"


class Tokens(Builder):
    DEFAULTS: ClassVar[dict] = {
        "input": 8,
        "output": 844,
        "cache_read": 138217,
        "cache_write": 31138,
    }

    def with_input(self, value):
        return self._with(input=value)

    def with_output(self, value):
        return self._with(output=value)

    def with_cache_read(self, value):
        return self._with(cache_read=value)

    def with_cache_write(self, value):
        return self._with(cache_write=value)


def tokens():
    return Tokens()


class Turn(Builder):
    """One output turn; `own` and `total` are the same until agents exist."""

    DEFAULTS: ClassVar[dict] = {
        "seq": 1,
        "kind": "human",
        "headline": "Load workflow:majordomo. Goal: run the whole-skill eval",
        "model": MODEL,
        "tokens": Tokens().build(),
        "cost_usd": 0.29,
        "folded": [],
    }

    def with_seq(self, value):
        return self._with(seq=value)

    def with_headline(self, value):
        return self._with(headline=value)

    def with_model(self, value):
        return self._with(model=value)

    def with_tokens(self, value):
        return self._with(tokens=value)

    def with_no_tokens(self):
        return self._with(tokens={})

    def with_cost_usd(self, value):
        return self._with(cost_usd=value)

    def with_folded(self, value):
        return self._with(folded=value)

    def bead(self):
        return self._with(
            seq=2,
            headline="the evals are supposed to be run because of a bead",
            tokens=Tokens(
                input=10, output=2093, cache_read=184083, cache_write=4288
            ).build(),
            cost_usd=0.11,
        )

    def build(self):
        f = self.fields
        own = {f["model"]: f["tokens"]} if f["tokens"] else {}
        return {
            "seq": f["seq"],
            "kind": f["kind"],
            "headline": f["headline"],
            "own": own,
            "total": own,
            "own_cost_usd": f["cost_usd"],
            "total_cost_usd": f["cost_usd"],
            "agents": [],
            "folded": f["folded"],
        }


def turn():
    return Turn()


class Session(Builder):
    DEFAULTS: ClassVar[dict] = {
        "id": "42c4bb07-92d9-4623-920b-16106dd84199",
        "title": "Whole-skill eval check for majordomo",
        "live": False,
        "totals": {
            MODEL: Tokens(
                input=18, output=2937, cache_read=322300, cache_write=35426
            ).build()
        },
        "cost_usd": 0.65,
    }

    def with_title(self, value):
        return self._with(title=value)

    def with_live(self, value):
        return self._with(live=value)

    def with_totals(self, value):
        return self._with(totals=value)


def session():
    return Session()


class Output(Builder):
    DEFAULTS: ClassVar[dict] = {
        "session": Session().build(),
        "turns": [Turn().build(), Turn().bead().build()],
        "unlogged": {},
        "unlogged_cost_usd": 0.25,
    }

    def with_session(self, value):
        return self._with(session=value)

    def with_turns(self, value):
        return self._with(turns=value)


def output():
    return Output()
