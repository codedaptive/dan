"""Wake's detached launch, its no-focus notice and sleep's 120 s timeout, with no real processes."""
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import plugin  # noqa: E402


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


@pytest.mark.parametrize("rest", [[MANIFEST, AGENT, "extra"], [MANIFEST]], ids=["extra", "missing"])
def test_wake_run_rejects_wrong_argument_count_without_launching(rest):
    result = subprocess.CompletedProcess([], 0, stdout="launched", stderr="")
    with mock.patch.object(plugin.subprocess, "run", return_value=result) as run, \
            mock.patch.object(plugin, "notify") as notify:
        with pytest.raises(ValueError):
            plugin.main(["wake-run", *rest])

    run.assert_not_called()
    notify.assert_not_called()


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
