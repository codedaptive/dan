from __future__ import annotations

from math import floor
from pathlib import Path

from dan.failures.format_fault_line import format_fault_line
from dan.failures.parse_fault_line import parse_fault_line
from dan.model.fault_record import FaultRecord


def append_fault(files, clock, path: str | Path, *, tool: str, version: str, reason: str,
                 folder: str, minutes_lost: float) -> FaultRecord:
    line = format_fault_line(FaultRecord(float(floor(clock.now())), tool, version, reason, folder, minutes_lost))
    files.ensure_folder(Path(path).parent)
    files.append(path, line, mode=0o600, locked=True)
    return parse_fault_line(line)
