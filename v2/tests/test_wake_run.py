"""Wake's detached launch and its unbounded stagger wait, with no real processes."""
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import cli, plugin  # noqa: E402
from test_cmd_up_stagger import Clock, FakeRuntime, FakeTeam  # noqa: E402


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
    notifications = []

    def run_launch(argv, **kwargs):
        assert argv[2:] == ["launch", MANIFEST, AGENT]
        began = clock.t
        cli.cmd_launch(team, rt, SimpleNamespace(targets=[AGENT], now=False, resume=False))
        if kwargs["timeout"] is not None and clock.t - began > kwargs["timeout"]:
            raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
        return subprocess.CompletedProcess(argv, 0, stdout="started", stderr="")

    def run_child(argv, **kwargs):
        assert argv[2:3] == ["plugin"]
        plugin.main(argv[3:])
        return mock.Mock()

    timeout = None
    with mock.patch.object(plugin, "focused_team", return_value=MANIFEST), \
            mock.patch.object(plugin, "focused_agent", return_value=AGENT), \
            mock.patch.object(plugin.subprocess, "Popen", side_effect=run_child), \
            mock.patch.object(plugin.subprocess, "run", side_effect=run_launch), \
            mock.patch.object(plugin, "notify", side_effect=lambda *args: notifications.append(args)), \
            mock.patch("codeteam2.scheduler.ts", clock.now), \
            mock.patch("codeteam2.up_start.time.sleep", clock.sleep):
        try:
            plugin.cmd_wake(SimpleNamespace())
        except subprocess.TimeoutExpired as exc:
            timeout = exc

    assert timeout is None
    assert [(key, at) for key, _, at, _ in rt.starts] == [("target", 1150.0)]
    assert ("codeteam launch", "started") in notifications


def test_wake_detaches_and_returns_without_waiting():
    with mock.patch.object(plugin, "focused_team", return_value=MANIFEST), \
            mock.patch.object(plugin, "focused_agent", return_value=AGENT), \
            mock.patch.object(plugin.subprocess, "Popen") as popen, \
            mock.patch.object(plugin.subprocess, "run") as run, \
            mock.patch.object(plugin, "notify") as notify:
        plugin.cmd_wake(SimpleNamespace())

    popen.assert_called_once_with(
        [sys.executable, str(plugin.CODETEAM2), "plugin", "wake-run", MANIFEST, AGENT],
        start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    run.assert_not_called()
    notify.assert_called_once()
    assert notify.call_args.args[0] == "codeteam wake"
    assert AGENT in notify.call_args.args[1]


@pytest.mark.parametrize("team,agent", [(MANIFEST, None), (None, AGENT)])
def test_wake_without_focus_notifies_without_starting(team, agent):
    with mock.patch.object(plugin, "focused_team", return_value=team), \
            mock.patch.object(plugin, "focused_agent", return_value=agent), \
            mock.patch.object(plugin.subprocess, "Popen") as popen, \
            mock.patch.object(plugin.subprocess, "run") as run, \
            mock.patch.object(plugin, "notify") as notify:
        plugin.cmd_wake(SimpleNamespace())

    popen.assert_not_called()
    run.assert_not_called()
    notify.assert_called_once_with("codeteam", "launch: focus a codeteam session's pane first")


@pytest.mark.parametrize("stdout,stderr,expected", [
    ("prefix" + "x" * 300, "", "x" * 300),
    ("", " error ", "error"),
    ("", "", "done"),
])
def test_wake_run_launches_without_timeout_and_notifies_output(stdout, stderr, expected):
    assert "wake-run" in plugin.COMMANDS
    result = subprocess.CompletedProcess([], 0, stdout=stdout, stderr=stderr)
    with mock.patch.object(plugin.subprocess, "run", return_value=result) as run, \
            mock.patch.object(plugin, "notify") as notify:
        plugin.main(["wake-run", MANIFEST, AGENT])

    run.assert_called_once_with([sys.executable, str(plugin.CODETEAM2), "launch", MANIFEST, AGENT],
                                capture_output=True, text=True, timeout=None)
    notify.assert_called_once_with("codeteam launch", expected)


def test_sleep_keeps_its_120_second_timeout():
    result = subprocess.CompletedProcess([], 0, stdout="asleep", stderr="")
    with mock.patch.object(plugin, "focused_team", return_value=MANIFEST), \
            mock.patch.object(plugin, "focused_agent", return_value=AGENT), \
            mock.patch.object(plugin.subprocess, "run", return_value=result) as run, \
            mock.patch.object(plugin, "notify") as notify:
        plugin.cmd_sleep(SimpleNamespace())

    run.assert_called_once_with([sys.executable, str(plugin.CODETEAM2), "sleep", MANIFEST, AGENT],
                                capture_output=True, text=True, timeout=120)
    notify.assert_called_once_with("codeteam sleep", "asleep")
