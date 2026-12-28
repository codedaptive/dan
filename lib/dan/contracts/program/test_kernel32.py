import os
import subprocess
import sys
import time

import pytest

from dan.adapters.proc_os.kernel32 import Kernel32
from dan.adapters.proc_os.kernel32_constants import (
    PROCESS_QUERY_INFORMATION,
    PROCESS_QUERY_LIMITED_INFORMATION,
    PROCESS_TERMINATE,
    PROCESS_VM_READ,
)
from dan.fakes.kernel32 import FakeKernel32


@pytest.fixture(params=["fake", pytest.param("real", marks=pytest.mark.skipif(os.name != "nt", reason="Windows only"))])
def seam(request, tmp_path):
    marker = "kernel32-contract-marker"
    child = None
    if request.param == "real":
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", marker], cwd=tmp_path)
        pid = child.pid
        kernel = Kernel32()
    else:
        pid = 2_000_000_000
        kernel = FakeKernel32({pid: {
            "parent": os.getpid(), "time": time.time_ns() // 100 + 116_444_736_000_000_000,
            "command": f"{sys.executable} -c import time; time.sleep(60) {marker}", "cwd": str(tmp_path),
        }})
    try:
        yield kernel, pid, marker, tmp_path, child
    finally:
        if child is not None:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=10)
        else:
            assert not kernel.handles


@pytest.fixture(params=["fake", pytest.param("real", marks=pytest.mark.skipif(os.name != "nt", reason="Windows only"))])
def console_group(request):
    child = None
    if request.param == "real":
        script = ("import signal, sys, time\n"
                  "signal.signal(signal.SIGBREAK, lambda *args: sys.exit(3))\n"
                  "print('ready', flush=True)\n"
                  "while True: time.sleep(0.05)")
        child = subprocess.Popen([sys.executable, "-c", script], creationflags=0x200,
                                 stdout=subprocess.PIPE, text=True)
        kernel, pid = Kernel32(), child.pid
    else:
        pid = 2_000_000_000
        kernel = FakeKernel32({pid: {"parent": os.getpid()}})
    try:
        if child is not None:
            assert child.stdout.readline().strip() == "ready"
        yield kernel, pid, child
    finally:
        if child is not None:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=10)
            child.stdout.close()
        else:
            assert not kernel.handles


@pytest.fixture
def opened(seam):
    kernel, pid, _, _, _ = seam
    handle = kernel.open_process(pid, PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_QUERY_INFORMATION |
                                 PROCESS_VM_READ | PROCESS_TERMINATE)
    assert handle is not None
    try:
        yield handle
    finally:
        kernel.close(handle)
