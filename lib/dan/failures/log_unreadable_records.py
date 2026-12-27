from pathlib import Path
from typing import TextIO

from dan.failures.append_unless_logged import append_unless_logged
from dan.model.dan_version import dan_version
from dan.model.dirty_scan import DirtyScan
from dan.model.fault_record import FaultRecord


def log_unreadable_records(files, clock, log: str | Path, records: str | Path,
                           scan: DirtyScan, *, stderr: TextIO | None = None) -> tuple[FaultRecord, ...]:
    written = []
    for name in scan.unreadable:
        fault = append_unless_logged(files, clock, log, tool="ccdan", version=dan_version(),
                                     reason="unreadable-record",
                                     folder=str(Path(records) / name), minutes_lost=0, window=None,
                                     match_version=False, stderr=stderr)
        if fault is not None:
            written.append(fault)
    return tuple(written)
