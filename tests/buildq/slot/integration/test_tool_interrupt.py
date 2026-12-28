# codechi:test zit
import contextlib
import os
import signal
import sys
import threading
import time
from types import SimpleNamespace

from dan.adapters.clock import SystemClock
from dan.adapters.proc import ProcAdapter
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.run_tool import run_tool
from dan.model.errors import ProcessError


def test_tool_interrupt(tmp_path):
    ports = SimpleNamespace(proc=ProcAdapter(), clock=SystemClock(), env=dict(os.environ))
    forward = ForwardSignals(ports)
    ready = tmp_path / "ready"
    script = (
        "import os, signal, sys, time\n"
        "from pathlib import Path\n"
        "sig = signal.SIGBREAK if os.name == 'nt' else signal.SIGINT\n"
        "signal.signal(sig, lambda *_: sys.exit(3))\n"
        "Path(sys.argv[1]).write_text('ready')\n"
        "for _ in range(1200): time.sleep(0.05)\n"
    )
    result = []
    thread = threading.Thread(target=lambda: result.append(run_tool(ports, forward, sys.executable,
                                                                   ["-c", script, str(ready)])), daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 30
        while not ready.exists() and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert ready.exists(), "tool did not become ready"
        forward.receive(signal.SIGINT, None)
        thread.join(timeout=30)
        assert not thread.is_alive(), "tool did not exit after interrupt"
        assert result == [3]
    finally:
        if thread.is_alive() and forward.child is not None:
            with contextlib.suppress(ProcessError):
                ports.proc.signal(forward.child, signal.SIGTERM)
            thread.join(timeout=5)
