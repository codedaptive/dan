"""Wake's launch across plugin, wake_run, cli launch and the start stagger, with fake processes, clock and sleep."""
from dan.testing.commands import commands
from dan.cli.cmd_launch import cmd_launch
import os
from dan.model.process import Result
from dan.team.constants import CODETEAM2
from dan.plugin import cmd_wake as wake
from dan.testing.commands import plugin_inputs
import sys
from types import SimpleNamespace
from unittest import mock

import pytest

from codeteam2 import plugin_main as plugin
from dan.testing.stagger import Clock, FakeRuntime, FakeTeam

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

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
    ports = plugin_inputs(clock=clock)

    def run_launch(argv, **kwargs):
        assert argv[2:] == ["launch", MANIFEST, AGENT]
        cmd_launch(commands(clock=clock), team, rt, SimpleNamespace(targets=[AGENT], now=False, resume=False))
        return Result(0, b"started")

    def run_child(argv, **kwargs):
        assert argv[2:3] == ["plugin"]
        plugin.main(argv[3:], ports)
        return mock.Mock()

    with mock.patch.object(wake, "focused_team", return_value=MANIFEST), \
            mock.patch.object(wake, "focused_agent", return_value=AGENT), \
            mock.patch.object(ports.proc, "spawn_detached", side_effect=run_child), \
            mock.patch.object(ports.proc, "run", side_effect=run_launch), \
            mock.patch.object(ports.panes, "notify") as notify:
        wake.cmd_wake(ports, SimpleNamespace())

    assert [(key, at) for key, _, at, _ in rt.starts] == [("target", 1150.0)]
    notify.assert_any_call("codeteam launch", "started")


@pytest.mark.parametrize("stdout,stderr,expected", [
    ("prefix" + "x" * 300, "", "x" * 300),
    ("", " error ", "error"),
    ("", "", "done"),
])
def test_wake_run_launches_without_timeout_and_notifies_output(stdout, stderr, expected):
    assert "wake-run" in plugin.COMMANDS
    ports = plugin_inputs()
    result = Result(0, stdout.encode(), stderr.encode())
    with mock.patch.object(ports.proc, "run", return_value=result) as run, \
            mock.patch.object(ports.panes, "notify") as notify:
        plugin.main(["wake-run", MANIFEST, AGENT], ports)

    run.assert_called_once_with([sys.executable, str(CODETEAM2), "launch", MANIFEST, AGENT],
                                capture="both", stdin=None)
    notify.assert_called_once_with("codeteam launch", expected)


@pytest.mark.parametrize("rest", [[MANIFEST, AGENT, "extra"], [MANIFEST]], ids=["extra", "missing"])
def test_wake_run_rejects_wrong_argument_count_without_launching(rest):
    ports = plugin_inputs()
    result = Result(0, b"launched")
    with mock.patch.object(ports.proc, "run", return_value=result) as run, \
            mock.patch.object(ports.panes, "notify") as notify:
        with pytest.raises(ValueError):
            plugin.main(["wake-run", *rest], ports)

    run.assert_not_called()
    notify.assert_not_called()
