from __future__ import annotations

from collections.abc import Callable


def local_load(getloadavg: Callable[[], tuple[float, float, float]] | None) -> float | None:
    return getloadavg()[0] if getloadavg is not None else None
