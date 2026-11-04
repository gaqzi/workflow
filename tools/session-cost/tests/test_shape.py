"""shape.need and shape.opt: checked reads of ccli's JSON (solitary, pure)."""

import a
import pytest
from session_cost.shape import Refusal, need, opt


def refused(call, *args):
    with pytest.raises(Refusal) as raised:
        call(*args)
    return str(raised.value)


def test_need_returns_the_value_at_a_nested_path():
    log = a.log().build()

    got = need(log, "turns[1].tokens.output", int, "log")

    assert got == 2093


@pytest.mark.parametrize(
    ("obj", "path", "kind", "command", "want"),
    [
        pytest.param(
            a.log().with_turns([a.log_turn().without("tokens").build()]).build(),
            "turns[0].tokens",
            dict,
            "log",
            "ccli log JSON lacks turns[0].tokens",
            id="a_missing_key_in_a_list_item_is_named_by_its_path",
        ),
        pytest.param(
            a.show().build(),
            "turns",
            list,
            "show",
            "ccli show JSON lacks turns",
            id="a_missing_top_level_key_is_named_with_the_command",
        ),
        pytest.param(
            a.log().build(),
            "turns[2]",
            dict,
            "log",
            "ccli log JSON lacks turns[2]",
            id="an_index_past_the_end_is_missing",
        ),
        pytest.param(
            a.show().build(),
            "title",
            int,
            "show",
            "ccli show JSON lacks title",
            id="a_value_of_the_wrong_type_is_as_good_as_missing",
        ),
        pytest.param(
            a.show().build(),
            "live",
            int,
            "show",
            "ccli show JSON lacks live",
            id="a_bool_is_not_an_int",
        ),
    ],
)
def test_need_refuses_naming_the_command_and_path(obj, path, kind, command, want):
    got = refused(need, obj, path, kind, command)

    assert got == want


def test_need_accepts_a_bool_when_bool_is_asked_for():
    got = need(a.show().with_live(True).build(), "live", bool, "show")

    assert got is True


def test_need_accepts_any_of_a_tuple_of_types():
    got = need(a.show().build(), "cost.usd", (int, float), "show")

    assert got == 0.65


def test_opt_reads_a_present_value_at_a_path():
    got = opt({"files": [{}, {"parent": "abc"}]}, "files[1].parent", str, "show")

    assert got == "abc"


@pytest.mark.parametrize(
    "obj",
    [
        pytest.param({"files": [{}, {}]}, id="an_absent_key_reads_as_empty"),
        pytest.param({"files": [{}, {"parent": None}]}, id="a_null_key_reads_as_empty"),
    ],
)
def test_opt_reads_empty_as_an_empty_string(obj):
    got = opt(obj, "files[1].parent", str, "show")

    assert got == ""


def test_opt_refuses_a_value_of_the_wrong_type_naming_the_full_path():
    got = refused(opt, {"files": [{}, {"parent": 7}]}, "files[1].parent", str, "show")

    assert got == "ccli show JSON lacks files[1].parent"
