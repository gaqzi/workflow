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

    def zero(self):
        return self._with(input=0, output=0, cache_read=0, cache_write=0)


def tokens():
    return Tokens()


SONNET = "claude-sonnet-5-5"


class Agent(Builder):
    """One output agent node: the implementer I, or its child the test-writer T."""

    DEFAULTS: ClassVar[dict] = {
        "agent_id": "impl",
        "label": "workflow:implementer Implement zg-bam.15",
        "model": MODEL,
        "tokens": Tokens().zero().with_output(4000).build(),
        "cost_usd": 1.5,
        "subtree": None,
        "subtree_cost_usd": None,
        "subtree_cost_by_model": None,
        "children": [],
    }

    def with_agent_id(self, value):
        return self._with(agent_id=value)

    def with_label(self, value):
        return self._with(label=value)

    def with_model(self, value):
        return self._with(model=value)

    def with_tokens(self, value):
        return self._with(tokens=value)

    def with_cost_usd(self, value):
        return self._with(cost_usd=value)

    def with_children(self, value):
        return self._with(children=value)

    def with_subtree(self, value):
        return self._with(subtree=value)

    def with_subtree_cost_usd(self, value):
        return self._with(subtree_cost_usd=value)

    def with_subtree_cost_by_model(self, value):
        return self._with(subtree_cost_by_model=value)

    def test_writer(self):
        return self._with(
            agent_id="test",
            label="workflow:test-writer Write tests zg-bam.15",
            model=SONNET,
            tokens=Tokens().zero().with_output(900).build(),
            cost_usd=0.2,
        )

    def build(self):
        f = self.fields
        own = (
            {f["model"]: f["tokens"]}
            if f["model"] and any(f["tokens"].values())
            else {}
        )
        by_model = {f["model"]: f["cost_usd"]} if f["model"] else {}
        return {
            "agent_id": f["agent_id"],
            "label": f["label"],
            "model": f["model"],
            "own": own,
            "subtree": own if f["subtree"] is None else f["subtree"],
            "own_cost_usd": f["cost_usd"],
            "subtree_cost_usd": (
                f["cost_usd"]
                if f["subtree_cost_usd"] is None
                else f["subtree_cost_usd"]
            ),
            "subtree_cost_by_model": (
                by_model
                if f["subtree_cost_by_model"] is None
                else f["subtree_cost_by_model"]
            ),
            "children": f["children"],
        }


def agent():
    return Agent()


class Turn(Builder):
    """One output turn; `total` equals `own` until a test names another total."""

    DEFAULTS: ClassVar[dict] = {
        "seq": 1,
        "kind": "human",
        "headline": "Load workflow:majordomo. Goal: run the whole-skill eval",
        "model": MODEL,
        "tokens": Tokens().build(),
        "cost_usd": 0.29,
        "folded": [],
        "agents": [],
        "total": None,
        "total_cost_usd": None,
        "total_cost_by_model": None,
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

    def with_agents(self, value):
        return self._with(agents=value)

    def with_total(self, value):
        return self._with(total=value)

    def with_total_cost_usd(self, value):
        return self._with(total_cost_usd=value)

    def with_total_cost_by_model(self, value):
        return self._with(total_cost_by_model=value)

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
        own = {f["model"]: f["tokens"]} if f["tokens"] and f["model"] else {}
        by_model = {f["model"]: f["cost_usd"]} if f["model"] else {}
        return {
            "seq": f["seq"],
            "kind": f["kind"],
            "headline": f["headline"],
            "own": own,
            "total": own if f["total"] is None else f["total"],
            "own_cost_usd": f["cost_usd"],
            "total_cost_usd": (
                f["cost_usd"] if f["total_cost_usd"] is None else f["total_cost_usd"]
            ),
            "total_cost_by_model": (
                by_model
                if f["total_cost_by_model"] is None
                else f["total_cost_by_model"]
            ),
            "agents": f["agents"],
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

    def with_unlogged(self, value):
        return self._with(unlogged=value)

    def with_unlogged_cost_usd(self, value):
        return self._with(unlogged_cost_usd=value)


def output():
    return Output()
