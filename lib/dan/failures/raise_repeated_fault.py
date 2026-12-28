from __future__ import annotations

import math
from collections.abc import Callable
from pathlib import Path

from dan.failures.read_faults import read_faults
from dan.failures.tool_owner import tool_owner
from dan.model.fault_record import FaultRecord
from dan.model.worktree_team import worktree_team

REPEAT_WINDOW_SECONDS = 3600


def _alert_folders(records: list[FaultRecord]) -> tuple[str, str] | None:
    first = 0
    last_alert = -math.inf
    for index, record in enumerate(records):
        while records[first].time < record.time - REPEAT_WINDOW_SECONDS:
            first += 1
        if first == index or record.time - last_alert < REPEAT_WINDOW_SECONDS:
            continue
        last_alert = record.time
        if index == len(records) - 1:
            return records[first].folder, record.folder
    return None


def _record_alert_folders(records: list[FaultRecord], target: FaultRecord) -> tuple[str, str] | None:
    earlier: list[FaultRecord] = []
    alerts: list[float] = []
    for record in records:
        first = None
        if not any(abs(record.time - t) < REPEAT_WINDOW_SECONDS for t in reversed(alerts)):
            first = next((prior for prior in earlier if abs(record.time - prior.time) <= REPEAT_WINDOW_SECONDS), None)
            if first is not None:
                alerts.append(record.time)
        if (record.id == target.id if target.id is not None else record == target):
            return (first.folder, record.folder) if first is not None else None
        earlier.append(record)
    return None


def raise_repeated_fault(files, clock, log: str | Path, reason: str, orchestrator: str,
                         send: Callable[[str, str], object], *, tool: str, team: str | None,
                         record: FaultRecord | None = None) -> bool:
    records = [fault for fault in read_faults(files, log, -math.inf, math.nextafter(clock.now(), math.inf))
               if fault.reason == reason
               and (fault.tool == tool if team is None else worktree_team(fault.folder) == team)]
    if record is None:
        records.sort(key=lambda fault: fault.time)
        folders = _alert_folders(records)
    else:
        folders = _record_alert_folders(records, record)
    if folders is None:
        return False
    send(orchestrator, f"fault {reason} seen twice within {REPEAT_WINDOW_SECONDS // 60} minutes, "
                       f"in {folders[0]} and {folders[1]}; owner {tool_owner(tool) or 'Dan'}")
    return True
