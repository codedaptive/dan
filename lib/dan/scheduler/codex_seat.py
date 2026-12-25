from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .runtime import Runtime


def codex_seat(rt: Runtime, key: str) -> bool:
    return rt.seat_harness(rt.team.data.manifest, key) == "codex"
