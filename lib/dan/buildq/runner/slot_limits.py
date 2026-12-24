from __future__ import annotations

import math
from dataclasses import dataclass

from dan.buildq.runner.constants import SLOT_G7_WALL_MINUTES, SLOT_SILENCE_MINUTES, SLOT_WALL_MINUTES


@dataclass(frozen=True)
class SlotLimits:
    silence_s: float = SLOT_SILENCE_MINUTES * 60
    wall_s: float = SLOT_WALL_MINUTES * 60
    g7_wall_s: float = SLOT_G7_WALL_MINUTES * 60

    @classmethod
    def from_table(cls, data: dict) -> SlotLimits:
        def seconds(key: str, default: float) -> float:
            minutes = data.get(key)
            if type(minutes) not in (int, float) or minutes <= 0:
                return default
            try:
                value = minutes * 60.0
            except OverflowError:
                return default
            return value if math.isfinite(value) else default

        return cls(seconds("slot_silence_minutes", cls.silence_s),
                   seconds("slot_wall_minutes", cls.wall_s),
                   seconds("slot_g7_wall_minutes", cls.g7_wall_s))
