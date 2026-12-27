from pathlib import Path

from dan.zone.job_claim_marker import job_claim_marker
from dan.zone.ports import Ports


def job_is_fallback_claim(q: Path, job: dict | None, *, ports: Ports) -> bool:
    if job is None:
        return False
    if job["ticket"] == ports.fallback_ticket or job.get("fallback") is True:
        return True
    return job["state"] != "running" and ports.files.exists(job_claim_marker(q, job["ticket"]))
