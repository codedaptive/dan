import os
from collections.abc import Callable, Mapping
from pathlib import Path

from dan.paths.home import expand_home

__all__ = ["metrics_dir"]


def _nobody(_user: str) -> None:
    return None


def metrics_dir(
    environ: Mapping[str, str],
    home: str | Path,
    named_user: Callable[[str], str | None] = _nobody,
) -> Path:
    if override := environ.get("CLAUDE_METRICS_DIR"):
        return Path(expand_home(override, os.fspath(home), named_user))
    return Path(home) / ".local/state/ccdan/statusline"
