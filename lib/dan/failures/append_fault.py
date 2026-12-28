from __future__ import annotations

from math import floor
from pathlib import Path

from dan.failures.append_unlocked import append_unlocked
from dan.failures.format_fault_line import format_fault_line
from dan.failures.parse_fault_line import parse_fault_line
from dan.model.fault_record import FaultRecord
from dan.model.lock_wait_bound import LOCK_WAIT_BOUND


def append_fault(files, clock, path: str | Path, *, tool: str, version: str, reason: str,
                 folder: str, minutes_lost: float, lock_bound: float | None = None) -> FaultRecord:
    record = FaultRecord(float(floor(clock.now())), tool, version, reason, folder, minutes_lost, id=clock.new_sid())
    line = format_fault_line(record)
    files.ensure_folder(Path(path).parent)
    try:
        token = files.lock(path, timeout=LOCK_WAIT_BOUND if lock_bound is None else lock_bound, mode=0o600)
    except OSError:
        token = None
    if token is None:
        return append_unlocked(files, path, record)
    try:
        files.append(path, line, mode=0o600, locked=False)
    finally:
        files.unlock(token)
    return parse_fault_line(line)
