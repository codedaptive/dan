from __future__ import annotations

from pathlib import Path

from dan.failures.format_fault_line import format_fault_line
from dan.failures.parse_fault_line import parse_fault_line
from dan.model.fault_record import FaultRecord


def append_unlocked(files, path: str | Path, record: FaultRecord) -> FaultRecord:
    line = format_fault_line(record, detail="unlocked")
    files.append(path, line, mode=0o600, locked=False)
    return parse_fault_line(line)
