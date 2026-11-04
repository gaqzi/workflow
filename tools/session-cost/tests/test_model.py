"""model.py: ccli's show and log JSON to the output model (solitary, dicts in and out)."""

import a
import pytest
from session_cost import model
from session_cost.shape import Refusal


def refused(call, *args):
    with pytest.raises(Refusal) as raised:
        call(*args)
    return str(raised.value)


SONNET = a.SONNET
SESSION_DEFAULT_TOKENS = a.session().build()["totals"][a.MODEL]


def only_output(count):
    return a.tokens().zero().with_output(count).build()


def placement(output):
    """Each turn's agents as nested [agent_id, children], by turn seq."""

    def nodes(agents):
        return [[agent["agent_id"], nodes(agent["children"])] for agent in agents]

    return {turn["seq"]: nodes(turn["agents"]) for turn in output["turns"]}


def mentions(message, *words):
    return [word for word in words if word in message]


def show_with(*agents):
    return a.show().with_files([a.show_file().build(), *[x.build() for x in agents]])


def turns_sum(log):
    """The log turns' tokens summed per class: the main entry's tokens when they add up."""
    turns = log.build()["turns"]
    return {name: sum(turn["tokens"][name] for turn in turns) for name in model.CLASSES}


def build(show, log=None, models=None):
    """build_output on a show whose main entry tokens equal the log turns' sum."""
    log = a.log() if log is None else log
    show = show.with_main_tokens(turns_sum(log))
    models = a.models().for_show(show.build()) if models is None else models
    return model.build_output(show.build(), log.build(), models.build())


def task_turn(**overrides):
    """A folded turn with a non-zero count in every class and a non-zero cost."""
    return (
        a.log_turn()
        .with_seq(3)
        .with_kind("task")
        .with_headline('Agent "Find and claim eval bead" finished')
        .with_tokens(
            a.tokens()
            .with_input(5)
            .with_output(300)
            .with_cache_read(1000)
            .with_cache_write(70)
            .build()
        )
        .with_cost(0.5)
    )


def start_turn():
    return (
        a.log_turn()
        .with_seq(0)
        .with_kind("start")
        .with_headline("start")
        .with_tokens(
            a.tokens()
            .with_input(2)
            .with_output(50)
            .with_cache_read(200)
            .with_cache_write(30)
            .build()
        )
        .with_cost(0.25)
    )


def test_build_output_reads_the_recorded_session_as_the_default_output():
    got = model.build_output(a.show().build(), a.log().build(), a.models().build())

    assert got == a.output().build()


def test_a_turns_own_tokens_sit_under_the_transcripts_model():
    models = a.models().with_model(a.MAIN_PATH, SONNET)

    show = a.show().with_by_model([a.show_model().with_name(SONNET).build()])

    got = build(show, models=models)

    assert (
        got
        == a.output()
        .with_session(a.session().with_totals({SONNET: SESSION_DEFAULT_TOKENS}).build())
        .with_turns(
            [
                a.turn().with_model(SONNET).build(),
                a.turn().bead().with_model(SONNET).build(),
            ]
        )
        .build()
    )


def test_a_turn_with_zero_tokens_has_no_own_tokens():
    log = a.log().with_turns(
        [a.log_turn().with_tokens(a.tokens().zero().build()).build()]
    )

    got = build(a.show(), log)

    assert got["turns"] == [a.turn().with_no_tokens().build()]


def test_a_transcript_with_no_model_gives_a_turn_no_tokens_and_no_cost_entry():
    log = a.log().with_turns(
        [a.log_turn().with_tokens(a.tokens().zero().build()).build()]
    )
    models = a.models().with_model(a.MAIN_PATH, None)

    got = build(a.show(), log, models)

    assert got["turns"] == [a.turn().with_model(None).with_no_tokens().build()]


def test_a_task_turn_after_turn_2_folds_into_turn_2():
    log = a.log().with_turns(
        [
            a.log_turn().build(),
            a.log_turn().bead().build(),
            task_turn().build(),
        ]
    )

    got = build(a.show(), log)

    assert got["turns"] == [
        a.turn().build(),
        a.turn()
        .bead()
        .with_tokens(
            a.tokens()
            .with_input(15)
            .with_output(2393)
            .with_cache_read(185083)
            .with_cache_write(4358)
            .build()
        )
        .with_cost_usd(0.61)
        .with_folded([3])
        .build(),
    ]


def test_a_start_turn_before_turn_1_folds_forward_into_turn_1():
    log = a.log().with_turns(
        [start_turn().build(), a.log_turn().build(), a.log_turn().bead().build()]
    )

    got = build(a.show(), log)

    assert got["turns"] == [
        a.turn()
        .with_tokens(
            a.tokens()
            .with_input(10)
            .with_output(894)
            .with_cache_read(138417)
            .with_cache_write(31168)
            .build()
        )
        .with_cost_usd(0.54)
        .with_folded([0])
        .build(),
        a.turn().bead().build(),
    ]


def test_session_totals_equal_ccli_by_model_per_model_and_class():
    opus = (
        a.tokens().with_input(1).with_output(2).with_cache_read(3).with_cache_write(4)
    )
    sonnet = (
        a.tokens().with_input(5).with_output(6).with_cache_read(7).with_cache_write(8)
    )
    show = a.show().with_by_model(
        [
            a.show_model().with_tokens(opus.build()).build(),
            a.show_model().with_name(SONNET).with_tokens(sonnet.build()).build(),
        ]
    )

    got = model.build_session(show.build())

    assert (
        got
        == a.session()
        .with_totals({a.MODEL: opus.build(), SONNET: sonnet.build()})
        .build()
    )


def test_main_file_is_the_path_and_tokens_of_the_one_main_entry():
    show = a.show().with_files(
        [
            a.show_file().with_kind("subagent").with_path("/sub.jsonl").build(),
            a.show_file().with_path("/main.jsonl").build(),
        ]
    )

    got = model.main_file(show.build())

    assert got == {
        "path": "/main.jsonl",
        "tokens": a.tokens()
        .with_input(18)
        .with_output(2937)
        .with_cache_read(322300)
        .with_cache_write(35426)
        .build(),
    }


@pytest.mark.parametrize(
    ("files", "want"),
    [
        pytest.param(
            [],
            "ccli show JSON has 0 main files, expected 1",
            id="no_main_file_is_refused",
        ),
        pytest.param(
            [a.show_file().with_kind("subagent").build()],
            "ccli show JSON has 0 main files, expected 1",
            id="only_a_subagent_file_is_no_main_file",
        ),
        pytest.param(
            [a.show_file().build(), a.show_file().with_path("/other.jsonl").build()],
            "ccli show JSON has 2 main files, expected 1",
            id="two_main_files_are_refused",
        ),
    ],
)
def test_main_file_refuses_unless_there_is_exactly_one_main(files, want):
    show = a.show().with_files(files).build()

    got = refused(model.main_file, show)

    assert got == want


def test_main_file_refuses_an_unknown_file_kind_naming_its_path():
    show = a.show().with_files(
        [
            a.show_file().build(),
            a.show_file().with_kind("sidecar").with_path("/odd.jsonl").build(),
        ]
    )

    got = refused(model.main_file, show.build())

    assert "/odd.jsonl" in got


def test_transcripts_are_the_path_and_tokens_of_the_one_main_entry():
    got = model.transcripts(a.show().build())

    assert got == [
        {
            "path": a.MAIN_PATH,
            "tokens": a.tokens()
            .with_input(18)
            .with_output(2937)
            .with_cache_read(322300)
            .with_cache_write(35426)
            .build(),
        }
    ]


def test_transcripts_list_every_file_entry_in_files_order():
    show = a.show().with_files(
        [
            a.show_file().implementer().build(),
            a.show_file().with_path("/main.jsonl").with_tokens(only_output(7)).build(),
            a.show_file().test_writer().build(),
        ]
    )

    got = model.transcripts(show.build())

    assert got == [
        {"path": a.IMPL_PATH, "tokens": only_output(4000)},
        {"path": "/main.jsonl", "tokens": only_output(7)},
        {"path": a.TEST_PATH, "tokens": only_output(900)},
    ]


def test_an_agent_and_its_child_nest_with_subtree_sums_and_a_turn_total():
    show = show_with(
        a.show_file().implementer().with_turn(6),
        a.show_file().test_writer().with_turn(6),
    )
    log = a.log().with_turns(
        [
            a.log_turn()
            .with_seq(6)
            .with_headline("1: yes, this is fair")
            .with_tokens(only_output(6222))
            .with_cost(0.25)
            .build()
        ]
    )
    models = a.models().for_show(show.build()).with_model(a.TEST_PATH, SONNET)
    child = a.agent().test_writer().build()
    implementer = (
        a.agent()
        .with_children([child])
        .with_subtree({a.MODEL: only_output(4000), SONNET: only_output(900)})
        .with_subtree_cost_usd(1.7)
        .with_subtree_cost_by_model({a.MODEL: 1.5, SONNET: 0.2})
    )

    got = build(show, log, models)

    assert got["turns"] == [
        a.turn()
        .with_seq(6)
        .with_headline("1: yes, this is fair")
        .with_tokens(only_output(6222))
        .with_cost_usd(0.25)
        .with_agents([implementer.build()])
        .with_total({a.MODEL: only_output(10222), SONNET: only_output(900)})
        .with_total_cost_usd(1.95)
        .with_total_cost_by_model({a.MODEL: 1.75, SONNET: 0.2})
        .build()
    ]


def test_a_turn_that_started_no_agents_has_agents_empty_and_total_equal_to_own():
    got = build(show_with())

    assert got["turns"][0] == a.turn().with_agents([]).build()


def test_an_agent_on_a_model_with_no_name_has_no_tokens_and_no_cost_entry():
    show = show_with(a.show_file().implementer().with_tokens(a.tokens().zero().build()))
    models = a.models().for_show(show.build()).with_model(a.IMPL_PATH, None)
    node = a.agent().with_model(None).with_tokens(a.tokens().zero().build())

    got = build(show, models=models)

    assert (
        got["turns"][0]
        == a.turn().with_agents([node.build()]).with_total_cost_usd(1.79).build()
    )


def test_an_agent_with_zero_tokens_has_no_own_tokens_but_a_cost_entry():
    show = show_with(a.show_file().implementer().with_tokens(a.tokens().zero().build()))
    node = a.agent().with_tokens(a.tokens().zero().build())

    got = build(show)

    assert got["turns"][0] == (
        a.turn()
        .with_agents([node.build()])
        .with_total_cost_usd(1.79)
        .with_total_cost_by_model({a.MODEL: 1.79})
        .build()
    )


@pytest.mark.parametrize(
    ("agent_type", "attribution", "description", "task", "want"),
    [
        pytest.param(
            "workflow:implementer",
            "",
            "",
            "",
            "workflow:implementer",
            id="type_alone_is_the_label",
        ),
        pytest.param(
            "workflow:implementer",
            "",
            "Implement zg-bam.15",
            "",
            "workflow:implementer Implement zg-bam.15",
            id="type_and_description",
        ),
        pytest.param(
            "",
            "zg-skill",
            "Implement zg-bam.15",
            "",
            "zg-skill Implement zg-bam.15",
            id="attribution_stands_in_for_a_missing_type",
        ),
        pytest.param(
            "workflow:implementer",
            "zg-skill",
            "",
            "",
            "workflow:implementer",
            id="type_wins_over_attribution",
        ),
        pytest.param(
            "",
            "",
            "",
            "",
            "agent",
            id="no_type_and_no_attribution_reads_agent",
        ),
        pytest.param(
            "workflow:implementer",
            "",
            "",
            "Implement from task",
            "workflow:implementer Implement from task",
            id="task_stands_in_for_a_missing_description",
        ),
        pytest.param(
            "workflow:implementer",
            "",
            "Implement zg-bam.15",
            "Implement from task",
            "workflow:implementer Implement zg-bam.15",
            id="description_wins_over_task",
        ),
    ],
)
def test_an_agents_label_is_its_type_then_its_description(
    agent_type, attribution, description, task, want
):
    show = show_with(
        a.show_file()
        .implementer()
        .with_agent_type(agent_type)
        .with_attribution(attribution)
        .with_description(description)
        .with_task(task)
    )

    got = build(show)

    assert got["turns"][0]["agents"][0] == a.agent().with_label(want).build()


def test_an_agent_started_in_a_folded_turn_sits_under_the_row_that_holds_it():
    log = a.log().with_turns(
        [
            a.log_turn().build(),
            task_turn().with_seq(2).build(),
        ]
    )
    show = show_with(a.show_file().implementer().with_turn(2))

    got = build(show, log)

    assert placement(got) == {1: [["impl", []]]}


def test_an_agent_started_in_a_later_human_turn_sits_under_that_turn():
    show = show_with(a.show_file().implementer().with_turn(2))

    got = build(show)

    assert placement(got) == {1: [], 2: [["impl", []]]}


def test_a_child_nests_under_its_parent_whatever_turn_it_started_in():
    show = show_with(
        a.show_file().implementer(),
        a.show_file().test_writer().with_turn(2),
    )

    got = build(show)

    assert placement(got) == {1: [["impl", [["test", []]]]], 2: []}


def test_siblings_keep_files_order():
    show = show_with(
        a.show_file().implementer().with_agent_id("b").with_path("/b.jsonl"),
        a.show_file().implementer().with_agent_id("a").with_path("/a.jsonl"),
    )

    got = build(show)

    assert placement(got) == {1: [["b", []], ["a", []]], 2: []}


def test_children_of_one_parent_keep_files_order():
    show = show_with(
        a.show_file().implementer(),
        a.show_file().test_writer().with_agent_id("zeta").with_path("/zeta.jsonl"),
        a.show_file().test_writer().with_agent_id("alpha").with_path("/alpha.jsonl"),
    )

    got = build(show)

    assert placement(got) == {1: [["impl", [["zeta", []], ["alpha", []]]]], 2: []}


@pytest.mark.parametrize(
    "agent",
    [
        pytest.param(a.show_file().implementer(), id="parent_absent"),
        pytest.param(a.show_file().implementer().with_parent(""), id="parent_empty"),
        pytest.param(a.show_file().implementer().with_null_parent(), id="parent_null"),
    ],
)
def test_an_agent_with_no_parent_sits_under_its_turn(agent):
    got = build(show_with(agent))

    assert placement(got) == {1: [["impl", []]], 2: []}


@pytest.mark.parametrize(
    ("turn", "words"),
    [
        pytest.param(99, ["lost", "99"], id="a_turn_the_log_does_not_have"),
    ],
)
def test_an_agent_whose_turn_is_not_in_the_log_is_refused_naming_it(turn, words):
    show = show_with(a.show_file().implementer().with_agent_id("lost").with_turn(turn))

    log = a.log().with_turns(
        [start_turn().build(), a.log_turn().build(), a.log_turn().bead().build()]
    )

    got = refused(build, show, log)

    assert mentions(got, *words) == words


def test_an_agent_naming_turn_0_is_refused_saying_turn_0_belongs_to_no_turn():
    show = show_with(a.show_file().implementer().with_agent_id("lost").with_turn(0))

    log = a.log().with_turns(
        [start_turn().build(), a.log_turn().build(), a.log_turn().bead().build()]
    )

    got = refused(build, show, log)

    assert got == "agent lost names turn 0, which belongs to no turn"


def test_an_agent_whose_parent_has_no_file_entry_is_refused_naming_both():
    show = show_with(
        a.show_file().implementer().with_agent_id("orphan").with_parent("ghost-parent")
    )

    got = refused(
        model.build_output,
        show.build(),
        a.log().build(),
        a.models().for_show(show.build()).build(),
    )

    assert mentions(got, "orphan", "ghost-parent") == ["orphan", "ghost-parent"]


def cyclic(agent_id, parent):
    return (
        a.show_file()
        .implementer()
        .with_agent_id(agent_id)
        .with_path(f"/{agent_id}.jsonl")
        .with_parent(parent)
    )


def test_two_file_entries_sharing_an_agent_id_are_refused_naming_the_id():
    show = show_with(
        a.show_file().implementer().with_agent_id("twin").with_path("/twin-1.jsonl"),
        a.show_file()
        .implementer()
        .with_agent_id("twin")
        .with_path("/twin-2.jsonl")
        .with_parent("twin"),
    )

    got = refused(
        model.build_output,
        show.build(),
        a.log().build(),
        a.models().for_show(show.build()).build(),
    )

    assert got == "agent twin appears in more than one files[] entry of ccli show JSON"


@pytest.mark.parametrize(
    ("agents", "message"),
    [
        pytest.param(
            [cyclic("loop-a", "loop-b"), cyclic("loop-b", "loop-a")],
            "agents loop-a, loop-b cannot be reached from a depth-1 agent:"
            " their parents form a cycle",
            id="two_agents_naming_each_other",
        ),
        pytest.param(
            [
                cyclic("loop-a", "loop-b"),
                cyclic("loop-b", "loop-a"),
                cyclic("tail-c", "loop-a"),
            ],
            "agents loop-a, loop-b, tail-c cannot be reached from a depth-1 agent:"
            " their parents form a cycle",
            id="a_third_agent_hanging_off_the_cycle",
        ),
    ],
)
def test_agents_that_cannot_be_reached_from_depth_1_are_refused_naming_them(
    agents, message
):
    show = show_with(*agents)

    got = refused(
        model.build_output,
        show.build(),
        a.log().build(),
        a.models().for_show(show.build()).build(),
    )

    assert got == message


@pytest.mark.parametrize(
    "field",
    ["agent_id", "turn", "tokens", "cost", "path"],
)
def test_a_subagent_entry_missing_a_required_key_is_refused_naming_it(field):
    show = show_with(a.show_file().implementer().without(field))

    got = refused(model.build_output, show.build(), a.log().build(), a.models().build())

    assert got == f"ccli show JSON lacks files[1].{field}"


@pytest.mark.parametrize(
    "field",
    ["parent", "agent_type", "description"],
)
def test_a_subagent_entry_with_a_wrong_typed_optional_key_is_refused_naming_it(field):
    show = show_with(getattr(a.show_file().implementer(), f"with_{field}")(7))

    got = refused(model.build_output, show.build(), a.log().build(), a.models().build())

    assert got == f"ccli show JSON lacks files[1].{field}"


def test_a_turns_summed_costs_are_rounded_to_six_decimals_across_folded_turns():
    log = a.log().with_turns(
        [
            a.log_turn().with_cost(0.1).build(),
            task_turn().with_seq(2).with_cost(0.2).build(),
        ]
    )

    got = build(show_with(), log)

    assert {
        key: got["turns"][0][key]
        for key in ("own_cost_usd", "total_cost_usd", "total_cost_by_model")
    } == {
        "own_cost_usd": 0.3,
        "total_cost_usd": 0.3,
        "total_cost_by_model": {a.MODEL: 0.3},
    }


def test_an_agent_chains_summed_costs_are_rounded_to_six_decimals():
    show = show_with(
        a.show_file().implementer().with_cost(0.7),
        a.show_file().test_writer().with_cost(0.1),
    )
    log = a.log().with_turns([a.log_turn().with_cost(0.1).build()])

    got = build(show, log)

    turn = got["turns"][0]
    assert {
        "subtree_cost_usd": turn["agents"][0]["subtree_cost_usd"],
        "subtree_cost_by_model": turn["agents"][0]["subtree_cost_by_model"],
        "total_cost_usd": turn["total_cost_usd"],
        "total_cost_by_model": turn["total_cost_by_model"],
    } == {
        "subtree_cost_usd": 0.8,
        "subtree_cost_by_model": {a.MODEL: 0.8},
        "total_cost_usd": 0.9,
        "total_cost_by_model": {a.MODEL: 0.9},
    }


def only_input(count):
    return a.tokens().zero().with_input(count).build()


def session_with(by_model, turn_tokens):
    """A show and log whose one turn and main entry carry turn_tokens on the default model."""
    show = a.show().with_by_model(by_model).with_main_tokens(turn_tokens)
    log = a.log().with_turns([a.log_turn().with_tokens(turn_tokens).build()])
    return show, log


def opus(tokens):
    return a.show_model().with_tokens(tokens).build()


def sonnet(tokens):
    return a.show_model().with_name(SONNET).with_tokens(tokens).build()


def test_unlogged_is_ccli_by_model_minus_the_turns_and_agents_per_model_and_class():
    show = (
        show_with(
            a.show_file().implementer().with_turn(1),
            a.show_file().test_writer().with_turn(1),
        )
        .with_by_model([opus(only_output(10000)), sonnet(only_output(900))])
        .with_main_tokens(only_output(5500))
    )
    log = a.log().with_turns([a.log_turn().with_tokens(only_output(5500)).build()])
    models = a.models().for_show(show.build()).with_model(a.TEST_PATH, SONNET)

    got = build(show, log, models)

    assert got["unlogged"] == {a.MODEL: only_output(500)}


def test_unlogged_cost_is_ccli_s_cost_unlogged_usd():
    show = a.show().with_unlogged_usd(9.86)

    got = build(show)

    assert got["unlogged_cost_usd"] == 9.86


@pytest.mark.parametrize(
    ("by_model", "turn_tokens", "want"),
    [
        pytest.param(
            [opus(only_output(900))],
            only_output(900),
            {},
            id="a_session_that_adds_up_exactly_has_no_unlogged",
        ),
        pytest.param(
            [opus(only_output(900))],
            only_output(400),
            {a.MODEL: only_output(500)},
            id="the_gap_is_by_model_minus_the_turns",
        ),
        pytest.param(
            [opus(only_output(100))],
            only_output(300),
            {a.MODEL: only_output(-200)},
            id="a_negative_gap_is_shown_as_it_is",
        ),
        pytest.param(
            [
                opus(
                    a.tokens().zero().with_input(10).build(),
                )
            ],
            only_output(7),
            {
                a.MODEL: a.tokens().zero().with_input(10).with_output(-7).build(),
            },
            id="each_class_has_its_own_gap_and_sign",
        ),
        pytest.param(
            [opus(only_output(900)), sonnet(only_output(900))],
            only_output(900),
            {SONNET: only_output(900)},
            id="a_model_with_every_class_at_0_is_left_out_while_another_stays",
        ),
        pytest.param(
            [sonnet(only_output(900))],
            only_output(900),
            {a.MODEL: only_output(-900), SONNET: only_output(900)},
            id="a_model_only_in_the_turns_shows_negative",
        ),
    ],
)
def test_unlogged_per_model_and_class(by_model, turn_tokens, want):
    show, log = session_with(by_model, turn_tokens)

    got = model.build_output(
        show.build(), log.build(), a.models().for_show(show.build()).build()
    )

    assert got["unlogged"] == want


def main_entry_with(tokens):
    return a.show().with_main_tokens(tokens)


@pytest.mark.parametrize(
    ("main_tokens", "want"),
    [
        pytest.param(
            a.tokens()
            .with_input(19)
            .with_output(2937)
            .with_cache_read(322300)
            .with_cache_write(35426)
            .build(),
            "ccli log turns sum to input 18, main transcript has 19",
            id="input_differs",
        ),
        pytest.param(
            a.tokens()
            .with_input(18)
            .with_output(2938)
            .with_cache_read(322300)
            .with_cache_write(35426)
            .build(),
            "ccli log turns sum to output 2937, main transcript has 2938",
            id="output_differs",
        ),
        pytest.param(
            a.tokens()
            .with_input(18)
            .with_output(2937)
            .with_cache_read(322301)
            .with_cache_write(35426)
            .build(),
            "ccli log turns sum to cache_read 322300, main transcript has 322301",
            id="cache_read_differs",
        ),
        pytest.param(
            a.tokens()
            .with_input(18)
            .with_output(2937)
            .with_cache_read(322300)
            .with_cache_write(35427)
            .build(),
            "ccli log turns sum to cache_write 35426, main transcript has 35427",
            id="cache_write_differs",
        ),
        pytest.param(
            a.tokens()
            .with_input(18)
            .with_output(2940)
            .with_cache_read(322300)
            .with_cache_write(35430)
            .build(),
            "ccli log turns sum to output 2937, main transcript has 2940",
            id="of_two_differing_classes_the_earlier_in_order_is_reported",
        ),
    ],
)
def test_turns_that_do_not_add_up_to_the_main_transcript_are_refused_naming_the_first_class(
    main_tokens, want
):
    show = main_entry_with(main_tokens)

    got = refused(model.build_output, show.build(), a.log().build(), a.models().build())

    assert got == want


def test_a_log_that_omits_a_turn_the_main_entry_counts_is_refused():
    log = a.log().with_turns([a.log_turn().build()])

    got = refused(model.build_output, a.show().build(), log.build(), a.models().build())

    assert got == "ccli log turns sum to input 8, main transcript has 18"
