from pathlib import Path

from dan.failures.append_fault import append_fault
from dan.failures.read_faults import read_faults
from dan.model.dirty_scan import DirtyScan
from dan.model.fault_record import FaultRecord

TOOL = "ccdan"
VERSION = "unknown"
REASON = "unreadable-record"


def log_unreadable_records(files, clock, log: str | Path, records: str | Path,
                           scan: DirtyScan) -> tuple[FaultRecord, ...]:
    named = {
        fault.folder for fault in read_faults(files, log, 0, float("inf"))
        if fault.tool == TOOL and fault.reason == REASON
    }
    return tuple(
        append_fault(files, clock, log, tool=TOOL, version=VERSION, reason=REASON, folder=folder, minutes_lost=0)
        for folder in (str(Path(records) / name) for name in scan.unreadable)
        if folder not in named
    )
