"""transcript.model_of: reads a real file, so it sits at the edge of I/O (tmp files, minimal)."""

import json

import a
import pytest
from session_cost import transcript
from session_cost.shape import Refusal

SONNET = "claude-sonnet-5-5"


def assistant(model):
    return json.dumps({"type": "assistant", "message": {"model": model}})


def written(tmp_path, *lines):
    path = tmp_path / "main.jsonl"
    path.write_text("".join(f"{line}\n" for line in lines))
    return str(path)


def refused(path, tokens):
    with pytest.raises(Refusal) as raised:
        transcript.model_of(path, tokens)
    return str(raised.value)


def test_the_one_model_on_the_assistant_lines_is_the_transcripts_model(tmp_path):
    path = written(tmp_path, assistant(a.MODEL), assistant(a.MODEL))

    got = transcript.model_of(path, a.tokens().build())

    assert got == a.MODEL


def test_synthetic_assistant_lines_are_ignored(tmp_path):
    path = written(tmp_path, assistant("<synthetic>"), assistant(a.MODEL))

    got = transcript.model_of(path, a.tokens().build())

    assert got == a.MODEL


def test_two_models_refuse_naming_the_path_and_both_models(tmp_path):
    path = written(tmp_path, assistant(a.MODEL), assistant(SONNET))

    got = refused(path, a.tokens().build())

    assert [path in got, a.MODEL in got, SONNET in got] == [True, True, True]


def test_no_assistant_lines_and_no_tokens_has_no_model(tmp_path):
    path = written(tmp_path, json.dumps({"type": "user"}))
    zero = (
        a.tokens().with_input(0).with_output(0).with_cache_read(0).with_cache_write(0)
    )

    got = transcript.model_of(path, zero.build())

    assert got is None


def test_no_assistant_lines_but_tokens_refuses_naming_the_path(tmp_path):
    path = written(tmp_path, json.dumps({"type": "user"}))

    got = refused(path, a.tokens().build())

    assert path in got


def test_a_line_that_is_not_json_refuses_naming_the_path_and_line_number(tmp_path):
    path = written(tmp_path, assistant(a.MODEL), "not json")

    got = refused(path, a.tokens().build())

    assert [path in got, "line 2" in got] == [True, True]
