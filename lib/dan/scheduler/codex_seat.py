from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .runtime import Runtime


def codex_seat(rt: Runtime, key: str) -> bool:
    harness_of = getattr(rt, "seat_harness", None)
    return harness_of is not None and harness_of(rt.team.data.manifest, key) == "codex"
