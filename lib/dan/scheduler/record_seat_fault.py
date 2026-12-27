from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from dan.failures.append_fault import append_fault
from dan.failures.raise_repeated_fault import raise_repeated_fault
from dan.model.worktree_team import worktree_team
from dan.ports.clock import Clock
from dan.ports.files import Files
from dan.scheduler.fault_log_tool import FAULT_LOG_TOOL, FAULT_LOG_VERSION


def record_seat_fault(files: Files, clock: Clock, path: Path | None, *, reason: str, folder: str,
                      log: Callable[[str], None], who: str, orchestrator: str,
                      send: Callable[[str, str], object]) -> None:
    if path is None:
        log(f"{who}: could not record {reason} fault: HOME is unset")
        return
    try:
        append_fault(files, clock, path, tool=FAULT_LOG_TOOL, version=FAULT_LOG_VERSION,
                     reason=reason, folder=folder, minutes_lost=0.0)
    except OSError as exc:
        log(f"{who}: could not record {reason} fault: {exc}")
    else:
        raise_repeated_fault(files, clock, path, reason, orchestrator, send,
                             tool=FAULT_LOG_TOOL, team=worktree_team(folder))
