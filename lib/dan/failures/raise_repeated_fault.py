from __future__ import annotations

import math
from collections.abc import Callable
from pathlib import Path

from dan.failures.read_faults import read_faults

REPEAT_WINDOW_SECONDS = 3600


def raise_repeated_fault(files, clock, log: str | Path, reason: str, orchestrator: str,
                         send: Callable[[str, str], object]) -> bool:
    now = clock.now()
    through_now = math.nextafter(now, math.inf)
    folders = [record.folder for record in read_faults(files, log, now - REPEAT_WINDOW_SECONDS, through_now)
               if record.reason == reason]
    if len(folders) != 2:
        return False
    send(orchestrator, f"fault {reason} seen twice within {REPEAT_WINDOW_SECONDS // 60} minutes, "
                       f"in {folders[0]} and {folders[1]}")
    return True
