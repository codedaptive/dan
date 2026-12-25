from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.slot.always_refused import NOT_STARTED, AlwaysRefused
from dan.buildq.slot.settle_unused import settle_unused


def no_fallback_refusal(ports: SlotPorts, jf: Path | None, why: str) -> AlwaysRefused:
    """The refusal for a queue fault when CODETEAM_SLOT_NO_FALLBACK forbids running outside the queue; the call's
    job, when there is one, is settled first."""
    reason = why + NOT_STARTED
    if jf and not settle_unused(ports, jf, reason):
        reason += f"; job {jf.stem} could not be withdrawn and is left for the runner to settle"
    return AlwaysRefused(7, reason, job_file=jf)
