import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "lib"), str(ROOT / "share"), str(ROOT / "bin")]
from buildq.slot.wiring import exit_like_tool, tool_signals
from buildq.wiring import local_ports
from dan.buildq.slot.watch_build import watch_build

ports = local_ports(ROOT)
signals = tool_signals(ports)
exit_like_tool(ports, watch_build(ports, signals, sys.argv[1], sys.argv[2:]))
