# codechi:test zit
import pytest

from dan.model.decision import Decision
from dan.model.handoff import Handoff
from dan.model.milestone_status import MilestoneStatus
from dan.model.question_record import QuestionRecord
from dan.model.team_memory_error import TeamMemoryError
from dan.ports.team_memory import TeamMemory


@pytest.mark.parametrize("first_scope", ["repo", "central"])
def test_scope_isolation(repo_memory: TeamMemory, central_memory: TeamMemory, first_scope: str) -> None:
    first, second = ((repo_memory, central_memory) if first_scope == "repo"
                     else (central_memory, repo_memory))
    first_decision = Decision("Plan", "2026-01-01", "A", "First")
    second_decision = Decision("Plan", "2026-01-02", "B", "Second")
    first_status = MilestoneStatus("2026-01-01", "A", "Started")
    second_status = MilestoneStatus("2026-01-02", "B", "Finished")
    first.decide(first_decision)
    first.set_milestone_status(first_status)
    assert second.decisions() == []
    assert second.milestone_status() is None
    second.decide(second_decision)
    second.set_milestone_status(second_status)
    assert first.decisions() == [first_decision]
    status = first.milestone_status()
    assert status is not None
    assert (status.date, status.text) == (first_status.date, first_status.text)
    assert second.decisions() == [second_decision]
    status = second.milestone_status()
    assert status is not None
    assert (status.date, status.text) == (second_status.date, second_status.text)


@pytest.mark.parametrize("operation", ["write", "read"])
def test_central_refuses_handoff(repo_memory: TeamMemory, central_memory: TeamMemory, operation: str) -> None:
    repo_memory.write_handoff(Handoff("A", "2026-01-01T00:00:00Z", "Private"))
    with pytest.raises(TeamMemoryError):
        if operation == "write":
            central_memory.write_handoff(Handoff("A", "2026-01-02T00:00:00Z", "Central"))
        else:
            central_memory.handoff("A")
    handoff = repo_memory.handoff("A")
    assert handoff is not None
    assert handoff.seat == "A"
    assert handoff.text == "Private"


@pytest.mark.parametrize("operation", ["ask", "close", "open_questions", "used", "stray_lines"])
def test_central_refuses_questions(repo_memory: TeamMemory, central_memory: TeamMemory, operation: str) -> None:
    question = QuestionRecord("q1", "2026-12-24", "A", "What next?")
    repo_memory.ask(question)
    assert repo_memory.open_questions() == [question]
    if operation in ("ask", "close"):
        with pytest.raises(TeamMemoryError) as error:
            if operation == "ask":
                central_memory.ask(question)
            else:
                central_memory.close(question.id, "answered", "Done", "2026-12-24", "A")
        assert "central" in str(error.value)
        assert "questions.md" in str(error.value)
    elif operation == "open_questions":
        assert central_memory.open_questions() == []
    elif operation == "used":
        assert central_memory.used(question.id) is False
    else:
        assert central_memory.stray_lines() == []
    assert repo_memory.open_questions() == [question]


def test_repo_teams_apart(repo_memory: TeamMemory, other_team_repo: TeamMemory) -> None:
    teams = (
        (repo_memory, Decision("Plan", "2026-01-01", "A", "First"), MilestoneStatus("2026-01-01", "A", "Started"), "Alpha"),
        (other_team_repo, Decision("Plan", "2026-01-02", "B", "Other"), MilestoneStatus("2026-01-02", "B", "Finished"), "Beta"),
    )
    for memory, decision, status, text in teams:
        memory.decide(decision)
        memory.set_milestone_status(status)
        memory.write_handoff(Handoff("lead", "2026-01-01T00:00:00Z", text))
    for memory, decision, status, text in teams:
        assert memory.decisions() == [decision]
        actual_status = memory.milestone_status()
        assert actual_status is not None
        assert (actual_status.date, actual_status.text) == (status.date, status.text)
        handoff = memory.handoff("lead")
        assert handoff is not None
        assert (handoff.seat, handoff.text) == ("lead", text)


def test_central_teams_apart(central_memory: TeamMemory, other_team_central: TeamMemory) -> None:
    first = Decision("Plan", "2026-01-01", "A", "First")
    other = Decision("Plan", "2026-01-02", "B", "Other")
    replacement = Decision("Plan", "2026-01-03", "A", "Updated")
    first_status = MilestoneStatus("2026-01-01", "A", "Started")
    other_status = MilestoneStatus("2026-01-02", "B", "Finished")
    central_memory.decide(first)
    other_team_central.decide(other)
    central_memory.set_milestone_status(first_status)
    other_team_central.set_milestone_status(other_status)
    central_memory.decide(replacement)
    assert central_memory.decisions() == [replacement]
    assert other_team_central.decisions() == [other]
    assert central_memory.decisions(replaced=True) == [
        replacement, Decision("Plan", "2026-01-01", "A", "First", "2026-01-03")]
    assert other_team_central.decisions(replaced=True) == [other]
    status = central_memory.milestone_status()
    assert status is not None
    assert (status.date, status.text) == (first_status.date, first_status.text)
    status = other_team_central.milestone_status()
    assert status is not None
    assert (status.date, status.text) == (other_status.date, other_status.text)


@pytest.mark.parametrize("scope,kind,action", [
    ("repo", "decision", "read"), ("repo", "decision", "read-write"),
    ("repo", "milestone_status", "read"), ("repo", "milestone_status", "read-write"),
    ("central", "decision", "read"), ("central", "decision", "read-write"),
    ("central", "milestone_status", "read"), ("central", "milestone_status", "read-write"),
    ("repo", "handoff", "read"), ("repo", "handoff", "read-write"),
])
def test_other_team_refused(other_team_repo, other_team_central, other_team_access, scope, kind, action):
    store = other_team_repo if scope == "repo" else other_team_central
    store.decide(Decision("Plan", "2026-01-02", "B", "Other"))
    store.set_milestone_status(MilestoneStatus("2026-01-02", "B", "Finished"))
    if scope == "repo":
        store.write_handoff(Handoff("lead", "2026-01-02T00:00:00Z", "Beta"))
    refusal = other_team_access(scope, kind, action)
    if refusal is None:
        store.decide(Decision("Plan", "2026-01-03", "A", "Intruder"))
        store.set_milestone_status(MilestoneStatus("2026-01-03", "A", "Intruder"))
        if scope == "repo":
            store.write_handoff(Handoff("lead", "2026-01-03T00:00:00Z", "Intruder"))
    assert refusal == "CODETEAM_TEAM=team-a is not team team-b of /scratch/team.toml"
    assert store.decisions() == [Decision("Plan", "2026-01-02", "B", "Other")]
    status = store.milestone_status()
    assert status is not None and (status.date, status.text) == ("2026-01-02", "Finished")
    if scope == "repo":
        handoff = store.handoff("lead")
        assert handoff is not None and (handoff.seat, handoff.text) == ("lead", "Beta")
