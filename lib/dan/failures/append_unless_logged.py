import errno
import sys
from collections.abc import Callable
from contextlib import ExitStack
from math import floor
from pathlib import Path
from typing import TextIO

from dan.failures.append_fault import append_fault
from dan.failures.append_unlocked import append_unlocked
from dan.failures.bounded_lock import bounded_lock
from dan.failures.format_fault_line import format_fault_line
from dan.failures.parse_fault_line import parse_fault_line
from dan.model.errors import FileError
from dan.model.fault_record import FaultRecord

SAME_FAULT_SECONDS = 60


def _key(record: FaultRecord | None, match_version: bool) -> tuple[str, ...] | None:
    if record is None:
        return None
    key = record.tool, record.reason, record.folder
    return (*key, record.version) if match_version else key


def _logged(files, clock, path: str | Path, wanted: FaultRecord, window: float | None, match_version: bool) -> bool:
    key = _key(parse_fault_line(format_fault_line(wanted)), match_version)
    try:
        for line in files.lines(path, errors="replace"):
            record = parse_fault_line(line)
            if record is not None and _key(record, match_version) == key and (
                    window is None or 0 <= clock.now() - record.time <= window):
                return True
    except OSError:
        pass
    return False


def append_unless_logged(files, clock, path: str | Path, *, tool: str, version: str, reason: str,
                         folder: str, minutes_lost: float,
                         window: float | None = SAME_FAULT_SECONDS, match_version: bool = True,
                         stderr: TextIO | None = None,
                         then: Callable[[FaultRecord], object] | None = None) -> FaultRecord | None:
    try:
        with ExitStack() as held:
            record = _append(files, clock, path, tool, version, reason, folder, minutes_lost, window,
                             match_version, held)
            if record is None or then is None:
                return record
            callback_lock = held.pop_all()
    except OSError as error:
        print(f"Could not write the fault log {path}: {error.strerror or error}.",
              file=stderr if stderr is not None else sys.stderr)
        return None
    with callback_lock:
        then(record)
    return record


def _append(files, clock, path, tool, version, reason, folder, minutes_lost, window, match_version, held: ExitStack):
    files.ensure_folder(Path(path).parent)
    locked = True
    try:
        held.enter_context(bounded_lock(files, clock, f"{path}.lock", log=path))
    except FileError as error:
        if error.errno != errno.ETIMEDOUT:
            raise
        locked = False
    wanted = FaultRecord(float(floor(clock.now())), tool, version, reason, folder, minutes_lost)
    if _logged(files, clock, path, wanted, window, match_version):
        return None
    if locked:
        return append_fault(files, clock, path, tool=tool, version=version, reason=reason,
                            folder=folder, minutes_lost=minutes_lost)
    return append_unlocked(files, path, wanted)
