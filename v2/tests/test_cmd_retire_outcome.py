# codechi:test zut
from types import SimpleNamespace

import pytest

from codeteam2.lazy_team_memory import LazyTeamMemory
from dan.cli.cmd_decide import cmd_decide
from dan.cli.cmd_milestone_status import cmd_milestone_status
from dan.fakes.team_memory import FakeTeamMemory
from dan.model.decision import Decision
from dan.model.milestone_status import MilestoneStatus
from dan.model.retire_outcome import RetireOutcome


CASES = [
    pytest.param([], [], None, id="empty"),
    pytest.param([RetireOutcome("settled", "f1", "replaced")],
                 ["retire f1: settled (replaced)"], None, id="settled"),
    pytest.param([RetireOutcome("still active", "f2", "conflict")],
                 ["retire f2: still active (conflict)"], 1, id="still-active"),
    pytest.param([RetireOutcome("unknown", "f3", "unavailable")],
                 ["retire f3: unknown (unavailable)"], 1, id="unknown"),
    pytest.param([RetireOutcome("settled", "f1", "replaced"),
                  RetireOutcome("unknown", "f3", "unavailable")],
                 ["retire f1: settled (replaced)", "retire f3: unknown (unavailable)"],
                 1, id="mixed"),
    pytest.param([RetireOutcome("still active", "f4", "")],
                 ["retire f4: still active"], 1, id="empty-reason"),
]


@pytest.mark.parametrize("outcomes, lines, exit_code", CASES)
def test_cmd_decide_retire_outcome(memory_verbs, outcomes, lines, exit_code):
    s = memory_verbs("orc", memory=FakeTeamMemory(retire_failures=outcomes),
                     roles={"orc": "repo-orchestrator"})
    args = SimpleNamespace(subject="scope", text=["new", "choice"], by=None, scope="repo")
    no_exit = object()
    actual_exit = no_exit
    try:
        cmd_decide(s.ports, s.team, None, args)
    except SystemExit as error:
        actual_exit = error.code
    assert s.team.memory.decisions() == [Decision("scope", "2026-01-01", "orc", "new choice")]
    assert s.output == ["- scope | 2026-01-01 | orc | new choice", *lines]
    assert actual_exit is no_exit if exit_code is None else actual_exit == exit_code


@pytest.mark.parametrize("outcomes, lines, exit_code", CASES)
def test_cmd_milestone_status_retire_outcome(memory_verbs, outcomes, lines, exit_code):
    s = memory_verbs("orc", memory=FakeTeamMemory(retire_failures=outcomes),
                     roles={"orc": "repo-orchestrator"})
    args = SimpleNamespace(text=["on", "track"], scope="repo")
    no_exit = object()
    actual_exit = no_exit
    try:
        cmd_milestone_status(s.ports, s.team, None, args)
    except SystemExit as error:
        actual_exit = error.code
    assert s.team.memory.milestone_status() == MilestoneStatus("2026-01-01", "orc", "on track")
    assert s.output == lines
    assert actual_exit is no_exit if exit_code is None else actual_exit == exit_code


@pytest.mark.parametrize("method, record", [
    pytest.param("decide", Decision("scope", "2026-01-01", "orc", "new choice"), id="decide"),
    pytest.param("set_milestone_status", MilestoneStatus("2026-01-01", "orc", "on track"),
                 id="milestone-status"),
])
def test_lazy_team_memory_forwards_retire_outcomes(method, record):
    memory = LazyTeamMemory(lambda: FakeTeamMemory(retire_failures=[
        RetireOutcome("settled", "f1", "replaced"),
        RetireOutcome("unknown", "f3", "unavailable"),
    ]))
    assert getattr(memory, method)(record) == [
        RetireOutcome("settled", "f1", "replaced"),
        RetireOutcome("unknown", "f3", "unavailable"),
    ]
