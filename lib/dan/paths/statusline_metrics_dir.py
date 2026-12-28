from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

from .home import expand_home


def statusline_metrics_dir(
    home: str | Path,
    environ: Mapping[str, str] | None = None,
    named_user: Callable[[str], str | None] | None = None,
) -> Path:
    value = environ.get("CLAUDE_METRICS_DIR") if environ is not None else None
    if not value:
        return Path(home) / ".local/state/ccdan/statusline"
    if "\0" in value:
        return Path(value)
    try:
        expanded = expand_home(value, str(home) or ".", named_user or (lambda user: None))
    except ValueError:
        return Path(value)
    return Path(expanded)
