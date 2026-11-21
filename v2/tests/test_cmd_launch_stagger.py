"""Unit tests for launch's staggered staff starts and its resume rule (up's, start_resumes), using a fake clock and runtime."""
from types import SimpleNamespace
from unittest import mock

import pytest

from test_cmd_up_stagger import ABSENT, A_NO_TURN, A_TURNED, Clock, FakeRuntime, FakeTeam
from codeteam2 import cli


def launch(views, state=None, resume=False):
    clock = Clock()
    team = FakeTeam(["a", "b"], state or {})
    rt = FakeRuntime(team, clock, views)
    args = SimpleNamespace(targets=["a", "b"], now=False, resume=resume)
    with mock.patch("codeteam2.scheduler.ts", clock.now), mock.patch("codeteam2.up_start.time.sleep", clock.sleep), \
            mock.patch("builtins.print"):
        cli.cmd_launch(team, rt, args)
    return rt, clock


@pytest.mark.parametrize("views, state, resume, expected_starts, expected_resumes, expected_sleeps", [
    pytest.param([ABSENT, A_NO_TURN, A_TURNED], None, False,
                 [("a", False, 1000.0, 1), ("b", False, 1002.0, 3)], None, [1, 1], id="first-turn"),
    pytest.param([ABSENT, A_TURNED], {"a": {"sid": "s-a"}}, True, None,
                 [("a", True), ("b", False)], None, id="resume-flag"),
    pytest.param([ABSENT, A_TURNED], {"a": {"sid": "s-a", "agents_resume": True}}, False, None,
                 [("a", True), ("b", False)], None, id="agents-resume"),
])
def test_cmd_launch_stagger(views, state, resume, expected_starts, expected_resumes, expected_sleeps):
    rt, clock = launch(views, state=state, resume=resume)
    if expected_starts is not None:
        assert rt.starts == expected_starts
    if expected_resumes is not None:
        assert [(key, resumed) for key, resumed, _, _ in rt.starts] == expected_resumes
    if expected_sleeps is not None:
        assert clock.sleeps == expected_sleeps
