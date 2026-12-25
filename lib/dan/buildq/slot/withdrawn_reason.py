from pathlib import Path

from dan.buildq.slot.settle_unused import settle_unused


def withdrawn_reason(ports, job_file: Path, reason: str) -> str:
    """Settles a job its call will not use with `reason`, and returns the reason to report: `reason` itself, or, when
    the settle did not land, `reason` saying the job is left for the runner."""
    if settle_unused(ports, job_file, reason):
        return reason
    return reason + f"; job {job_file.stem} could not be withdrawn and is left for the runner to settle"
