# codechi:test rit
"""Launch staggering and wake-run notification policy at their respective interfaces."""
from dan.testing.commands import commands
from dan.cli.cmd_launch import cmd_launch
from dan.model.process import Result
from types import SimpleNamespace
from unittest import mock

import pytest

from dan.team.wake_run import wake_run
from dan.testing.stagger import Clock, FakeRuntime, FakeTeam


MANIFEST = "demo.toml"
AGENT = "target"


def test_wake_launch_survives_five_consecutive_held_starts():
    clock = Clock()
    team = FakeTeam([AGENT], {})

    def load_state():
        return {
            f"holder-{i}": {"starting_at": 1000.0 + 30 * i, "first_turn_seen": False,
                            "start_completion": 0, "start_term": "t1"}
            for i in range(5) if clock.t >= 1000.0 + 30 * i
        } | team.disk

    team.load_state = load_state
    views = [{AGENT: ("absent", None, None),
              **{f"holder-{i}": ("idle", None, 1, 0, "t1") for i in range(5)}}]
    rt = FakeRuntime(team, clock, views)
    cmd_launch(commands(clock=clock), team, rt, SimpleNamespace(targets=[AGENT], now=False, resume=False))
    assert [(key, at) for key, _, at, _ in rt.starts] == [("target", 1150.0)]


@pytest.mark.parametrize("stdout,stderr,expected", [
    ("prefix" + "x" * 300, "", "x" * 300),
    ("", " error ", "error"),
    ("", "", "done"),
])
def test_wake_run_launches_without_timeout_and_notifies_output(stdout, stderr, expected):
    launch = mock.Mock(return_value=Result(0, stdout.encode(), stderr.encode()))
    notify = mock.Mock()
    wake_run(launch, notify, SimpleNamespace(rest=[MANIFEST, AGENT]))
    launch.assert_called_once_with("launch", MANIFEST, AGENT, capture=True)
    notify.assert_called_once_with("codeteam launch", expected)


@pytest.mark.parametrize("rest", [[MANIFEST, AGENT, "extra"], [MANIFEST]], ids=["extra", "missing"])
def test_wake_run_rejects_wrong_argument_count_without_launching(rest):
    launch, notify = mock.Mock(), mock.Mock()
    with pytest.raises(ValueError):
        wake_run(launch, notify, SimpleNamespace(rest=rest))
    launch.assert_not_called()
    notify.assert_not_called()
