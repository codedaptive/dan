"""One clock for the queue's records, processes and runner deadlines."""
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc


def queue_ports(*folders, tool=Path("/bin/zone-tool")):
    clock = FakeClock(100)
    files = FakeFiles(*folders, clock=clock)
    return SimpleNamespace(
        emit=print, stderr=lambda: sys.stderr, environment=dict, files=files, clock=clock,
        proc=FakeProc(clock, files=files), zone_tool_path=tool, term_handlers=lambda handler: nullcontext(),
        zone_ports=lambda: SimpleNamespace(files=files),
        home=Path("/home/test"), pid=101,
    )
