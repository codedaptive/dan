from __future__ import annotations

from dan.buildq.job_claim_marker import JobClaimMarker
from dan.model.job_claim import JobClaim


class RunnerClaimed:
    def reconcile_claimed(self, job: dict) -> None:
        if job["ticket"] not in self.listed_claims:
            return
        claim = JobClaimMarker(self.ports.files, self.q).read(job["ticket"])
        if (isinstance(claim, JobClaim) and claim.host == self.ports.host
                and not self.ports.proc.pid_alive(claim.pid, started=claim.time)):
            self.settle(job, "broken", expect="queued", reason=f"claimed by pid {claim.pid} on {claim.host}, "
                        "which ended without running or settling the job")
