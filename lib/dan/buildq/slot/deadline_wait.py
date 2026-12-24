from __future__ import annotations

from dan.buildq.slot.slot_always import SlotAlways
from dan.buildq.slot.slot_fault import SlotFault


def deadline_wait(now: float, deadline: float | None, tick: float) -> float:
    if deadline is None:
        return tick
    if now >= deadline:
        raise SlotFault(SlotAlways.DEADLINE, "queue deadline passed")
    return min(tick, deadline - now)
