from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path


def statusline_metrics_dir(home: str | Path, environ: Mapping[str, str] | None = None) -> Path:
    value = environ.get("CLAUDE_METRICS_DIR") if environ is not None else None
    if not value:
        return Path(home) / ".local/state/ccdan/statusline"
    if value == "~" or value.startswith("~/"):
        return Path(home) / Path(value).relative_to("~")
    return Path(value)
