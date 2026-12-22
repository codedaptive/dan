# codechi:test zit
from collections.abc import Callable

import pytest

from dan.model.decision import Decision
from dan.model.handoff import Handoff
from dan.model.milestone_status import MilestoneStatus
from dan.model.question_record import QuestionRecord
from dan.model.team_memory_error import TeamMemoryError
from dan.ports.team_memory import TeamMemory


@pytest.mark.parametrize("outcome", ["answered", "withdrawn"])
def test_questions(team_memory: TeamMemory, outcome: str):
    first = QuestionRecord("q1", "2026-01-01", "A", "First? options: yes, no")
    second = QuestionRecord("q2", "2026-01-02", "B", "Second?")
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


def test_stray_lines(stray_memory: TeamMemory) -> None:
    question = QuestionRecord("q1", "2026-01-01", "A", "First?")
    stray_memory.ask(question)
    assert stray_memory.stray_lines() == ["- not a question"]
    assert stray_memory.open_questions() == [question]


def test_handoff(team_memory: TeamMemory):
    assert team_memory.handoff("missing") is None
    team_memory.write_handoff(Handoff("A", "2026-01-01", "First"))
    team_memory.write_handoff(Handoff("B", "2026-01-02", "Other"))
    assert team_memory.handoff("A") == Handoff("A", "2026-01-01", "First")
    assert team_memory.handoff("B") == Handoff("B", "2026-01-02", "Other")
    team_memory.write_handoff(Handoff("A", "2026-01-03", "Replacement"))
    assert team_memory.handoff("A") == Handoff("A", "2026-01-03", "Replacement")
    assert team_memory.handoff("B") == Handoff("B", "2026-01-02", "Other")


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
    team_memory.decide(Decision("Release Plan", "2026-01-01", "A", "Old"))
    team_memory.decide(Decision("Other", "2026-01-02", "B", "Untouched"))
    team_memory.decide(Decision("Release Plan", "2026-01-03", "C", "New"))
    team_memory.decide(Decision("Build Queue", "2026-01-03", "D", "Tie"))
    team_memory.decide(Decision("Release Plan", "2026-01-03", "E", "Latest"))
    assert_decisions(team_memory.decisions(words, replaced), expected)
    assert_decisions(team_memory.decisions(), [
        Decision("Build Queue", "2026-01-03", "D", "Tie"),
        Decision("Release Plan", "2026-01-03", "E", "Latest"),
        Decision("Other", "2026-01-02", "B", "Untouched"),
    ])


def test_milestone_status(team_memory: TeamMemory):
    assert team_memory.milestone_status() is None
    team_memory.set_milestone_status(MilestoneStatus("2026-01-01", "A", "Started"))
    assert team_memory.milestone_status() == MilestoneStatus("2026-01-01", "A", "Started")
    team_memory.set_milestone_status(MilestoneStatus("2026-01-02", "B", "Finished"))
    assert team_memory.milestone_status() == MilestoneStatus("2026-01-02", "B", "Finished")
