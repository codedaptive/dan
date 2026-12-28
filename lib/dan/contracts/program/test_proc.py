"""Run the same process examples on tiny local executables and their in-memory equivalents."""
import os
import signal
import sys
from subprocess import CalledProcessError
from pathlib import Path

import pytest

from dan.adapters.clock import SystemClock
from dan.adapters.cpu import rusage_cpu
from dan.adapters.proc import ProcAdapter
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.model.errors import ProcessError
from dan.model.process import Result


def echo(call):
    content = (call.cwd + "\n" + call.env["KEY"] + "\n" + call.argv[1] + "\n").encode()
    return 0, Result(int(call.argv[2]), content + call.stdin, b"diagnostic\n")


def nap(call):
    return float(call.argv[1]), Result(0)


@pytest.fixture(params=["adapter", "fake"])
def processes(request, tmp_path):
    import sys

    from dan.adapters.files import LocalFiles

    case = Processes()
    case.checked_error = CalledProcessError
    case.clock = SystemClock() if request.param == "adapter" else FakeClock(1.125)
    case.folder = str(tmp_path)
    case.log = str(tmp_path / "job.log")
    case.echo = str(tmp_path / "echo args")
    case.stdin_reader = [sys.executable, "-c", "import sys; print('eof' if sys.stdin.buffer.read() == b'' else 'data')"]
    case.sleep = "/bin/sleep"
    case.real = request.param == "adapter"
    case.own_group = 1 if not case.real else None if os.name == "nt" else os.getpgrp()
    if case.real:
        case.files = LocalFiles()
        case.proc = ProcAdapter(cpu_reader=rusage_cpu, files=case.files)
        case.hold = [sys.executable, "-c", "import time; time.sleep(60)"]
        case.terminate = lambda: signal.raise_signal(signal.SIGTERM)
        case.handler = lambda: signal.getsignal(signal.SIGTERM)
        path = Path(case.echo)
        path.write_text('#!/bin/sh\nprintf "%s\\n" "$PWD" "$KEY" "$1"\nif [ "$2" != 9 ]; then /bin/cat; fi\n'
                        'echo diagnostic >&2\nexit "$2"\n')
        path.chmod(0o700)
        case.read_log = lambda: Path(case.log).read_bytes()
        case.log_mode = lambda: Path(case.log).stat().st_mode & 0o777
    else:
        files = FakeFiles(tmp_path, clock=case.clock)
        case.files = files
        case.proc = FakeProc(case.clock, cwd=case.folder, files=files)
        case.hold = ["hold-child", "60"]
        case.terminate = case.proc.terminate_self
        case.handler = lambda: case.proc.interrupting
        case.proc.programs.update({case.echo: echo, case.sleep: nap, case.hold[0]: nap,
                                   sys.executable: lambda call: (0, Result(0, b"eof\n" if call.stdin_null else b"data\n"))})
        case.read_log = lambda: files.read_bytes(case.log)
        case.log_mode = lambda: files.info(case.log).mode
    case.children = []
    yield case
    for pid in case.children:
        if case.proc.pid_alive(pid):
            case.proc.signal(pid, signal.SIGTERM)
        case.await_exit(pid)


class Processes:
    def await_exit(self, pid):
        for _ in range(200):
            if not self.proc.pid_alive(pid):
                return
            self.clock.sleep(.01)
        pytest.fail(f"child {pid} still alive")

    def marked(self):
        argv = [sys.executable, "-c", "import time; time.sleep(60)", self.folder]
        if not self.real:
            self.proc.programs[sys.executable] = lambda call: (60, Result(0))
        pid = self.proc.spawn_detached(argv, cwd=self.folder)
        self.children.append(pid)
        return pid

    def family(self, grandchild=False):
        if not self.real:
            parent, child = [self.proc.spawn_detached([self.sleep, "60"]) for _ in range(2)]
            self.proc.processes[child].parent = parent
            if grandchild:
                grand = self.proc.spawn_detached([self.sleep, "60"])
                self.proc.processes[grand].parent = child
                self.children.append(grand)
        else:
            if os.name != "nt":
                try:
                    table = self.proc.run(["ps", "-A", "-o", "pid=,ppid="])
                except ProcessError as e:
                    pytest.skip(f"ps unavailable: {e}")
                if table.returncode:
                    pytest.skip(f"ps unavailable: {table.stderr}")
            child_script = "import time; time.sleep(60)"
            if grandchild:
                child_script = ("import subprocess, sys, time; from pathlib import Path; "
                                "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); "
                                "Path('grandchild').write_text(str(p.pid)); time.sleep(60)")
            script = ("import subprocess, sys, time; from pathlib import Path; "
                      f"p = subprocess.Popen([sys.executable, '-c', {child_script!r}]); "
                      "Path('child').write_text(str(p.pid)); time.sleep(60)")
            parent = self.proc.spawn_detached([sys.executable, "-c", script], cwd=self.folder)
            self.children.append(parent)
            for name in (["child", "grandchild"] if grandchild else ["child"]):
                path = Path(self.folder, name)
                for _ in range(200):
                    if path.exists() and path.read_text().strip():
                        break
                    self.clock.sleep(.01)
                if name == "child":
                    child = int(path.read_text())
                    self.children.append(child)
                else:
                    grand = int(path.read_text())
                    self.children.append(grand)
        if not self.real:
            self.children.extend([child, parent])
        return (parent, child, grand) if grandchild else (parent, child)


@pytest.fixture
def priority_processes(processes):
    """Check permission independently so an adapter failure cannot turn into a skip."""
    import subprocess
    import sys

    if processes.real:
        probe = subprocess.run([sys.executable, "-c", "import os; os.setpriority(os.PRIO_PROCESS, 0, 19)"],
                               capture_output=True)
        if probe.returncode and b"PermissionError" in probe.stderr:
            pytest.skip("setpriority denied by host")
        probe.check_returncode()
    else:
        processes.proc.programs[sys.executable] = lambda call: (0, Result(0, f"{call.nice}\n".encode()))
    processes.priority = [sys.executable, "-c", "import os; print(os.getpriority(os.PRIO_PROCESS, 0))"]
    return processes


@pytest.fixture
def mac_births():
    """Compare with the PROC_PIDTBSDINFO fields used to record existing seat identities."""
    import ctypes
    import os
    import struct
    import subprocess
    import sys

    if sys.platform != "darwin":
        pytest.skip("macOS libproc contract")
    libproc = ctypes.CDLL("/usr/lib/libproc.dylib")
    expected = {}
    with subprocess.Popen(["/bin/cat"], stdin=subprocess.PIPE) as child:
        try:
            for pid in (os.getpid(), child.pid):
                record = ctypes.create_string_buffer(136)
                assert libproc.proc_pidinfo(pid, 3, 0, record, len(record)) == len(record)
                seconds, micros = struct.unpack_from("=QQ", record, 120)
                expected[pid] = f"{seconds}.{micros:06d}"
            yield ProcAdapter(), expected
        finally:
            child.stdin.close()


@pytest.fixture
def console_adapter():
    if os.name != "nt":
        pytest.skip("Windows process groups")
    return ProcAdapter()
