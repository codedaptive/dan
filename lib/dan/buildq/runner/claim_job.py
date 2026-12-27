from dan.buildq.job_claim_marker import JobClaimMarker
from dan.buildq.slot.fault_folder import fault_folder
from dan.buildq.slot.fault_reason import fault_reason
from dan.failures.append_unless_logged import append_unless_logged
from dan.model.errors import FileError
from dan.model.job_claim import JobClaim
from dan.paths.fault_log import fault_log_path


def claim_job(ports, marker: JobClaimMarker, ticket: str, claim: JobClaim, job: dict) -> bool:
    try:
        return marker.claim(ticket, claim)
    except FileError as error:
        try:
            append_unless_logged(
                ports.files, ports.clock, fault_log_path(ports.home), tool="buildq", version="unknown",
                reason=f"runner-claim: could not create {marker.path(ticket)}: {fault_reason(error)}; "
                       "the job stays queued and unclaimed",
                folder=fault_folder(ports, job), minutes_lost=0.0,
            )
        except OSError:
            pass
        return False
