from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path


def codex_home(environ: Mapping[str, str], expand: Callable[[str], str]) -> Path:
    value = environ.get("CODEX_HOME", "")
    return Path(expand(value if value.strip() else "~/.codex"))
