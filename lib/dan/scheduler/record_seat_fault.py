from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from dan.failures.append_fault import append_fault
from dan.ports.clock import Clock
from dan.ports.files import Files


def record_seat_fault(files: Files, clock: Clock, path: Path | None, *, reason: str, folder: str,
                      log: Callable[[str], None], who: str) -> None:
    """Appends one codeteam2 fault line for a seat; an unset HOME (path None) or a failed write is logged instead."""
    if path is None:
        log(f"{who}: could not record {reason} fault: HOME is unset")
        return
    try:
        append_fault(files, clock, path, tool="codeteam2", version="v2", reason=reason, folder=folder,
                     minutes_lost=0.0)
    except OSError as exc:
        log(f"{who}: could not record {reason} fault: {exc}")
