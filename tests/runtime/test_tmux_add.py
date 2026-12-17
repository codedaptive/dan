# codechi:test zit
"""bin/codeteam tmux_add alone (D524): it opens a window in a session that exists, otherwise it asks
dan.runtime.terminal_start to have Terminal start the server, and it starts the server detached when that
answers None. tmux and Terminal are isolated from the host.
"""
from types import SimpleNamespace

import pytest
from dan.fakes.clock import FakeClock
from dan.runtime import terminal_start
from dan.runtime.terminal import Terminal

CMD = "/bin/bash -l '/tmp/launch.sh'"
NEW_SESSION = ("tmux", "new-session", "-d", "-s", "team", "-n", "worker", "-x", "220", "-y", "60", CMD)
RENAME_OFF = [("tmux", "set-option", "-w", "-t", "=team:worker", "automatic-rename", "off"),
              ("tmux", "set-option", "-w", "-t", "=team:worker", "allow-rename", "off")]


@pytest.fixture
def terminal():
    command = Terminal(SimpleNamespace(clock=FakeClock(), platform="darwin", env={}))
    command.TMUX, command.TMUX_SOCKET = "tmux", "codeteam-ui"
    command.TERMINAL_APP, command.TMUX_START_WAIT_S = "Terminal", 60
    command.warn = pytest.fail
    return command


@pytest.fixture
def calls(terminal, monkeypatch):
    """has-session answers `session_up`; new-window and new-session answer `start_rc`; the share module's
    tmux_terminal_start records its arguments and answers `terminal`."""
    recorded = SimpleNamespace(events=[], session_up=False, start_rc=0, terminal=None, terminal_calls=[])

    def tmux(*args):
        recorded.events.append(("tmux", *args))
        if args[0] == "has-session":
            return SimpleNamespace(returncode=0 if recorded.session_up else 1, stdout="", stderr="")
        if args[0] in ("new-window", "new-session"):
            return SimpleNamespace(returncode=recorded.start_rc, stdout="", stderr="no space for new pane")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    def tmux_terminal_start(*args, **kwargs):
        recorded.terminal_calls.append((args, kwargs))
        recorded.events.append(("terminal",))
        return recorded.terminal

    monkeypatch.setattr(terminal, "tmux", tmux)
    monkeypatch.setattr(terminal, "tmux_setup", lambda: recorded.events.append(("setup",)))
    monkeypatch.setattr(terminal_start, "tmux_terminal_start", tmux_terminal_start)
    return recorded


def test_a_session_that_exists_gets_a_window_and_terminal_is_not_asked(terminal, calls):
    calls.session_up = True
    terminal.tmux_add("team", "worker", "/tmp/launch.sh")
    assert calls.events == [("tmux", "has-session", "-t", "=team"),
                            ("tmux", "new-window", "-d", "-t", "=team:", "-n", "worker", CMD), *RENAME_OFF]


def test_terminal_is_asked_with_the_session_the_command_and_a_60_s_wait(terminal, calls):
    calls.terminal = SimpleNamespace(returncode=0, stdout="", stderr="")
    terminal.tmux_add("team", "worker", "/tmp/launch.sh")
    (args, kwargs), = calls.terminal_calls
    assert args == ("team", "worker", CMD)
    assert (kwargs["wait_s"], kwargs["terminal_app"]) == (60, "Terminal")
    assert kwargs["tmux_bin"] == terminal.TMUX and kwargs["socket"] == terminal.TMUX_SOCKET
    assert kwargs["tmux"] is terminal.tmux


def test_a_server_terminal_started_is_set_up_and_no_detached_server_starts(terminal, calls):
    calls.terminal = SimpleNamespace(returncode=0, stdout="", stderr="")
    terminal.tmux_add("team", "worker", "/tmp/launch.sh")
    assert calls.events == [("tmux", "has-session", "-t", "=team"), ("terminal",), ("setup",), *RENAME_OFF]


def test_without_terminal_the_server_starts_detached_and_is_set_up(terminal, calls):
    terminal.tmux_add("team", "worker", "/tmp/launch.sh")
    assert calls.events == [("tmux", "has-session", "-t", "=team"), ("terminal",), NEW_SESSION, ("setup",),
                            *RENAME_OFF]


def test_a_detached_start_that_fails_exits_with_tmux_s_error_and_sets_nothing_up(terminal, calls):
    calls.start_rc = 1
    with pytest.raises(SystemExit) as stop:
        terminal.tmux_add("team", "worker", "/tmp/launch.sh")
    assert str(stop.value) == "tmux could not start worker in team: no space for new pane"
    assert ("setup",) not in calls.events


def test_a_window_that_fails_exits_with_tmux_s_error(terminal, calls):
    calls.session_up, calls.start_rc = True, 1
    with pytest.raises(SystemExit) as stop:
        terminal.tmux_add("team", "worker", "/tmp/launch.sh")
    assert str(stop.value) == "tmux could not start worker in team: no space for new pane"
    assert calls.terminal_calls == []
