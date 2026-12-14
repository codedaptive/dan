"""cmd_up's starts (work order up-stagger): up starts its staff one at a time, each waiting for the one before to show
its first turn or for START_STAGGER_S, and resumes per start_resumes with --resume standing in for the manifest's
resume. Unit tests: a fake team, runtime, clock and sleep; the log goes to an in-memory sink."""
from types import SimpleNamespace
from unittest import mock

import pytest
from codeteam2 import cli
from dan.testing.stagger import A_NO_TURN, A_TURNED, ABSENT, Clock, FakeRuntime, FakeTeam


def up(views, state=None, resume=False):
    clock = Clock()
    team = FakeTeam(["a", "b"], state or {})
    rt = FakeRuntime(team, clock, views)
    args = SimpleNamespace(if_was_up=False, loop_only=False, targets=[], resume=resume, no_loop=True)
    with mock.patch("codeteam2.program.clock.now", clock.now), mock.patch("codeteam2.program.clock.sleep", clock.sleep), \
            mock.patch("builtins.print"):
        cli.cmd_up(team, rt, args)
    return rt, clock


@pytest.mark.parametrize("views, state, resume, starts, resumes, sleeps, wait_log", [
    pytest.param([ABSENT, A_NO_TURN, A_TURNED], None, False,
                 [("a", False, 1000.0, 1), ("b", False, 1002.0, 3)], None, [1, 1],
                 "start Coord-b waits: a started 0s ago and has not shown its first turn", id="first-turn"),
    pytest.param([ABSENT, A_TURNED], {"a": {"sid": "s-a", "agents_resume": True}, "b": {"sid": "s-b"}},
                 False, None, [("a", True), ("b", False)], None, None, id="agents-resume"),
    pytest.param([ABSENT, A_TURNED], {"a": {"sid": "s-a"}}, True,
                 None, [("a", True), ("b", False)], None, None, id="resume-flag"),
])
def test_cmd_up_stagger(views, state, resume, starts, resumes, sleeps, wait_log):
    rt, clock = up(views, state=state, resume=resume)
    if starts is not None:
        assert rt.starts == starts
        assert wait_log in rt.logs
    if resumes is not None:
        assert [(k, r) for k, r, _, _ in rt.starts] == resumes
    if sleeps is not None:
        assert clock.sleeps == sleeps
