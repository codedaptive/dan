from dan.failures.append_unless_logged import append_unless_logged
from dan.model.exit_fields import exit_fields
from dan.paths.fault_log import fault_log_path

REASON = "ccjin prove exited 4: Jin's setup needs creator"


def creator_fields(rc: int) -> dict:
    return {"reason": REASON, **exit_fields(rc, REASON)}


def creator_fault(ports, folder: str) -> None:
    """Appends the section 28 fault line for creator, naming `folder`. A fault log that cannot be written is
    swallowed: the job is already settled."""
    try:
        append_unless_logged(ports.files, ports.clock, fault_log_path(ports.home), tool="ccjin", version="unknown",
                             reason=REASON, folder=folder, minutes_lost=0.0)
    except OSError:
        pass
