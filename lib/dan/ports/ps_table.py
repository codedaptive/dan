from __future__ import annotations

from dan.model.errors import ProcessError
from dan.model.process import Result

_PS_TIMEOUT_S = 10.0


def _ps_table(proc) -> dict[int, int]:
    return _ps_parents(proc.run(["ps", "-A", "-o", "pid=,ppid="], timeout=_PS_TIMEOUT_S))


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
