"""Write a zone-tool test run's record and its commit record (write_run_record)."""
import json
from datetime import datetime
from pathlib import Path
from typing import Protocol

from dan.zone.ports import local_time
from dan.failures.failing_files import lane_failing_files
from dan.zone._file_seconds import _file_seconds
from dan.zone.read_test_seconds import read_test_seconds
from dan.zone.append_commit_record import append_commit_record
from dan.zone.is_listing_run import is_listing_run
from dan.zone.load_span import LoadSpan
from dan.zone.record_listing_path import record_listing_path
from dan.zone.record_path import record_path
from dan.zone.read_skipped_count import read_skipped_count
from dan.zone.storage import write_in_place


class ChildUsage(Protocol):
    ru_utime: float
    ru_stime: float


def write_run_record(root: Path, key: str, ident: dict, started: tuple[datetime, float, ChildUsage, LoadSpan],
                     clock, log_path: Path, tail: list[str], rc: int, result: str, reason: str | None, *, ports) -> None:
    """IDENT is the run's hash, commit, clean, group, scope, scope_hash, key, salt and command fields; STARTED is
    (wall clock, monotonic clock, children's rusage) at the run's start and the run's LoadSpan, which takes its end
    sample here and gives load_at_start, load_at_end and load_mean. The record's CPU seconds are its child
    processes' since the start; counts are read from TAIL, failing_files (a FAIL's only), file_seconds and
    test_seconds from the whole log."""
    start, t0, ru0, load = started
    ru1 = ports.usage()
    load.sample()
    log = ports.files.read_text(log_path, errors="replace")
    lines = log.splitlines()
    record = {
        "cpu_seconds": round((ru1.ru_utime - ru0.ru_utime) + (ru1.ru_stime - ru0.ru_stime), 1),
        **load.record(),
        "cpu_count": ports.cpu_count,
        "log": log_path.name,
        "tail": tail[-40:],
        "counts": ports.rules.lane_count_lines(tail),
        "skipped": read_skipped_count(lines),
        "failing_files": lane_failing_files(log) if result == "FAIL" else [],
        "file_seconds": _file_seconds(lines, root),
        "test_seconds": read_test_seconds(lines, root),
    } | ident | {
        "result": result,
        "reason": reason,
        "exit": rc,
        "time": start.isoformat(timespec="seconds"),
        "seconds": round((local_time(ports.clock) - start).total_seconds()),
    } | clock.record(ports.clock.monotonic() - t0)
    if kinds := ports.rules.kinds_mode(ports.env):
        record["kinds"] = kinds
    listing = is_listing_run(ports.env)
    path = record_listing_path(root, key) if listing else record_path(root, key)
    write_in_place(path, json.dumps(record, indent=1) + "\n", ports=ports)
    if not listing:
        append_commit_record(root, key, record, ports=ports)
