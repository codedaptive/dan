"""Exercise identical argv, working directory and stream handling through both implementations."""

import sys

import pytest

from dan.adapters.tool_command import run_tool
from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.fakes.tool_command import FakeToolCommand
from dan.model.process import Result


@pytest.fixture(params=["memory", "local"])
def tool_command(request):
    script = r"""
import os, sys
if sys.argv[1] == 'invalid':
    sys.stdout.buffer.write(b'\xff')
elif sys.argv[1] == 'env':
    print(os.environ.get('DAN_PROBE'))
else:
    sys.stdout.buffer.write(os.fsencode(os.getcwd()) + b'\r\n' + sys.argv[1].encode() + b'\r')
    sys.stderr.buffer.write(b'diagnostic\r\n')
sys.exit(4)
"""
    program = [sys.executable, "-c", script]
    if request.param == "local":
        return run_tool, program

    def command(call):
        payload = call.argv[-1]
        if payload == "env":
            out = f"{call.env.get('DAN_PROBE')}\n".encode()
        else:
            out = b"\xff" if payload == "invalid" else f"{call.cwd}\r\n{payload}\r".encode()
        return 0, Result(4, out, b"diagnostic\r\n")

    proc = FakeProc(FakeClock())
    proc.programs[sys.executable] = command
    return FakeToolCommand(proc), program
