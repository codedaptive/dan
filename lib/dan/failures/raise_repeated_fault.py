from __future__ import annotations

import math
from collections.abc import Callable
from pathlib import Path

from dan.failures.read_faults import read_faults
from dan.failures.tool_owner import tool_owner
from dan.model.fault_record import FaultRecord
from dan.model.worktree_team import worktree_team

REPEAT_WINDOW_SECONDS = 3600


def _alert_folders(records: list[FaultRecord], target: int | None = None) -> tuple[str, str] | None:
    if target is None:
        target = len(records) - 1
    first = 0
    last_alert = -math.inf
    for index in range(target + 1):
        record = records[index]
        while records[first].time < record.time - REPEAT_WINDOW_SECONDS:
            first += 1
        if first == index or record.time - last_alert < REPEAT_WINDOW_SECONDS:
            continue
        last_alert = record.time
        if index == target:
            return records[first].folder, record.folder
    return None


def raise_repeated_fault(files, clock, log: str | Path, reason: str, orchestrator: str,
                         send: Callable[[str, str], object], *, tool: str, team: str | None,
                         record: FaultRecord | None = None) -> bool:
    records = [fault for fault in read_faults(files, log, -math.inf, math.nextafter(clock.now(), math.inf))
               if fault.reason == reason
               and (fault.tool == tool if team is None else worktree_team(fault.folder) == team)]
    records.sort(key=lambda fault: fault.time)
    try:
        target = records.index(record) if record is not None else None
    except ValueError:
        return False
    folders = _alert_folders(records, target)
    if folders is None:
        return False
    send(orchestrator, f"fault {reason} seen twice within {REPEAT_WINDOW_SECONDS // 60} minutes, "
                       f"in {folders[0]} and {folders[1]}; owner {tool_owner(tool) or 'Dan'}")
    return True
