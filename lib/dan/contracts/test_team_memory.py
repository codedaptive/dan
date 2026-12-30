# codechi:test zit
import time
from collections.abc import Callable

import pytest

from dan.model.decision import Decision
from dan.model.handoff import Handoff
from dan.model.milestone_status import MilestoneStatus
from dan.model.question_record import QuestionRecord
from dan.model.retire_outcome import RetireOutcome
from dan.model.team_memory_error import TeamMemoryError
from dan.ports.team_memory import TeamMemory
from dan.timefmt.stamp import Stamp, stamp


@pytest.mark.parametrize("outcome", ["answered", "withdrawn"])
def test_questions(team_memory: TeamMemory, outcome: str):
    first = QuestionRecord("q1", "2026-01-01", "A", "First? options: yes, no")
    second = QuestionRecord("q2", "2026-01-02", "B", "Second?", origin="shared")
    third = QuestionRecord("q3", "2026-01-03", "C", "Third?")
    for question in (first, second, third):
        team_memory.ask(question)
    assert team_memory.open_questions() == [first, second, third]
    assert team_memory.used("q2") is True
    assert team_memory.used("missing") is False
    with pytest.raises(TeamMemoryError):
        team_memory.ask(QuestionRecord("q2", "2026-01-04", "D", "Duplicate?"))
    assert team_memory.open_questions() == [first, second, third]
    team_memory.close("q2", outcome, "Done", "2026-01-05", "D")
    assert team_memory.open_questions() == [first, third]
    assert team_memory.used("q2") is True
    with pytest.raises(TeamMemoryError):
        team_memory.ask(QuestionRecord("q2", "2026-01-06", "E", "Again?"))
    with pytest.raises(TeamMemoryError):
        team_memory.close("q2", outcome, "Again", "2026-01-07", "E")
    with pytest.raises(TeamMemoryError):
        team_memory.close("missing", outcome, "Missing", "2026-01-07", "E")
    assert team_memory.open_questions() == [first, third]
    assert team_memory.used("q2") is True
    assert team_memory.used("missing") is False
    assert team_memory.stray_lines() == []


def test_stores_apart(team_memory: TeamMemory, other_memory: TeamMemory) -> None:
    team_memory.ask(QuestionRecord("q1", "2026-01-01", "A", "First?"))
    before = stamp(time.time(), Stamp.UTC)
    team_memory.write_handoff(Handoff("A", stamp(time.time(), Stamp.UTC), "First"))
    after = stamp(time.time(), Stamp.UTC)
    team_memory.decide(Decision("Release Plan", "2026-01-01", "A", "Proceed"))
    team_memory.set_milestone_status(MilestoneStatus("2026-01-01", "A", "Started"))

    assert other_memory.open_questions() == []
    assert other_memory.used("q1") is False
    assert other_memory.handoff("A") is None
    assert other_memory.decisions() == []
    assert other_memory.milestone_status() is None

    other_memory.write_handoff(Handoff("A", stamp(time.time(), Stamp.UTC), "Second"))
    handoff = team_memory.handoff("A")
    assert handoff is not None
    assert (handoff.seat, handoff.text) == ("A", "First")
    assert before <= handoff.written_at <= after


def test_stray_lines(stray_memory: TeamMemory) -> None:
    question = QuestionRecord("q1", "2026-01-01", "A", "First?")
    stray_memory.ask(question)
    assert stray_memory.stray_lines() == ["- not a question"]
    assert stray_memory.open_questions() == [question]


def test_handoff(team_memory: TeamMemory):
    assert team_memory.handoff("missing") is None
    before = stamp(time.time(), Stamp.UTC)
    team_memory.write_handoff(Handoff("A", stamp(time.time(), Stamp.UTC), "First"))
    team_memory.write_handoff(Handoff("B", stamp(time.time(), Stamp.UTC), "Other"))
    after = stamp(time.time(), Stamp.UTC)
    for seat, text in (("A", "First"), ("B", "Other")):
        handoff = team_memory.handoff(seat)
        assert handoff is not None
        assert (handoff.seat, handoff.text) == (seat, text)
        assert before <= handoff.written_at <= after
    other = team_memory.handoff("B")
    team_memory.write_handoff(Handoff("A", stamp(time.time(), Stamp.UTC), "Replacement"))
    after = stamp(time.time(), Stamp.UTC)
    for seat, text in (("A", "Replacement"), ("B", "Other")):
        handoff = team_memory.handoff(seat)
        assert handoff is not None
        assert (handoff.seat, handoff.text) == (seat, text)
        assert before <= handoff.written_at <= after
    assert team_memory.handoff("B") == other


@pytest.mark.parametrize("first_line", ["2026-01-01", "not a time"], ids=["bare-date", "free-text"])
def test_handoff_invalid_first_line(raw_handoff_memory, first_line: str) -> None:
    memory, path = raw_handoff_memory("A", first_line + "\nOld")
    with pytest.raises(TeamMemoryError) as error:
        memory.handoff("A")
    assert str(path) in str(error.value)


@pytest.mark.parametrize(
    ("words", "replaced", "expected"),
    [
        ("", False, [
            Decision("Build Queue", "2026-01-03", "D", "Tie"),
            Decision("Release Plan", "2026-01-03", "E", "Latest"),
            Decision("Other", "2026-01-02", "B", "Untouched"),
        ]),
        ("", True, [
            Decision("Build Queue", "2026-01-03", "D", "Tie"),
            Decision("Release Plan", "2026-01-03", "E", "Latest"),
            Decision("Release Plan", "2026-01-03", "C", "New", "2026-01-03"),
            Decision("Other", "2026-01-02", "B", "Untouched"),
            Decision("Release Plan", "2026-01-01", "A", "Old", "2026-01-03"),
        ]),
        ("Release Build", False, []),
        ("pLa ReLe", False, [Decision("Release Plan", "2026-01-03", "E", "Latest")]),
        ("pLa ReLe", True, [
            Decision("Release Plan", "2026-01-03", "E", "Latest"),
            Decision("Release Plan", "2026-01-03", "C", "New", "2026-01-03"),
            Decision("Release Plan", "2026-01-01", "A", "Old", "2026-01-03"),
        ]),
    ],
)
def test_decisions(team_memory: TeamMemory, words: str, replaced: bool, expected: list[Decision],
                   assert_decisions: Callable[[list[Decision], list[Decision]], None]):
    assert team_memory.decide(Decision("Release Plan", "2026-01-01", "A", "Old")) == []
    assert team_memory.decide(Decision("Other", "2026-01-02", "B", "Untouched")) == []
    assert team_memory.decide(Decision("Release Plan", "2026-01-03", "C", "New")) == []
    assert team_memory.decide(Decision("Build Queue", "2026-01-03", "D", "Tie")) == []
    assert team_memory.decide(Decision("Release Plan", "2026-01-03", "E", "Latest")) == []
    assert_decisions(team_memory.decisions(words, replaced), expected)
    assert_decisions(team_memory.decisions(), [
        Decision("Build Queue", "2026-01-03", "D", "Tie"),
        Decision("Release Plan", "2026-01-03", "E", "Latest"),
        Decision("Other", "2026-01-02", "B", "Untouched"),
    ])


@pytest.mark.parametrize(
    ("decision", "error"),
    [
        (Decision("Release\nPlan", "2026-01-01", "A", "Old"), "decision subject holds a line break"),
        (Decision("Release | Plan", "2026-01-01", "A", "Old"), 'decision subject holds " | "'),
        (Decision("Release Plan |", "2026-01-01", "A", "Old"), 'decision subject holds " | "'),
        (Decision("Release Plan", "2026\n01", "A", "Old"), "decision date holds a line break"),
        (Decision("Release Plan", "2026 | 01", "A", "Old"), 'decision date holds " | "'),
        (Decision("Release Plan", "2026-01-01", "A\nB", "Old"), "decision who holds a line break"),
        (Decision("Release Plan", "2026-01-01", "A | B", "Old"), 'decision who holds " | "'),
        (Decision("Release Plan", "2026-01-01", "A", "Old\nnew"), "decision text holds a line break"),
    ],
)
def test_decide_refused(team_memory: TeamMemory, store_state: Callable[[], object],
                        decision: Decision, error: str) -> None:
    before = store_state()
    with pytest.raises(TeamMemoryError) as caught:
        team_memory.decide(decision)
    assert str(caught.value) == error
    assert store_state() == before

    team_memory.decide(Decision("Release Plan", "2026-01-01", "A", "Old"))
    team_memory.decide(Decision("Release Plan", "2026-01-03", "C", "New"))
    before = store_state()
    with pytest.raises(TeamMemoryError) as caught:
        team_memory.decide(decision)
    assert str(caught.value) == error
    assert store_state() == before


@pytest.mark.parametrize("state", [
    pytest.param("settled", id="settled"),
    pytest.param("still active", id="still-active"),
    pytest.param("unknown", id="unknown"),
])
def test_fake_retire_outcomes(failing_retire_memory, state: str) -> None:
    memory = failing_retire_memory([RetireOutcome(state, "f1", "retire failed")])
    assert memory.decide(Decision("Release Plan", "2026-01-01", "A", "Old")) == [
        RetireOutcome(state, "f1", "retire failed")]
    assert memory.set_milestone_status(MilestoneStatus("2026-01-01", "A", "Started")) == [
        RetireOutcome(state, "f1", "retire failed")]


def test_milestone_status(team_memory: TeamMemory, blank_who: bool) -> None:
    assert team_memory.milestone_status() is None
    assert team_memory.set_milestone_status(MilestoneStatus("2026-01-01", "A", "Started")) == []
    assert team_memory.milestone_status() == MilestoneStatus("2026-01-01", "" if blank_who else "A", "Started")
    assert team_memory.set_milestone_status(MilestoneStatus("2026-01-02", "B", "Finished")) == []
    assert team_memory.milestone_status() == MilestoneStatus("2026-01-02", "" if blank_who else "B", "Finished")
