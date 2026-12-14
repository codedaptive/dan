"""Write a zone-tool test run's record and its commit record (write_run_record)."""
import json
import os
import resource
import time
from datetime import datetime
from pathlib import Path

from codeteam_build_clock import BuildClock
from codeteam_kinds_mode import kinds_mode
from lane_count_lines import lane_count_lines
from dan.failures.failing_files import lane_failing_files

from zone_tool._file_seconds import _file_seconds
from zone_tool.append_commit_record import append_commit_record
from zone_tool.load_span import LoadSpan
from zone_tool.now import now
from zone_tool.record_path import record_path


def write_run_record(root: Path, key: str, ident: dict, started: tuple[datetime, float, resource.struct_rusage, LoadSpan],
                     clock: BuildClock, log_path: Path, tail: list[str], rc: int, result: str, reason: str | None) -> None:
    """IDENT is the run's hash, commit, clean, group, scope, scope_hash, key, salt and command fields; STARTED is
    (wall clock, monotonic clock, children's rusage) at the run's start and the run's LoadSpan, which takes its end
    sample here and gives load_at_start, load_at_end and load_mean. The record's CPU seconds are its child
    processes' since the start; counts are read from TAIL, failing_files (a FAIL's only) and file_seconds from the
    whole log."""
    start, t0, ru0, load = started
    ru1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    load.sample()
    log = log_path.read_text(errors="replace")
    record = {
        "cpu_seconds": round((ru1.ru_utime - ru0.ru_utime) + (ru1.ru_stime - ru0.ru_stime), 1),
        **load.record(),
        "cpu_count": os.cpu_count(),
        "log": log_path.name,
        "tail": tail[-40:],
        "counts": lane_count_lines(tail),
        # The whole log, not the tail: vitest's failing lines can sit far above its summary.
        "failing_files": lane_failing_files(log) if result == "FAIL" else [],
        "file_seconds": _file_seconds(log.splitlines(), root),
    } | ident | {
        "result": result,
        "reason": reason,
        "exit": rc,
        "time": start.isoformat(timespec="seconds"),
        "seconds": round((now() - start).total_seconds()),
    } | clock.record(time.monotonic() - t0)
    if kinds := kinds_mode(os.environ):
        record["kinds"] = kinds
    record_path(root, key).write_text(json.dumps(record, indent=1) + "\n")
    append_commit_record(root, key, record)
