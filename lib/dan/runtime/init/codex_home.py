from __future__ import annotations

from pathlib import Path


def codex_home(t) -> Path:
    return t.home / "codex-home"
