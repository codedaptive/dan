from __future__ import annotations

from dan.buildq.slot.slot_always import SlotAlways
from dan.buildq.slot.slot_fault import SlotFault
from dan.model.errors import QueueUnavailable


def admission_fault(error: Exception, always: bool) -> SlotFault:
    if isinstance(error, SlotFault):
        return SlotFault(error.code, f"withdrawn: {error}")
    why = str(error) if isinstance(error, QueueUnavailable) else f"{type(error).__name__}: {error}"
    return SlotFault(SlotAlways.QUEUE_FAULT, f"queue fault: {why}; ARGV did not start" if always else why)
