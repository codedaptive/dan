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
    from dan.scheduler.record_start import record_start

    holders = [f"holder-{i}" for i in range(5)]
    team = FakeTeam([AGENT, *holders], {})
    views = [{key: ("idle", f"t{i + 2}", 0) for i, key in enumerate(holders)}]
    rt = FakeRuntime(team, clock, views)

    def load_state():
        state = team.disk.copy()
        for i, key in enumerate(holders):
            at = 1000.0 + 30 * i
            if clock.t >= at:
                state[key] = {"starting_at": at, "first_turn_seen": False}
                record_start(state[key], rt.terminals.get(key).address, at, "mail", None)
        return state

    team.load_state = load_state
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
