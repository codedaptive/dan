from pathlib import Path

from dan.failures.append_fault import append_fault
from dan.failures.bounded_lock import bounded_lock
from dan.failures.format_fault_line import format_fault_line
from dan.failures.parse_fault_line import parse_fault_line
from dan.model.fault_record import FaultRecord

SAME_FAULT_SECONDS = 60


def _key(record: FaultRecord | None, match_version: bool) -> tuple[str, ...] | None:
    if record is None:
        return None
    key = record.tool, record.reason, record.folder
    return (*key, record.version) if match_version else key


def append_unless_logged(files, clock, path: str | Path, *, tool: str, version: str, reason: str,
                         folder: str, minutes_lost: float,
                         window: float | None = SAME_FAULT_SECONDS, match_version: bool = True) -> FaultRecord | None:
    files.ensure_folder(Path(path).parent)
    with bounded_lock(files, clock, f"{path}.lock", log=path):
        key = _key(parse_fault_line(format_fault_line(FaultRecord(0.0, tool, version, reason, folder, minutes_lost))),
                   match_version)
        try:
            for line in files.lines(path, errors="replace"):
                record = parse_fault_line(line)
                if record is not None and _key(record, match_version) == key and (
                        window is None or 0 <= clock.now() - record.time <= window):
                    return None
        except OSError:
            pass
        return append_fault(files, clock, path, tool=tool, version=version, reason=reason,
                            folder=folder, minutes_lost=minutes_lost)
