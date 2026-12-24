from __future__ import annotations

import math


def lock_take_time(text: str) -> float | None:
    try:
        taken = float(text.strip())
    except ValueError:
        return None
    return taken if math.isfinite(taken) else None
