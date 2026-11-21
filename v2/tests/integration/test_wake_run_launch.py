"""Wake's launch across plugin, wake_run, cli launch and the start stagger, with fake processes, clock and sleep."""
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codeteam2 import cli, plugin  # noqa: E402
from test_cmd_up_stagger import Clock, FakeRuntime, FakeTeam  # noqa: E402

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


@pytest.mark.parametrize("rest", [[MANIFEST, AGENT, "extra"], [MANIFEST]], ids=["extra", "missing"])
def test_wake_run_rejects_wrong_argument_count_without_launching(rest):
    result = subprocess.CompletedProcess([], 0, stdout="launched", stderr="")
    with mock.patch.object(plugin.subprocess, "run", return_value=result) as run, \
            mock.patch.object(plugin, "notify") as notify:
        with pytest.raises(ValueError):
            plugin.main(["wake-run", *rest])

    run.assert_not_called()
    notify.assert_not_called()
