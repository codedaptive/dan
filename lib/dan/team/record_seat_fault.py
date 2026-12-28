from __future__ import annotations

import errno
from collections.abc import Callable
from contextlib import ExitStack
from math import floor
from pathlib import Path

from dan.failures.append_fault import append_fault
from dan.failures.append_unlocked import append_unlocked
from dan.failures.bounded_lock import bounded_lock
from dan.failures.raise_repeated_fault import raise_repeated_fault
from dan.model.errors import FileError
from dan.model.fault_record import FaultRecord
from dan.model.worktree_team import worktree_team
from dan.ports.clock import Clock
from dan.ports.files import Files
from dan.team.fault_log_tool import FAULT_LOG_TOOL, FAULT_LOG_VERSION


def record_seat_fault(files: Files, clock: Clock, path: Path | None, *, reason: str, folder: str,
                      log: Callable[[str], None], who: str, orchestrator: str,
                      send: Callable[[str, str], object], label: str | None = None) -> None:
    if label is None:
        label = reason
    if path is None:
        log(f"{who}: could not record {label} fault: HOME is unset")
        return
    team = worktree_team(folder)
    try:
        files.ensure_folder(Path(path).parent)
        with ExitStack() as held:
            try:
                held.enter_context(bounded_lock(files, clock, f"{path}.lock", log=path,
                                                orchestrator=orchestrator, team=team, send=send))
            except FileError as exc:
                if exc.errno != errno.ETIMEDOUT:
                    raise
                append_unlocked(files, path, FaultRecord(float(floor(clock.now())), FAULT_LOG_TOOL,
                                                         FAULT_LOG_VERSION, reason, folder, 0.0))
                log(f"{who}: recorded {label} fault unlocked: {exc}")
                return
            append_fault(files, clock, path, tool=FAULT_LOG_TOOL, version=FAULT_LOG_VERSION,
                         reason=reason, folder=folder, minutes_lost=0.0)
            try:
                raise_repeated_fault(files, clock, path, reason, orchestrator, send,
                                     tool=FAULT_LOG_TOOL, team=team)
            except Exception as exc:
                log(f"{who}: recorded {label} fault; repeat check failed: {exc}")
    except OSError as exc:
        log(f"{who}: could not record {label} fault: {exc}")
