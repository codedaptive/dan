from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path


def queue_conf_path(environ: Mapping[str, str], cwd: Path, fallback: str | Path,
                    expand: Callable[[str | Path], str | Path]) -> Path:
    return cwd / expand(environ.get("CODETEAM_QUEUE_CONF") or fallback)
