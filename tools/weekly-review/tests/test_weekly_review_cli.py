"""Sociable: cli.main with bd, the page store, the transcripts and the model replaced by hand-written fakes.

main parses the arguments, resolves the period from the store's page names,
reads bd, builds the pile, reads the period's decision points, has the model
label them, reads the previous run's labels, reads the repo's changes and
loaded texts (`texts`), has the model say back each changed rule (after the
labelling calls, on the same model), reads which transcripts loaded a workflow
skill before a changed answer, renders the page and writes the page and the
labels sidecar TOGETHER. Every answer comes from the test: the fakes have no
defaults, and a collaborator the case never reaches raises when it is touched
(`unreachable`).

The one read-back of a collaborator: the written files are read from the fake
store's files. They are main's only effect and main returns just an exit
status, so no output carries them; the store's files are that effect's record.
"""

import io
import json
import re
from dataclasses import dataclass, replace
from pathlib import Path

import pytest
import wr
from weekly_review.cli import main
from weekly_review.repo import Changes
from wr_resources import (
    FakeBd,
    FakeModel,
    FakeStore,
    FakeTexts,
    FakeTranscripts,
    refusal,
)

ROOT = Path("/srv/weekly")
OWN = "-srv-weekly"
EARLIER = "2026-11-16T0700Z_2026-11-23T0500Z.md"
NOV9_WEEK = "2026-11-09T0000Z_2026-11-16T0000Z.md"
NOV9_LABELS = "2026-11-09T0000Z_2026-11-16T0000Z.labels.jsonl"
NOV2_WEEK = "2026-11-02T0000Z_2026-11-09T0000Z.md"
NOV2_LABELS = "2026-11-02T0000Z_2026-11-09T0000Z.labels.jsonl"
FIRST_RUN_PAGE = "2026-11-16T0700Z_2026-11-23T0700Z.md"
FIRST_RUN_LABELS = "2026-11-16T0700Z_2026-11-23T0700Z.labels.jsonl"
EXPLICIT_WEEK = ["--from", "2026-11-09", "--to", "2026-11-15"]

NO_ASKS = (
    "## Asks\n"
    "\n"
    "category | asks | with rec | accepted | changed | share\n"
    "--- | --- | --- | --- | --- | ---\n"
    "all | 0 | 0 | 0 | 0 | –\n"
    "\n"
    "changed: – this run\n"
    "asks per landed story: – (0 asks in this repo, 0 stories)\n"
)

NONE_ACCEPTED = "## Accepted every time (over 7 days of labels)\n\nnone\n"

NO_REACH = "changed with no workflow skill loaded: no changed answers"
NOTHING_TO_DECIDE = "## Your decisions\n\nNothing to decide.\n"


def loaded_section(**overrides):
    """The "## Loaded texts" section: a period with nothing changed and no phrase back."""
    parts = {
        "texts": "none",
        "rules": "no rules changed",
        "phrases": "losing phrases: none back",
        "reach": NO_REACH,
        **overrides,
    }
    return (
        "## Loaded texts\n"
        "\n"
        "### Changed texts\n"
        f"{parts['texts']}\n"
        "\n"
        "### Changed rules\n"
        f"{parts['rules']}\n"
        "\n"
        "### Losing phrases\n"
        f"{parts['phrases']}\n"
        "\n"
        "### Reach\n"
        f"{parts['reach']}\n"
    )


NO_LOADED = loaded_section()

DEFAULT_PAGE = (
    "# Review 2026-11-16T0700Z to 2026-11-23T0700Z\n"
    "\n"
    "## Waiting on you\n"
    "\n"
    "### Feedback to triage\n"
    'zebra: 1 (oldest wf-q7 "Distinct title", 2026-11-04)\n'
    "\n"
    "### Awaiting use\n"
    "none\n"
    "\n"
    f"{NO_ASKS}"
    "\n"
    f"{NONE_ACCEPTED}"
    "\n"
    f"{NO_LOADED}"
    "\n"
    f"{NOTHING_TO_DECIDE}"
)

NOV9_PAGE = DEFAULT_PAGE.replace(
    "2026-11-16T0700Z to 2026-11-23T0700Z", "2026-11-09T0000Z to 2026-11-16T0000Z"
)

WEEK_ASKS = (
    "## Asks\n"
    "\n"
    "category | asks | with rec | accepted | changed | share\n"
    "--- | --- | --- | --- | --- | ---\n"
    "technical | 2 | 2 | 2 | 0 | 0%\n"
    "scope | 1 | 1 | 0 | 1 | 100%\n"
    "all | 3 | 3 | 2 | 1 | 33%\n"
    "\n"
    "changed: 33% this run\n"
    "asks per landed story: 1.0 (2 asks in this repo, 2 stories)\n"
)

WEEK_LABELS = (
    '{"id": "H0001", "sub": 1, "asked": "technical", "rec": "yes", '
    '"outcome": "accepted", "mechanism": "other", '
    '"ts": "2026-11-18T10:00:00.000Z", "project": "-srv-weekly", '
    '"path": "/home/u/.claude/projects/p/s.jsonl", "line": 3, '
    '"question": "Which db?", "section": null}\n'
    '{"id": "H0002", "sub": 1, "asked": "scope", "rec": "yes", '
    '"outcome": "rejected_redirected", "mechanism": "other", '
    '"ts": "2026-11-18T10:00:00.000Z", "project": "-srv-weekly", '
    '"path": "/home/u/.claude/projects/p/s.jsonl", "line": 3, '
    '"question": "Which db?", "section": null}\n'
    '{"id": "H0003", "sub": 1, "asked": "technical", "rec": "yes", '
    '"outcome": "accepted", "mechanism": "other", '
    '"ts": "2026-11-18T10:00:00.000Z", "project": "-other", '
    '"path": "/home/u/.claude/projects/p/s.jsonl", "line": 3, '
    '"question": "Which db?", "section": null}\n'
)

SESSION = "/home/u/.claude/projects/p/s.jsonl"
DISPATCH = "workflow/skills/dispatch/SKILL.md"
IN_PERIOD = 1794960000  # 2026-11-18
BEFORE_PERIOD = 1794268800  # 2026-11-10
BEFORE_WEEK = 1793491200  # 2026-11-01, before the week of 2026-11-09

UNLABELLED_ASKS = NO_ASKS + "unlabelled: 1\n"
FAILED_ASKS = (
    UNLABELLED_ASKS + "labelling failed for 1 rows: claude failed with exit code 1\n"
)
UNLABELLED_LABELS = (
    '{"id": "H0001", "sub": 1, "asked": null, "rec": null, "outcome": null, '
    '"mechanism": null, "ts": "2026-11-18T10:00:00.000Z", '
    '"project": "-srv-weekly", '
    '"path": "/home/u/.claude/projects/p/s.jsonl", "line": 3, '
    '"question": "Which db?", "section": null}\n'
)


@dataclass(frozen=True)
class Run:
    exit_code: int
    stdout: str
    stderr: str
    pages: dict


def run(**overrides):
    """What main leaves behind by default: the first run's page and an empty sidecar."""
    return replace(
        Run(
            exit_code=0,
            stdout="",
            stderr="",
            pages={FIRST_RUN_PAGE: DEFAULT_PAGE, FIRST_RUN_LABELS: ""},
        ),
        **overrides,
    )


def week_run():
    """The explicit week 2026-11-09 to 2026-11-15 with the week's points labelled."""
    return run(pages={NOV9_WEEK: week_page(), NOV9_LABELS: WEEK_LABELS})


def week_page():
    return NOV9_PAGE.replace(NO_ASKS, WEEK_ASKS).replace(
        NO_LOADED,
        loaded_section(
            reach="changed with no workflow skill loaded: srv-weekly 100% (1 of 1)"
        ),
    )


def zebra_bead():
    return (
        wr.bead()
        .with_id("wf-q7")
        .with_title("Distinct title")
        .with_labels("feedback", "triage", "area:zebra")
        .with_created_at("2026-11-04T09:00:00Z")
    )


def landed(id):
    return (
        wr.bead()
        .with_id(id)
        .with_labels("area:repo-tooling")
        .closed()
        .with_closed_at("2026-11-11T10:00:00Z")
    )


def jsonl(*objects):
    return "".join(json.dumps(o) + "\n" for o in objects)


def week_points():
    return [
        wr.point(id="H0001", project=OWN),
        wr.point(id="H0002", project=OWN),
        wr.point(id="H0003", project="-other"),
    ]


def week_answers():
    return jsonl(
        wr.answer(id="H0001", asked="technical", outcome="accepted"),
        wr.answer(id="H0002", asked="scope", outcome="rejected_redirected"),
        wr.answer(id="H0003", asked="technical", outcome="accepted"),
    )


def week_invocation(**overrides):
    return {
        "argv": EXPLICIT_WEEK,
        "bd": FakeBd.answering(
            [zebra_bead().build(), landed("wf-c1").build(), landed("wf-c2").build()]
        ),
        "transcripts": FakeTranscripts.answering(week_points(), loads={SESSION: []}),
        "model": FakeModel.answering(week_answers()),
        **overrides,
    }


def nothing_changed():
    return FakeTexts.answering({}, Changes([], {}))


def invocation(**overrides):
    return {
        "argv": [],
        "now": wr.NOW,
        "bd": FakeBd.answering([zebra_bead().build()]),
        "store": FakeStore.holding({}),
        "transcripts": FakeTranscripts.answering([]),
        "texts": nothing_changed(),
        "model": FakeModel.unreachable(),
        "root": ROOT,
        **overrides,
    }


def observed(**overrides):
    call = invocation(**overrides)
    out, err = io.StringIO(), io.StringIO()
    code = main(
        call["argv"],
        now=call["now"],
        bd=call["bd"],
        store=call["store"],
        transcripts=call["transcripts"],
        texts=call["texts"],
        model=call["model"],
        out=out,
        err=err,
        root=call["root"],
    )
    return Run(code, out.getvalue(), err.getvalue(), dict(call["store"].files))


def written_names(done):
    return sorted(
        n for n, text in done.pages.items() if n.endswith(".md") and text != "earlier"
    )


def changed_line(done):
    return [
        line
        for line in done.pages[NOV9_WEEK].splitlines()
        if line.startswith("changed:")
    ]


def test_a_run_with_every_collaborator_answering_writes_the_page_and_says_nothing():
    assert observed() == run()


def test_the_points_the_model_labels_become_the_asks_section_and_the_sidecar():
    done = observed(**week_invocation())

    assert done == week_run()


def test_a_point_the_model_does_not_label_is_unlabelled_and_written_with_nulls():
    done = observed(
        argv=EXPLICIT_WEEK,
        transcripts=FakeTranscripts.answering([wr.point(project=OWN)]),
        model=FakeModel.answering(""),
    )

    assert done == run(
        pages={
            NOV9_WEEK: NOV9_PAGE.replace(NO_ASKS, UNLABELLED_ASKS),
            NOV9_LABELS: UNLABELLED_LABELS,
        }
    )


def test_the_previous_runs_readable_labels_give_its_share_beside_this_runs():
    previous = jsonl(
        wr.sidecar_row(rec="yes", outcome="accepted"),
        wr.sidecar_row(id="H0002", rec="yes", outcome="rejected_redirected"),
    )
    done = observed(
        **week_invocation(
            store=FakeStore.holding({NOV2_WEEK: "earlier", NOV2_LABELS: previous})
        )
    )

    assert changed_line(done) == [
        "changed: 33% this run, 50% previous run (2026-11-02T0000Z to 2026-11-09T0000Z)"
    ]


@pytest.mark.parametrize(
    "files",
    [
        pytest.param({NOV2_WEEK: "earlier"}, id="the labels file is missing"),
        pytest.param(
            {NOV2_WEEK: "earlier", NOV2_LABELS: "not json"},
            id="a line that is not JSON",
        ),
        pytest.param(
            {NOV2_WEEK: "earlier", NOV2_LABELS: "[1, 2]\n"},
            id="a line that is not a JSON object",
        ),
        pytest.param(
            {NOV2_WEEK: "earlier", NOV2_LABELS: b"\xff\xfe\x00"},
            id="a file that is not UTF-8",
        ),
    ],
)
def test_previous_labels_that_cannot_be_read_name_their_file_on_the_changed_line(files):
    done = observed(**week_invocation(store=FakeStore.holding(files)))

    assert changed_line(done) == [
        (
            "changed: 33% this run; previous run's labels unreadable: "
            "tmp/weekly-review/2026-11-02T0000Z_2026-11-09T0000Z.labels.jsonl"
        )
    ]


def test_previous_labels_that_cannot_be_read_are_left_as_they_were():
    done = observed(
        **week_invocation(
            store=FakeStore.holding({NOV2_WEEK: "earlier", NOV2_LABELS: "not json"})
        )
    )

    assert done.pages[NOV2_LABELS] == "not json"


def test_a_model_that_fails_still_writes_the_page_and_the_unlabelled_rows():
    done = observed(
        argv=EXPLICIT_WEEK,
        transcripts=FakeTranscripts.answering([wr.point(project=OWN)]),
        model=FakeModel.failing("claude failed with exit code 1"),
    )

    assert done == run(
        pages={
            NOV9_WEEK: NOV9_PAGE.replace(NO_ASKS, FAILED_ASKS),
            NOV9_LABELS: UNLABELLED_LABELS,
        }
    )


@pytest.mark.parametrize(
    "argv, files, name",
    [
        pytest.param(
            [],
            {EARLIER: "earlier"},
            "2026-11-23T0500Z_2026-11-23T0700Z.md",
            id="a run starts where the previous run ended",
        ),
        pytest.param(
            [],
            {},
            "2026-11-16T0700Z_2026-11-23T0700Z.md",
            id="the first run covers the last 7 days",
        ),
        pytest.param(
            EXPLICIT_WEEK,
            {},
            NOV9_WEEK,
            id="an explicit range",
        ),
        pytest.param(
            [],
            {EARLIER: "earlier", "2026-11-01T0000Z_2026-11-08T0000Z.md": "earlier"},
            "2026-11-23T0500Z_2026-11-23T0700Z.md",
            id="an explicit range does not move the start of the next default run",
        ),
    ],
)
def test_one_page_is_written_named_for_the_period_the_store_and_the_arguments_give(
    argv, files, name
):
    done = observed(argv=argv, store=FakeStore.holding(files))

    assert written_names(done) == [name]


def test_a_second_run_over_the_same_range_replaces_the_page():
    done = observed(
        argv=EXPLICIT_WEEK,
        store=FakeStore.holding({NOV9_WEEK: "old"}),
    )

    assert done == run(pages={NOV9_WEEK: NOV9_PAGE, NOV9_LABELS: ""})


@pytest.mark.parametrize(
    "argv, message",
    [
        pytest.param(
            ["--from", "2026-11-15", "--to", "2026-11-09"],
            "--to 2026-11-09 is before --from 2026-11-15",
            id="an end before the start",
        ),
        pytest.param(
            ["--from", "2026-11-24"],
            "--from 2026-11-24 is in the future",
            id="a start in the future",
        ),
        pytest.param(["--to", "2026-11-15"], "--to needs --from", id="an end alone"),
        pytest.param(
            ["--from", "2026-13-01"],
            "--from must be a date like 2026-11-09, got 2026-13-01",
            id="a start that is not a date",
        ),
    ],
)
def test_a_range_that_cannot_be_reviewed_is_refused_and_nothing_is_written(
    argv, message
):
    done = observed(
        argv=argv,
        bd=FakeBd.unreachable(),
        transcripts=FakeTranscripts.unreachable(),
        texts=FakeTexts.unreachable(),
        model=FakeModel.unreachable(),
        store=FakeStore.holding({EARLIER: "earlier"}),
    )

    assert done == run(
        exit_code=2, stderr=f"weekly-review: {message}\n", pages={EARLIER: "earlier"}
    )


def test_a_bd_that_cannot_be_read_is_refused_and_nothing_is_written():
    done = observed(
        bd=FakeBd.refusing(refusal("bd export failed with exit code 1", 1)),
        transcripts=FakeTranscripts.unreachable(),
        texts=FakeTexts.unreachable(),
        model=FakeModel.unreachable(),
        store=FakeStore.holding({EARLIER: "earlier"}),
    )

    assert done == run(
        exit_code=1,
        stderr="weekly-review: bd export failed with exit code 1\n",
        pages={EARLIER: "earlier"},
    )


def test_a_bead_without_a_usable_time_is_refused_and_nothing_is_written():
    done = observed(
        bd=FakeBd.answering([zebra_bead().without("created_at").build()]),
        transcripts=FakeTranscripts.unreachable(),
        texts=FakeTexts.unreachable(),
        model=FakeModel.unreachable(),
        store=FakeStore.holding({EARLIER: "earlier"}),
    )

    assert done == run(
        exit_code=1,
        stderr="weekly-review: bead wf-q7 has no usable created_at\n",
        pages={EARLIER: "earlier"},
    )


def test_the_waiting_pile_is_the_state_at_the_run_whatever_the_period():
    done = observed(
        argv=EXPLICIT_WEEK,
        bd=FakeBd.answering(
            [zebra_bead().with_created_at("2026-11-20T09:00:00Z").build()]
        ),
    )

    assert done == run(
        pages={
            NOV9_WEEK: NOV9_PAGE.replace("2026-11-04", "2026-11-20"),
            NOV9_LABELS: "",
        }
    )


def dispatch_changes(*times):
    """The repo's changes: one loaded text, a heading, a blank line and a rule on line 3."""
    return Changes(
        [DISPATCH],
        {
            DISPATCH: {
                "text": "Intro.\n\nDispatch merges whenever.\n",
                "times": list(times),
            }
        },
    )


def dispatch_line(say):
    return f"{DISPATCH}:3: {say}"


def with_loaded(page, **overrides):
    return page.replace(NO_LOADED, loaded_section(**overrides))


def test_a_changed_rule_is_said_back_on_the_page_in_the_models_sentence():
    done = observed(
        texts=FakeTexts.answering(
            {}, dispatch_changes(BEFORE_PERIOD, BEFORE_PERIOD, IN_PERIOD)
        ),
        model=FakeModel.answering("Dispatch merges only after the user says yes."),
    )

    assert done == run(
        pages={
            FIRST_RUN_PAGE: with_loaded(
                DEFAULT_PAGE,
                texts=DISPATCH,
                rules=dispatch_line("Dispatch merges only after the user says yes."),
            ),
            FIRST_RUN_LABELS: "",
        }
    )


def test_a_text_changed_only_by_a_moved_rule_is_listed_and_the_model_is_not_called():
    done = observed(
        texts=FakeTexts.answering(
            {}, dispatch_changes(BEFORE_PERIOD, BEFORE_PERIOD, BEFORE_PERIOD)
        ),
        model=FakeModel.unreachable(),
    )

    assert done == run(
        pages={
            FIRST_RUN_PAGE: with_loaded(DEFAULT_PAGE, texts=DISPATCH),
            FIRST_RUN_LABELS: "",
        }
    )


def test_a_failed_say_back_is_shown_on_the_rule_and_the_page_is_still_written():
    done = observed(
        texts=FakeTexts.answering(
            {}, dispatch_changes(BEFORE_PERIOD, BEFORE_PERIOD, IN_PERIOD)
        ),
        model=FakeModel.failing("claude failed with exit code 1"),
    )

    assert done == run(
        pages={
            FIRST_RUN_PAGE: with_loaded(
                DEFAULT_PAGE,
                texts=DISPATCH,
                rules=dispatch_line("say-back failed: claude failed with exit code 1"),
            ),
            FIRST_RUN_LABELS: "",
        }
    )


def test_a_losing_phrase_in_a_loaded_text_is_a_hit_and_the_first_proposal():
    implementer = "\n".join(
        ["Filler line."] * 73 + ["Rule: One commit per red-green pass, always."]
    )

    done = observed(
        texts=FakeTexts.answering(
            {"workflow/agents/implementer.md": implementer + "\n"},
            Changes([], {}),
        ),
    )

    assert done == run(
        pages={
            FIRST_RUN_PAGE: DEFAULT_PAGE.replace(
                NO_LOADED,
                loaded_section(
                    phrases="C2 losing phrase back: workflow/agents/implementer.md:74"
                ),
            ).replace(
                NOTHING_TO_DECIDE,
                "## Your decisions\n"
                "\n"
                "1 proposal\n"
                "\n"
                "1. Reword workflow/agents/implementer.md:74 to agree with commit-style (C2)\n"
                '   evidence: "One commit per red-green pass" at workflow/agents/implementer.md:74\n',
            ),
            FIRST_RUN_LABELS: "",
        }
    )


def test_the_say_backs_follow_the_labelling_calls_on_the_same_model():
    done = observed(
        **week_invocation(
            texts=FakeTexts.answering(
                {}, dispatch_changes(BEFORE_WEEK, BEFORE_WEEK, BEFORE_PERIOD)
            ),
            model=FakeModel.answering(week_answers(), "Says it after the labels."),
        )
    )

    assert done.pages[NOV9_WEEK] == NOV9_PAGE.replace(NO_ASKS, WEEK_ASKS).replace(
        NO_LOADED,
        loaded_section(
            texts=DISPATCH,
            rules=dispatch_line("Says it after the labels."),
            reach="changed with no workflow skill loaded: srv-weekly 100% (1 of 1)",
        ),
    )


def test_a_changed_answer_in_a_transcript_that_cannot_be_read_is_counted_unreadable():
    done = observed(
        **week_invocation(
            transcripts=FakeTranscripts.answering(week_points(), loads={SESSION: None})
        )
    )

    assert done.pages[NOV9_WEEK] == NOV9_PAGE.replace(NO_ASKS, WEEK_ASKS).replace(
        NO_LOADED,
        loaded_section(
            reach="changed with no workflow skill loaded: srv-weekly – (0 of 0, 1 unreadable)"
        ),
    )


def test_a_changed_answer_after_a_workflow_skill_loaded_is_not_counted():
    done = observed(
        **week_invocation(
            transcripts=FakeTranscripts.answering(week_points(), loads={SESSION: [2]})
        )
    )

    assert done.pages[NOV9_WEEK] == NOV9_PAGE.replace(NO_ASKS, WEEK_ASKS).replace(
        NO_LOADED,
        loaded_section(
            reach="changed with no workflow skill loaded: srv-weekly 0% (0 of 1)"
        ),
    )


OLD_LABELS = "2026-10-19T0000Z_2026-10-26T0000Z.labels.jsonl"
UNREADABLE_LABELS = "2026-10-12T0000Z_2026-10-19T0000Z.labels.jsonl"
THIRD_QUESTION = "Shall I land wf-r9?"
ACCEPTED_LINE = (
    f'commit_land via skill_message: 3 asks, all accepted, e.g. "{THIRD_QUESTION}"\n'
)
ACCEPTED_HEADING = "## Accepted every time"
SEVEN_DAYS_HEADING = f"{ACCEPTED_HEADING} (over 7 days of labels)"
DECISIONS_HEADING = "## Your decisions"


def sections(page):
    """The page's blocks by their first line, each without its trailing blank line."""
    blocks = re.split(r"(?m)^(?=## )", page)
    return {block.splitlines()[0]: block.rstrip("\n") + "\n" for block in blocks}


def accepted_of(done):
    found = sections(done.pages[FIRST_RUN_PAGE])
    return next(
        block
        for heading, block in found.items()
        if heading.startswith(ACCEPTED_HEADING)
    )


def third_accepted_ask():
    """This run's labelled point: the third accepted commit_land via skill_message ask."""
    return {
        "transcripts": FakeTranscripts.answering(
            [wr.point(id="H0003", project=OWN, line=3, question=THIRD_QUESTION)]
        ),
        "model": FakeModel.answering(
            jsonl(wr.answer(id="H0003", asked="commit_land", mechanism="skill_message"))
        ),
    }


def test_the_page_puts_the_accepted_section_between_the_asks_and_the_loaded_texts():
    done = observed()

    assert list(sections(done.pages[FIRST_RUN_PAGE])) == [
        "# Review 2026-11-16T0700Z to 2026-11-23T0700Z",
        "## Waiting on you",
        "## Asks",
        SEVEN_DAYS_HEADING,
        "## Loaded texts",
        DECISIONS_HEADING,
    ]


def test_two_accepted_asks_in_an_older_sidecar_and_this_runs_third_are_listed():
    done = observed(
        store=FakeStore.holding({OLD_LABELS: jsonl(*wr.accepted_asks(2))}),
        **third_accepted_ask(),
    )

    assert accepted_of(done) == f"{ACCEPTED_HEADING}\n\n{ACCEPTED_LINE}"


def test_the_listed_group_is_proposed_in_your_decisions_with_its_evidence():
    done = observed(
        store=FakeStore.holding({OLD_LABELS: jsonl(*wr.accepted_asks(2))}),
        **third_accepted_ask(),
    )

    assert sections(done.pages[FIRST_RUN_PAGE])[DECISIONS_HEADING] == (
        f"{DECISIONS_HEADING}\n"
        "\n"
        "1 proposal\n"
        "\n"
        "1. Stop asking commit_land via skill_message? 3 of 3 accepted in 28 days\n"
        "   evidence: /home/u/.claude/projects/p/s.jsonl:3\n"
    )


def test_an_unreadable_sidecar_is_named_in_the_section_and_left_as_it_was():
    done = observed(store=FakeStore.holding({UNREADABLE_LABELS: "not json"}))

    assert done == run(
        pages={
            FIRST_RUN_PAGE: DEFAULT_PAGE.replace(
                NONE_ACCEPTED,
                f"{SEVEN_DAYS_HEADING}\n"
                "\n"
                "none\n"
                f"skipped tmp/weekly-review/{UNREADABLE_LABELS}: labels unreadable\n",
            ),
            FIRST_RUN_LABELS: "",
            UNREADABLE_LABELS: "not json",
        }
    )


def test_an_earliest_sidecar_inside_the_window_says_how_many_days_of_labels_there_are():
    done = observed(
        store=FakeStore.holding({NOV9_LABELS: jsonl(*wr.accepted_asks(3))}),
    )

    assert accepted_of(done) == (
        f"{ACCEPTED_HEADING} (over 14 days of labels)\n"
        "\n"
        "commit_land via skill_message: 3 asks, all accepted"
        f', e.g. "{wr.accepted_row()["question"]}"\n'
    )


def test_this_runs_own_sidecar_from_an_earlier_run_is_not_read_again():
    done = observed(
        store=FakeStore.holding({FIRST_RUN_LABELS: jsonl(*wr.accepted_asks(3))}),
    )

    assert accepted_of(done) == NONE_ACCEPTED


def test_a_phrase_hit_is_proposal_one_and_the_accepted_group_proposal_two():
    implementer = "\n".join(
        ["Filler line."] * 73 + ["Rule: One commit per red-green pass, always."]
    )

    done = observed(
        store=FakeStore.holding({OLD_LABELS: jsonl(*wr.accepted_asks(2))}),
        texts=FakeTexts.answering(
            {"workflow/agents/implementer.md": implementer + "\n"}, Changes([], {})
        ),
        **third_accepted_ask(),
    )

    assert sections(done.pages[FIRST_RUN_PAGE])[DECISIONS_HEADING] == (
        f"{DECISIONS_HEADING}\n"
        "\n"
        "2 proposals\n"
        "\n"
        "1. Reword workflow/agents/implementer.md:74 to agree with commit-style (C2)\n"
        '   evidence: "One commit per red-green pass" at workflow/agents/implementer.md:74\n'
        "2. Stop asking commit_land via skill_message? 3 of 3 accepted in 28 days\n"
        "   evidence: /home/u/.claude/projects/p/s.jsonl:3\n"
    )


def test_a_repo_that_cannot_be_read_is_refused_and_nothing_is_written():
    done = observed(
        texts=FakeTexts.refusing(refusal("git log failed with exit code 128", 1)),
        store=FakeStore.holding({EARLIER: "earlier"}),
    )

    assert done == run(
        exit_code=1,
        stderr="weekly-review: git log failed with exit code 128\n",
        pages={EARLIER: "earlier"},
    )


def test_help_prints_the_crontab_line_with_the_repo_root_and_does_nothing_else():
    done = observed(
        argv=["--help"],
        bd=FakeBd.unreachable(),
        store=FakeStore.unreachable(),
        transcripts=FakeTranscripts.unreachable(),
        texts=FakeTexts.unreachable(),
        model=FakeModel.unreachable(),
    )

    assert done == run(
        stdout="Run weekly from crontab:\n0 7 * * 1 cd /srv/weekly && script/weekly-review\n",
        pages={},
    )


def test_help_shell_quotes_a_repo_root_that_contains_a_space():
    done = observed(
        argv=["--help"],
        root=Path("/srv/my weekly"),
        bd=FakeBd.unreachable(),
        store=FakeStore.unreachable(),
    )

    assert done == run(
        stdout="Run weekly from crontab:\n0 7 * * 1 cd '/srv/my weekly' && script/weekly-review\n",
        pages={},
    )
