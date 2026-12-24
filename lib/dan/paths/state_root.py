from __future__ import annotations

from pathlib import Path


def state_root(home: str | Path) -> Path:
    return Path(home) / ".local/state/codeteam"
