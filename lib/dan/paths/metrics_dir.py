from __future__ import annotations

from pathlib import Path

from dan.paths.state_root import state_root


def metrics_dir(home: str | Path) -> Path:
    return state_root(home) / "ddfactory"
