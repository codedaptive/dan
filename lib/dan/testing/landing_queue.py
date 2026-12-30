"""One clock for the queue's records, processes and runner deadlines."""
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.testing.landing_open_orders import MemoryOpenOrders


def queue_ports(*folders, tool=Path("/bin/zone-tool")):
    clock = FakeClock(100)
    files = FakeFiles(*folders, clock=clock)
    ports = SimpleNamespace(
        emit=print, stderr=lambda: sys.stderr, environment=dict, files=files, clock=clock,
        proc=FakeProc(clock, files=files), zone_tool_path=tool, term_handlers=lambda handler: nullcontext(),
        zone_ports=lambda: SimpleNamespace(files=files),
        home=Path("/home/test"), pid=101,
    )
    ports.open_orders = MemoryOpenOrders(ports)
    return ports


def feature_children(scenario=None):
    return tuple(
        SimpleNamespace(
            id=f"wo-{name}", group=name.upper(), dependencies=deps, cleanup_pending=False,
            state="withdrawn" if (scenario, name) in (("withdrawn", "a"), ("withdrawn-child", "c")) else "closed",
            unmet_dependencies=("wo-a",) if (scenario, name) == ("withdrawn", "b") else (),
        )
        for name, deps in (("a", ()), ("b", ("wo-a",)), ("c", ()), ("d", ("wo-b",)))
        if name != "c" or scenario in (None, "withdrawn-child")
    )
