"""Unit tests for launch's staggered staff starts and its resume rule (up's, start_resumes), using a fake clock and runtime."""
from types import SimpleNamespace
from unittest import mock

from test_cmd_up_stagger import ABSENT, A_NO_TURN, A_TURNED, T0, Clock, FakeRuntime, FakeTeam
from codeteam2 import cli


def launch(views, state=None, resume=False, halt_after_first_sleep=False):
    clock = Clock()
    team = FakeTeam(["a", "b"], state or {})
    if halt_after_first_sleep:
        team.halted = lambda: clock.t > T0
    rt = FakeRuntime(team, clock, views)
    args = SimpleNamespace(targets=["a", "b"], now=False, resume=resume)
    with mock.patch("codeteam2.scheduler.ts", clock.now), mock.patch("codeteam2.up_start.time.sleep", clock.sleep), \
            mock.patch("builtins.print"):
        cli.cmd_launch(team, rt, args)
    return rt, clock


def test_team_halted_during_wait_does_not_start_b():
    rt, clock = launch([ABSENT, A_NO_TURN], halt_after_first_sleep=True)
    assert rt.starts == [("a", False, 1000.0, 1)]
    assert clock.sleeps == [1]


def test_b_starts_after_a_shows_its_first_turn():
    rt, clock = launch([ABSENT, A_NO_TURN, A_TURNED])
    assert rt.starts == [("a", False, 1000.0, 1), ("b", False, 1002.0, 3)]
    assert clock.sleeps == [1, 1]


def test_b_starts_thirty_seconds_after_a_that_never_turns():
    rt, clock = launch([ABSENT, A_NO_TURN])
    assert rt.starts == [("a", False, 1000.0, 1), ("b", False, 1030.0, 31)]
    assert clock.sleeps == [1] * 30


def test_resume_flag_resumes_only_recorded_conversations():
    rt, _ = launch([ABSENT, A_TURNED], state={"a": {"sid": "s-a"}}, resume=True)
    assert [(key, resume) for key, resume, _, _ in rt.starts] == [("a", True), ("b", False)]


def test_agents_resume_resumes_without_the_resume_flag():
    state = {"a": {"sid": "s-a", "agents_resume": True}}
    rt, _ = launch([ABSENT, A_TURNED], state=state, resume=False)
    assert [(key, resume) for key, resume, _, _ in rt.starts] == [("a", True), ("b", False)]
