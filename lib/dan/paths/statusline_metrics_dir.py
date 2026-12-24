from __future__ import annotations

from pathlib import Path

from dan.paths.metrics_dir import metrics_dir


def statusline_metrics_dir(home: str | Path) -> Path:
    return metrics_dir(home) / "control" / "gauntlet" / "statusline"
