"""Run the same process examples on tiny local executables and their in-memory equivalents."""
import signal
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
    case = Processes()
    case.checked_error = CalledProcessError
    case.clock = SystemClock() if request.param == "adapter" else FakeClock(1.125)
    case.folder = str(tmp_path)
    case.log = str(tmp_path / "job.log")
    case.echo = str(tmp_path / "echo args")
    case.sleep = "/bin/sleep"
    case.real = request.param == "adapter"
    if case.real:
        case.proc = ProcAdapter(cpu_reader=rusage_cpu)
        case.terminate = lambda signum: signal.raise_signal(signum)
        case.handler = lambda signum: signal.getsignal(signum)
        case.blocked = lambda: signal.pthread_sigmask(signal.SIG_BLOCK, [])
        path = Path(case.echo)
        path.write_text('#!/bin/sh\nprintf "%s\\n" "$PWD" "$KEY" "$1"\nif [ "$2" != 9 ]; then /bin/cat; fi\n'
                        'echo diagnostic >&2\nexit "$2"\n')
        path.chmod(0o700)
        case.read_log = lambda: Path(case.log).read_bytes()
        case.read_file = lambda path: Path(path).read_bytes()
        case.log_mode = lambda: Path(case.log).stat().st_mode & 0o777
        case.written = lambda capture: dict(zip((1, 2), capture.readouterr()))
    else:
        files = FakeFiles(tmp_path, clock=case.clock)
        case.proc = FakeProc(case.clock, cwd=case.folder, files=files)
        case.terminate = case.proc.terminate_self
        case.handler = lambda signum: case.proc.interrupting
        case.blocked = lambda: case.proc.blocked
        case.proc.programs.update({case.echo: echo, case.sleep: nap})
        case.read_log = lambda: files.read_bytes(case.log)
        case.read_file = files.read_bytes
        case.log_mode = lambda: files.info(case.log).mode
        case.written = lambda capture: {
            channel: b"".join(data for dest, data in case.proc.forwarded if dest == channel)
            for channel in (1, 2)
        }
    case.children = []
    yield case
    for pid in case.children:
        if case.proc.pid_alive(pid):
            case.proc.signal(pid, signal.SIGKILL)
        case.await_exit(pid)


class Processes:
    def await_exit(self, pid):
        for _ in range(200):
            if not self.proc.pid_alive(pid):
                return
            self.clock.sleep(.01)
        pytest.fail(f"child {pid} still alive")

    def family(self):
        if not self.real:
            parent, child = [self.proc.spawn_detached([self.sleep, "60"]) for _ in range(2)]
            self.proc.processes[child].parent = parent
        else:
            try:
                table = self.proc.run(["ps", "-A", "-o", "pid=,ppid="])
            except ProcessError as e:
                pytest.skip(f"ps unavailable: {e}")
            if table.returncode:
                pytest.skip(f"ps unavailable: {table.stderr}")
            parent = self.proc.spawn_detached(["/bin/sh", "-c", "sleep 60 & echo $! > child; wait"], cwd=self.folder)
            self.children.append(parent)
            for _ in range(200):
                path = Path(self.folder, "child")
                if path.exists() and path.read_text().strip():
                    break
                self.clock.sleep(.01)
            child = int(path.read_text())
        self.children.append(child)
        if not self.real:
            self.children.append(parent)
        return parent, child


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
