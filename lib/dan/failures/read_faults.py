from __future__ import annotations

from pathlib import Path

from dan.failures.parse_fault_line import parse_fault_line
from dan.model.fault_record import FaultRecord


def read_faults(files, path: str | Path, start: float, end: float) -> list[FaultRecord]:
    records = []
    try:
        for line in files.lines(path, errors="replace"):
            record = parse_fault_line(line)
            if record is not None and start <= record.time < end:
                records.append(record)
    except OSError:
        return []
    return records
