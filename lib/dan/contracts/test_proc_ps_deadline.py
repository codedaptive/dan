# codechi:test zit
import os
import signal
import time
from pathlib import Path

import pytest

from dan.model.errors import ProcessError
from dan.ports import ps_table


@pytest.mark.parametrize("method", ["descendants", "ancestors", "ppid"])
def test_ps_deadline(processes, monkeypatch, method):
    if not processes.real:
        pytest.skip("deadline cases require real processes")
    pid_file = Path(processes.folder) / "ps-grandchild.pid"
    bin_dir = Path(processes.folder) / "bin"
    bin_dir.mkdir()
    ps = bin_dir / "ps"
    ps.write_text(f'#!/bin/sh\n/bin/sleep 8 & echo $! > "{pid_file}"; wait\n')
    ps.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}")
    monkeypatch.setattr(ps_table, "_PS_TIMEOUT_S", 1.0)
    try:
        start = time.monotonic()
        if method == "ppid":
            assert processes.proc.ppid(os.getpid()) is None
        else:
            with pytest.raises(ProcessError) as failure:
                getattr(processes.proc, method)(1 if method == "descendants" else os.getpid())
            assert failure.value.timeout == 1.0
        elapsed = time.monotonic() - start
        assert elapsed < 4.5, f"{method} took {elapsed:.2f}s for a 1s timeout"
        pid = int(pid_file.read_text())
        until = time.monotonic() + 2
        while processes.proc.pid_alive(pid) and time.monotonic() < until:
            time.sleep(.02)
        assert not processes.proc.pid_alive(pid), f"grandchild {pid} survived timeout"
    finally:
        if pid_file.exists():
            try:
                os.kill(int(pid_file.read_text()), signal.SIGKILL)
            except ProcessLookupError:
                pass
