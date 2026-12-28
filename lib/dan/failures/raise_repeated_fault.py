from __future__ import annotations

import math
from bisect import bisect_left, insort
from collections.abc import Callable
from pathlib import Path

from dan.failures.read_faults import read_faults
from dan.failures.tool_owner import tool_owner
from dan.model.fault_record import FaultRecord
from dan.model.worktree_team import worktree_team

REPEAT_WINDOW_SECONDS = 3600


def _alert_folders(records: list[FaultRecord], target: int) -> tuple[str, str] | None:
    earlier: list[float] = []
    alerts: list[float] = []
    alerted = False
    for record in records[:target + 1]:
        near = bisect_left(alerts, record.time)
        alerted = not any(abs(record.time - t) < REPEAT_WINDOW_SECONDS for t in alerts[max(near - 1, 0):near + 1])
        if alerted:
            near = bisect_left(earlier, record.time)
            alerted = any(abs(record.time - e) <= REPEAT_WINDOW_SECONDS for e in earlier[max(near - 1, 0):near + 1])
        if alerted:
            insort(alerts, record.time)
        insort(earlier, record.time)
    if not alerted:
        return None
    last = records[target]
    first = next(prior for prior in records[:target] if abs(last.time - prior.time) <= REPEAT_WINDOW_SECONDS)
    return first.folder, last.folder


def raise_repeated_fault(files, clock, log: str | Path, reason: str, orchestrator: str,
                         send: Callable[[str, str], object], *, tool: str, team: str | None,
                         record: FaultRecord | None = None) -> bool:
    records = [fault for fault in read_faults(files, log, -math.inf, math.nextafter(clock.now(), math.inf))
               if fault.reason == reason
               and (fault.tool == tool if team is None else worktree_team(fault.folder) == team)]
    if record is None:
        records.sort(key=lambda fault: fault.time)
        target = len(records) - 1
    else:
        target = next((index for index, fault in enumerate(records)
                       if (fault.id == record.id if record.id is not None else fault == record)), -1)
    folders = _alert_folders(records, target)
    if folders is None:
        return False
    send(orchestrator, f"fault {reason} seen twice within {REPEAT_WINDOW_SECONDS // 60} minutes, "
                       f"in {folders[0]} and {folders[1]}; owner {tool_owner(tool) or 'Dan'}")
    return True
