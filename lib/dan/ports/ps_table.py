from __future__ import annotations

from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.ports.proc import Proc
from dan.ports.ps_survivor import PsSurvivor

PS_TIMEOUT_S = 10.0


def ps_table(proc: Proc, survivor: PsSurvivor | None = None) -> dict[int, int]:
    if survivor is not None and (pid := survivor.live_pid()) is not None:
        raise ProcessError(f"previous ps {pid} is still running", timeout=PS_TIMEOUT_S, pid=pid)
    try:
        table = proc.run(["ps", "-A", "-o", "pid=,ppid="], timeout=PS_TIMEOUT_S)
    except ProcessError as e:
        if survivor is not None and e.pid is not None:
            survivor.save(e.pid)
        raise
    return _ps_parents(table)


def _ps_parents(table: Result) -> dict[int, int]:
    if table.returncode:
        raise ProcessError(table.stderr.decode(errors="replace"))
    parents = {}
    try:
        for line in table.text().splitlines():
            child, parent = map(int, line.split())
            parents[child] = parent
    except ValueError as e:
        raise ProcessError("invalid process table") from e
    return parents
