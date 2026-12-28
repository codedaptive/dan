"""Read one process listing per decision and sample only the requested tree."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping

from dan.buildq.slot.ps_guard import PsGuard
from dan.buildq.slot.ps_timeout import PS_TIMEOUT_S
from dan.model.errors import ProcessError
from dan.ports.proc import Proc
from dan.timefmt.cputime import parse_cputime


def process_table(proc: Proc | PsGuard) -> dict[int, tuple[int, float]]:
    """A failed or malformed sample is unknown, never idle."""
    try:
        result = proc.run(["ps", "-A", "-o", "pid=,ppid=,time="], stdin=None, timeout=PS_TIMEOUT_S)
        if result.returncode:
            return {}
        table = {}
        for line in result.text().splitlines():
            pid, ppid, cpu = line.split()
            table[int(pid)] = (int(ppid), parse_cputime(cpu))
        return table
    except (ValueError, ProcessError):
        return {}


def tree_cpu(root_pid: int, table: Mapping[int, tuple[int, float]],
             exclude: tuple[int, ...] = (), *, sample) -> dict[int, float] | None:
    """Sample the root and live descendants, excluding each named pid's entire subtree."""
    if root_pid not in table:
        return None
    children = defaultdict(list)
    for pid, (ppid, _) in table.items():
        children[ppid].append(pid)
    cpu_by_pid = {}
    pending = [root_pid]
    while pending:
        pid = pending.pop()
        if pid in exclude or pid in cpu_by_pid:
            continue
        cpu = sample(pid)
        if cpu is None:
            # An exiting child may not yet be accounted for by its parent: the whole sample is unknown.
            return None
        cpu_by_pid[pid] = cpu
        pending.extend(children[pid])
    return cpu_by_pid
