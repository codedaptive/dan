from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.slot.always_refused import NOT_STARTED, AlwaysRefused
from dan.buildq.slot.withdrawn_reason import withdrawn_reason


def no_fallback_refusal(ports: SlotPorts, jf: Path | None, why: str) -> AlwaysRefused:
    """The refusal for a queue fault when CODETEAM_SLOT_NO_FALLBACK forbids running outside the queue; the call's
    job, when there is one, is settled first."""
    reason = why + NOT_STARTED
    if jf:
        reason = withdrawn_reason(ports, jf, reason)
    return AlwaysRefused(7, reason, job_file=jf)
