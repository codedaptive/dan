from __future__ import annotations

from pathlib import Path


def fault_log_path(home: str | Path) -> Path:
    return Path(home) / ".local/state/code-chi/tool-faults.log"
