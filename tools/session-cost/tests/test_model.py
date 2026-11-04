"""model.py: ccli's show and log JSON to the output model (solitary, dicts in and out)."""

import a
import pytest
from session_cost import model
from session_cost.shape import Refusal

SONNET = "claude-sonnet-5-5"


def refused(call, *args):
    with pytest.raises(Refusal) as raised:
        call(*args)
    return str(raised.value)


def zero_tokens():
    return (
        a.tokens().with_input(0).with_output(0).with_cache_read(0).with_cache_write(0)
    )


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
    got = model.build_output(a.show().build(), a.log().build(), a.MODEL)

    assert got == a.output().build()


def test_a_turns_own_tokens_sit_under_the_transcripts_model():
    log = a.log().build()

    got = model.build_turns(log, SONNET)

    assert got == [
        a.turn().with_model(SONNET).build(),
        a.turn().bead().with_model(SONNET).build(),
    ]


def test_a_turn_with_zero_tokens_has_no_own_tokens():
    log = a.log().with_turns([a.log_turn().with_tokens(zero_tokens().build()).build()])

    got = model.build_turns(log.build(), a.MODEL)

    assert got == [a.turn().with_no_tokens().build()]


def test_a_task_turn_after_turn_2_folds_into_turn_2():
    log = a.log().with_turns(
        [
            a.log_turn().build(),
            a.log_turn().bead().build(),
            task_turn().build(),
        ]
    )

    got = model.build_turns(log.build(), a.MODEL)

    assert got == [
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

    got = model.build_turns(log.build(), a.MODEL)

    assert got == [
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
