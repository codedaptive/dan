"""Supervise the slot tool and forward delayed terminal signals."""
from __future__ import annotations

from pathlib import Path

from dan.buildq.slot.output_copy import OutputCopy

POLL = 0.5


def run_tool(ports, signals, tool: str, args: list[str], log: Path | None = None) -> int:
    """Copy the tool's output through and return its raw code (minus the signal number when killed)."""
    child = ports.proc.start_job([tool, *args], watch=True)
    try:
        signals.started(child)
        copy = OutputCopy(ports, child, log=log)
        while (code := ports.proc.wait(child, timeout=0)) is None:
            t = ports.clock.monotonic()
            signals.pass_on(t)
            copy.pump(max(0.0, signals.next_due(t + POLL) - t))
        copy.drain()
        return code
    finally:
        ports.proc.close_output(child)
