import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
from buildq.slot.wiring import exit_like_tool, tool_signals
from buildq.wiring import LocalQueue
from dan.buildq.slot.watch_build import watch_build

if __name__ == "__main__":
    tool, args = sys.argv[1], sys.argv[2:]
    ports = LocalQueue(ROOT)
    exit_like_tool(ports, watch_build(ports, tool_signals(ports), tool, args))
