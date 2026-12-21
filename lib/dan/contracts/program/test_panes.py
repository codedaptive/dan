"""All terminals use disposable session names, a private home, and local commands."""
import json
import os
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from uuid import uuid4

import pytest

from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.adapters.launchd import Launchctl
from dan.adapters.panes import TerminalPanes
from dan.adapters.proc import ProcAdapter
from dan.contracts.program.services import require_bootstrap, require_domain
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.panes import FakePanes
from dan.fakes.proc import FakeProc
from dan.model.jobs import herdr_label
from dan.model.process import Result


def _sockets(path):
    if not hasattr(socket, "AF_UNIX"):
        pytest.skip("Unix sockets absent")
    with socket.socket(socket.AF_UNIX) as probe:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            probe.bind(str(path))
        except PermissionError as exc:
            pytest.skip(f"Unix socket unavailable: {exc}")
        else:
            path.unlink()


def _panes(session, directory, launchd=None):
    return TerminalPanes(ProcAdapter(), LocalFiles(), SystemClock(), session, launchd=launchd, directory=directory,
                         herdr=os.environ["CODETEAM_HERDR_BIN"], tmux=shutil.which("tmux") or "tmux",
                         socket=os.environ["CODETEAM_TMUX_SOCKET"], env=os.environ,
                         use_terminal=sys.platform == "darwin" and not os.getenv("CODETEAM_NO_TERMINAL"))


def _herdr_socket(session):
    return Path(os.environ["XDG_CONFIG_HOME"]) / "herdr/sessions" / session / "herdr.sock"


def _descendants(pid):
    rows = subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, text=True, check=True).stdout.split()
    children = {}
    for child, parent in zip(rows[::2], rows[1::2]):
        children.setdefault(int(parent), []).append(int(child))
    found, todo = [], [pid]
    while todo:
        for child in children.get(todo.pop(), []):
            found.append(child)
            todo.append(child)
    return found


def _end(pids):
    for pid in pids:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    for _ in range(100):
        alive = []
        for pid in pids:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                continue
            alive.append(pid)
        if not alive:
            return
        time.sleep(0.05)
    raise AssertionError(f"herdr's children still run after SIGKILL: {alive}")


@pytest.fixture(params=["terminal", "memory"])
def terminal(request, monkeypatch, tmp_path):
    if request.param == "memory":
        return FakePanes(FakeClock(), running=False)
    home = tempfile.mkdtemp(dir="/tmp")
    request.addfinalizer(lambda: shutil.rmtree(home))
    binary = os.path.expanduser(os.getenv("CODETEAM_HERDR_BIN", "")) or shutil.which("herdr") or "herdr"
    monkeypatch.chdir(tmp_path)
    for key in list(os.environ):
        if key not in ("USER", "LOGNAME", "PATH", "TMPDIR", "LANG", "LC_ALL"):
            monkeypatch.delenv(key)
    for key in ("HOME", "XDG_STATE_HOME", "XDG_DATA_HOME", "ZDOTDIR", "TMUX_TMPDIR"):
        monkeypatch.setenv(key, home)
    monkeypatch.setenv("XDG_CONFIG_HOME", home + "/.config")
    monkeypatch.setenv("CODETEAM_HERDR_BIN", binary)
    monkeypatch.setenv("CODETEAM_MANIFEST", "")
    monkeypatch.setenv("CODETEAM_NO_TERMINAL", "1")
    monkeypatch.setenv("SHELL", "/bin/sh")
    name = "dan-" + uuid4().hex[:12]
    monkeypatch.setenv("HERDR_SESSION", name)
    monkeypatch.setenv("CODETEAM_TMUX_SOCKET", name)
    return _panes(name, tmp_path)


@pytest.fixture
def offline(terminal):
    if isinstance(terminal, TerminalPanes) and not shutil.which(os.environ["CODETEAM_HERDR_BIN"]):
        pytest.skip("herdr absent")
    return terminal


@pytest.fixture
def no_launcher(offline):
    if isinstance(offline, FakePanes):
        offline.launcher_available = False
    return offline


@pytest.fixture
def herdr(offline, tmp_path):
    terminal = offline
    if isinstance(terminal, FakePanes):
        assert terminal.ensure_server()
        yield terminal
        return
    _sockets(_herdr_socket(terminal.session))
    with (tmp_path / "server.log").open("w+") as log:
        server = subprocess.Popen([os.environ["CODETEAM_HERDR_BIN"], "server", "--session", terminal.session], stdout=log, stderr=log)
        try:
            for _ in range(100):
                if server.poll() is not None or terminal.server_running():
                    break
                time.sleep(0.05)
            assert terminal.server_running(), (tmp_path / "server.log").read_text()
            yield terminal
        finally:
            left = _descendants(server.pid) if server.poll() is None else []
            if server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()
            _end(left)


@pytest.fixture
def agent(herdr, tmp_path):
    ws = herdr.workspace_create(str(tmp_path), "test")["workspace"]["workspace_id"]
    pane = herdr.panes(ws)[0]["pane_id"]
    if isinstance(herdr, FakePanes):
        herdr.attach_agent(pane, "test", pid=101, birth="1.000123", argv=["claude"])
    else:
        # Let herdr detect a foreground terminal without starting an AI client or sending any mail.
        echo = tmp_path / "claude"
        shutil.copyfile("/bin/cat", echo)
        echo.chmod(0o700)
        herdr.pane_run(pane, shlex.quote(str(echo)))
        for _ in range(50):
            if any(a["pane_id"] == pane for a in herdr.agents()):
                break
            time.sleep(0.1)
        else:
            pytest.skip("no detected agent in the isolated herdr session")
    return herdr, pane


@pytest.fixture
def windows(terminal, tmp_path):
    if isinstance(terminal, FakePanes):
        yield terminal, "/test/read", lambda: [text for _, text in terminal.lines]
        return
    if not shutil.which("tmux"):
        pytest.skip("tmux absent")
    _sockets(Path(os.environ["TMUX_TMPDIR"]) / f"tmux-{os.getuid()}" / os.environ["CODETEAM_TMUX_SOCKET"])
    script = tmp_path / "read line"
    output = tmp_path / "lines"
    script.write_text(f"while IFS= read -r line; do echo \"$line\" >> {shlex.quote(str(output))}; done\n")

    def read():
        for _ in range(100):
            if output.exists() and len(output.read_text().splitlines()) >= 2:
                break
            time.sleep(0.02)
        return output.read_text().splitlines()

    try:
        yield terminal, str(script), read
    finally:
        subprocess.run(["tmux", "-L", os.environ["CODETEAM_TMUX_SOCKET"], "kill-server"], capture_output=True, check=False)


@pytest.fixture
def cold_session(offline, tmp_path):
    if isinstance(offline, FakePanes):
        yield offline
        return
    _sockets(_herdr_socket(offline.session))
    require_domain()
    require_bootstrap(tmp_path)
    launchd = Launchctl(ProcAdapter(), LocalFiles(), SystemClock())
    label = herdr_label(offline.session)
    directory = tmp_path / "launchd"
    assert launchd.job_status(label) is None
    try:
        yield _panes(offline.session, directory, launchd)
        assert directory.stat().st_mode & 0o777 == 0o700
        assert (directory / f"{label}.plist").stat().st_mode & 0o777 == 0o600
    finally:
        assert launchd.unload(label)


@pytest.fixture(params=["formatted", "memory"])
def listed_windows(request, tmp_path):
    """Render actual window state through the format requested by the adapter, including tmux 3.6 sanitization."""
    clock = FakeClock()
    windows = FakePanes(clock)
    for tab in ("first", "second|name", "gone"):
        windows.start_window("team", tab, "read")
    windows.windows["=team:2"]["dead"] = True
    if request.param == "memory":
        return windows

    def tmux(call):
        assert call.argv[3:-1] == ("list-windows", "-a", "-F")
        rows = []
        for target, window in windows.windows.items():
            fields = {"session_name": window["session"], "window_index": target.split(":")[1],
                      "pane_dead": int(window.get("dead", False)), "window_name": window["tab"]}
            rows.append(call.argv[-1].replace("\t", "_").replace("#{", "{").format(**fields))
        return 0, Result(0, ("\n".join(rows) + "\n").encode())

    proc = FakeProc(clock)
    proc.programs["tmux"] = tmux
    return TerminalPanes(proc, FakeFiles(clock=clock), clock, "team", directory=tmp_path, socket="private",
                         herdr="herdr", tmux="tmux", env={}, use_terminal=False)


def _command(tmp_path, monkeypatch, *, plugin=False):
    """Record the process boundary before FakeProc resolves inherited stdin."""
    from unittest.mock import Mock

    clock = FakeClock()
    env = {"HERDR_SESSION": "other", "HERDR_SOCKET_PATH": "/other/socket"}
    proc = FakeProc(clock)
    command = Mock(return_value=Result(0))
    monkeypatch.setattr(proc, "run", command)
    panes = TerminalPanes(proc, FakeFiles(clock=clock), clock, "mine", directory=tmp_path, socket="private",
                          herdr="herdr", tmux="tmux", env=env, use_terminal=False, plugin=plugin)
    return panes, command, env


@pytest.fixture
def herdr_command(tmp_path, monkeypatch):
    return _command(tmp_path, monkeypatch)


@pytest.fixture
def plugin_command(tmp_path, monkeypatch):
    return _command(tmp_path, monkeypatch, plugin=True)


@pytest.fixture(params=["terminal", "memory"])
def foreground(request, tmp_path):
    def build(state):
        clock = FakeClock(123)
        proc = FakeProc(clock)
        proc.programs["claude"] = lambda call: (60, Result(0))
        command = ["claude", "--resume", "s"]
        leader = proc.spawn_detached(command)
        group = {"shell": 42, "missing": None}.get(state, leader)
        processes = [{"pid": 42, "argv": ["shell"]}]
        if state == "agent":
            processes.append({"pid": leader, "argv": command})
        if request.param == "memory":
            panes = FakePanes(clock)
            ws = panes.workspace_create(str(tmp_path), "test")["workspace"]["workspace_id"]
            pane = panes.panes(ws)[0]["pane_id"]
            pid = leader if state in ("agent", "unlisted") else None
            panes.attach_agent(pane, "test", pid=pid, birth=proc.birth(pid) if pid else None,
                               argv=command if state == "agent" else ())
            return panes, leader

        def herdr(call):
            if call.argv[1:] == ("agent", "get", "test"):
                result = {"agent": {"pane_id": "w1:p1"}}
            else:
                assert call.argv[1:] == ("pane", "process-info", "--pane", "w1:p1")
                info = {"shell_pid": 42, "foreground_processes": processes}
                if group is not None:
                    info["foreground_process_group_id"] = group
                result = {"process_info": info}
            return 0, Result(0, json.dumps({"result": result}).encode())

        proc.programs["herdr"] = herdr
        return TerminalPanes(proc, FakeFiles(clock=clock), clock, "team", directory=tmp_path, socket="private",
                             herdr="herdr", tmux="tmux", env={}, use_terminal=False), leader
    return build
