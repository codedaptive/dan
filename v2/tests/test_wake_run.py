# codechi:test rit
"""Wake's detached launch, its no-focus notice and sleep's unlimited wait, with no real processes."""
import sys
from types import SimpleNamespace
from unittest import mock

import pytest

from dan.model.process import Result
from dan.plugin import cmd_wake as wake, cmd_sleep as sleep
from dan.team.constants import CODETEAM2
from dan.testing.commands import plugin_inputs


MANIFEST = "demo.toml"
AGENT = "target"


def test_wake_detaches_and_returns_without_waiting():
    ports = plugin_inputs()
    with mock.patch.object(wake, "focused_team", return_value=MANIFEST), \
            mock.patch.object(wake, "focused_agent", return_value=AGENT), \
            mock.patch.object(ports.proc, "spawn_detached") as popen, \
            mock.patch.object(ports.proc, "run") as run, \
            mock.patch.object(ports.panes, "notify") as notify:
        wake.cmd_wake(ports, SimpleNamespace())

    popen.assert_called_once_with(
        [sys.executable, str(CODETEAM2), "plugin", "wake-run", MANIFEST, AGENT],
    )
    run.assert_not_called()
    notify.assert_called_once()
    assert notify.call_args.args[0] == "codeteam wake"
    assert AGENT in notify.call_args.args[1]


@pytest.mark.parametrize("team,agent", [(MANIFEST, None), (None, AGENT)])
def test_wake_without_focus_notifies_without_starting(team, agent):
    ports = plugin_inputs()
    with mock.patch.object(wake, "focused_team", return_value=team), \
            mock.patch.object(wake, "focused_agent", return_value=agent), \
            mock.patch.object(ports.proc, "spawn_detached") as popen, \
            mock.patch.object(ports.proc, "run") as run, \
            mock.patch.object(ports.panes, "notify") as notify:
        wake.cmd_wake(ports, SimpleNamespace())

    popen.assert_not_called()
    run.assert_not_called()
    notify.assert_called_once_with("codeteam", "launch: focus a codeteam session's pane first")


def test_sleep_runs_without_time_limit():
    ports = plugin_inputs()
    result = Result(0, b"asleep")
    with mock.patch.object(sleep, "focused_team", return_value=MANIFEST), \
            mock.patch.object(sleep, "focused_agent", return_value=AGENT), \
            mock.patch.object(ports.proc, "run", return_value=result) as run, \
            mock.patch.object(ports.panes, "notify") as notify:
        sleep.cmd_sleep(ports, SimpleNamespace())

    assert run.call_count == 1
    assert run.call_args.args == ([sys.executable, str(CODETEAM2), "sleep", MANIFEST, AGENT],)
    assert run.call_args.kwargs["capture"] == "both"
    assert result.text() == "asleep"
    assert run.call_args.kwargs.get("timeout") is None
    notify.assert_called_once_with("codeteam sleep", "asleep")
