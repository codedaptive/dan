"""Wake's detached launch, its no-focus notice and sleep's unlimited wait, with no real processes."""
import importlib
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import plugin  # noqa: E402

# cmd_sleep looks these names up in its own module (the package re-exports the function, so import the module).
SLEEP = importlib.import_module("codeteam2.plugin.cmd_sleep")


MANIFEST = "demo.toml"
AGENT = "target"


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


def test_sleep_runs_without_time_limit():
    result = subprocess.CompletedProcess([], 0, stdout="asleep", stderr="")
    with mock.patch.object(SLEEP, "focused_team", return_value=MANIFEST), \
            mock.patch.object(SLEEP, "focused_agent", return_value=AGENT), \
            mock.patch.object(plugin.subprocess, "run", return_value=result) as run, \
            mock.patch.object(SLEEP, "notify") as notify:
        plugin.cmd_sleep(SimpleNamespace())

    assert run.call_count == 1
    assert run.call_args.args == ([sys.executable, str(plugin.CODETEAM2), "sleep", MANIFEST, AGENT],)
    assert run.call_args.kwargs.get("capture_output") is True
    assert run.call_args.kwargs.get("text") is True
    assert run.call_args.kwargs.get("timeout") is None
    notify.assert_called_once_with("codeteam sleep", "asleep")
