# codechi:test zit
import json
import os
import signal
import time
from pathlib import Path

import pytest

from dan.model.errors import ProcessError
from dan.ports import ps_table


@pytest.fixture
def hung_ps(processes, monkeypatch):
    if not processes.real:
        pytest.skip("deadline cases require real processes")
    pid_file = Path(processes.folder) / "ps-grandchild.pid"
    bin_dir = Path(processes.folder) / "bin"
    bin_dir.mkdir()
    ps = bin_dir / "ps"
    ps.write_text(f'#!/bin/sh\n/bin/sleep 8 & echo $! > "{pid_file}"; wait\n')
    ps.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}")
    monkeypatch.setattr(ps_table, "PS_TIMEOUT_S", 1.0)
    try:
        yield pid_file
    finally:
        if pid_file.exists():
            try:
                os.kill(int(pid_file.read_text()), signal.SIGKILL)
            except ProcessLookupError:
                pass


@pytest.mark.parametrize("method", ["descendants", "ancestors", "ppid"])
def test_ps_deadline(processes, hung_ps, method):
    start = time.monotonic()
    if method == "ppid":
        assert processes.proc.ppid(os.getpid()) is None
    else:
        with pytest.raises(ProcessError) as failure:
            getattr(processes.proc, method)(1 if method == "descendants" else os.getpid())
        assert failure.value.timeout == 1.0
    elapsed = time.monotonic() - start
    assert elapsed < 4.5, f"{method} took {elapsed:.2f}s for a 1s timeout"
    pid = int(hung_ps.read_text())
    until = time.monotonic() + 2
    while processes.proc.pid_alive(pid) and time.monotonic() < until:
        time.sleep(.02)
    assert not processes.proc.pid_alive(pid), f"grandchild {pid} survived timeout"


@pytest.mark.parametrize("root_alive", [True, False], ids=["alive", "gone"])
def test_kill_tree_ps_deadline(processes, hung_ps, capfd, root_alive):
    if root_alive:
        pid = processes.proc.start_job([processes.sleep, "60"], cwd=processes.folder, stream=False)
    else:
        pid = processes.proc.spawn_detached([processes.sleep, "60"], cwd=processes.folder)
        processes.proc.signal(pid, signal.SIGKILL)
        processes.await_exit(pid)
    processes.children.append(pid)
    processes.proc.kill_tree(pid, signal.SIGTERM)
    if root_alive:
        assert processes.proc.wait(pid, timeout=5) == -signal.SIGTERM
    processes.await_exit(pid)
    assert not processes.proc.pid_alive(pid)
    lines = [line for line in capfd.readouterr().err.splitlines() if line.strip()]
    assert len(lines) == 1
    assert str(pid) in lines[0]
    assert "timed out" in lines[0]


@pytest.mark.parametrize("method", ["descendants", "ancestors", "ppid"])
@pytest.mark.parametrize("record", ["live", "dead", "malformed"])
def test_ps_survivor_gate(gated_processes, tmp_path, monkeypatch, method, record):
    s = gated_processes
    marker = tmp_path / "ps-ran"
    ps = tmp_path / "ps"
    ps.write_text(f'#!/bin/sh\n: > "{marker}"\nexec /bin/ps "$@"\n')
    ps.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ.get('PATH', '')}")
    s.path.parent.mkdir(parents=True)
    content = "{" if record == "malformed" else json.dumps({
        "pid": s.pid if record == "live" else 99999999, "started": time.time(),
    })
    s.path.write_text(content)
    target = 1 if method == "descendants" else os.getpid()
    if record == "live":
        if method == "ppid":
            assert s.proc.ppid(target) is None
        else:
            with pytest.raises(ProcessError, match=str(s.pid)):
                getattr(s.proc, method)(target)
        assert not marker.exists()
        assert s.path.exists()
    else:
        result = getattr(s.proc, method)(target)
        assert marker.exists()
        assert not s.path.exists()
        if method == "ancestors":
            assert result


@pytest.mark.parametrize("method", ["descendants", "ancestors", "ppid"])
def test_ps_survivor_timeout(gated_processes, monkeypatch, method):
    s = gated_processes
    calls = []

    def survived(*args, **kwargs):
        calls.append(True)
        raise ProcessError(f"child {s.pid} survived SIGKILL", timeout=1.0, pid=s.pid)

    monkeypatch.setattr(s.proc, "run", survived)
    target = 1 if method == "descendants" else os.getpid()
    if method == "ppid":
        assert s.proc.ppid(target) is None
    else:
        with pytest.raises(ProcessError):
            getattr(s.proc, method)(target)
    saved = json.loads(s.path.read_text())
    assert saved["pid"] == s.pid
    assert type(saved["started"]) is float
    if method == "ppid":
        assert s.proc.ppid(target) is None
    else:
        with pytest.raises(ProcessError, match=str(s.pid)):
            getattr(s.proc, method)(target)
    assert calls == [True]
