"""ccli's JSON as the wrapper reads it: show, log and their nested groups."""

from typing import ClassVar

from a.builder import Builder
from a.output import MODEL, Tokens

MAIN_PATH = "/sessions/42c4bb07.jsonl"
IMPL_PATH = "/sessions/42c4bb07/agent-impl.jsonl"
TEST_PATH = "/sessions/42c4bb07/agent-test.jsonl"
NULL = "\0null"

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
        "path": MAIN_PATH,
        "kind": "main",
        "tokens": SESSION_TOKENS.build(),
    }

    def with_path(self, value):
        return self._with(path=value)

    def with_kind(self, value):
        return self._with(kind=value)

    def with_tokens(self, value):
        return self._with(tokens=value)

    def with_agent_id(self, value):
        return self._with(agent_id=value)

    def with_parent(self, value):
        return self._with(parent=value)

    def with_null_parent(self):
        return self._with(parent=NULL)

    def with_turn(self, value):
        return self._with(turn=value)

    def with_cost(self, value):
        return self._with(cost=value)

    def with_agent_type(self, value):
        return self._with(agent_type=value)

    def with_description(self, value):
        return self._with(description=value)

    def with_attribution(self, value):
        return self._with(attribution=value)

    def with_task(self, value):
        return self._with(task=value)

    def implementer(self):
        """Agent I: started in turn 1, no parent, 4000 output tokens, $1.50."""
        return self._with(
            path=IMPL_PATH,
            kind="subagent",
            agent_id="impl",
            turn=1,
            tokens=Tokens().zero().with_output(4000).build(),
            cost=1.5,
            agent_type="workflow:implementer",
            description="Implement zg-bam.15",
        )

    def test_writer(self):
        """Agent T: I's child, 900 output tokens, $0.20."""
        return self._with(
            path=TEST_PATH,
            kind="subagent",
            agent_id="test",
            parent="impl",
            turn=1,
            tokens=Tokens().zero().with_output(900).build(),
            cost=0.2,
            agent_type="workflow:test-writer",
            description="Write tests zg-bam.15",
        )

    def build(self):
        built = super().build()
        return {k: (None if v == NULL else v) for k, v in built.items()}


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

    def with_unlogged_usd(self, value):
        return self._with(cost={**self.fields["cost"], "unlogged_usd": value})

    def with_main_tokens(self, value):
        """The main files[] entry on these tokens; every other entry as it is."""
        return self._with(
            files=[
                {**f, "tokens": value} if f["kind"] == "main" else f
                for f in self.fields["files"]
            ]
        )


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


class Models(Builder):
    """The model of each transcript, by path: what cli reads from the files."""

    DEFAULTS: ClassVar[dict] = {MAIN_PATH: MODEL}

    def with_model(self, path, name):
        return self._with(**{path: name})

    def for_show(self, show):
        """Every files[] path of the show on the default model."""
        return Models(**{f["path"]: MODEL for f in show["files"]})

    def build(self):
        return dict(self.fields)


def models():
    return Models()
