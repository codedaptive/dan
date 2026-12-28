from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from dan.model.team import Session

from .codex_plugin_root import codex_plugin_root
from .codex_seat import codex_seat

if TYPE_CHECKING:
    from .runtime import Runtime


def command_roots(rt: Runtime, s: Session, rec: dict) -> tuple[Path, ...]:
    if codex_seat(rt, s.key):
        root = codex_plugin_root(rt, s, rec)
        return (root,) if root else ()
    return s.cwd / ".claude", Path(rt.files.expanduser("~", strict=True)) / ".claude"
