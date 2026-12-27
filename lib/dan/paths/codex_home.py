from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

from dan.model.codex_launch_refused import CodexLaunchRefused


def codex_home(environ: Mapping[str, str], expand: Callable[[str], str]) -> Path:
    value = environ.get("CODEX_HOME", "")
    if not value.strip():
        raise CodexLaunchRefused("codex-home-unset", "CODEX_HOME")
    return Path(expand(value))
