from dan.buildq.lock_wait_seconds import lock_wait_seconds
from dan.buildq.slot.fault_folder import fault_folder
from dan.buildq.slot.slot_name import SLOT
from dan.failures.append_unless_logged import append_unless_logged
from dan.paths.fault_log import fault_log_path

LOCK_WAIT_REASON = ("lock-wait: gave up waiting for Q/.lock to record the build's exit; "
                    "the job is left for the runner")


def lock_wait_fault(ports) -> None:
    """Appends the lock-wait fault line for creator, naming the caller's folder. A fault log that cannot be written
    is swallowed: the caller has already reported the stall on stderr."""
    try:
        append_unless_logged(ports.files, ports.clock, fault_log_path(ports.home), tool=SLOT, version="unknown",
                             reason=LOCK_WAIT_REASON, folder=fault_folder(ports, None),
                             minutes_lost=lock_wait_seconds(ports.env) / 60)
    except OSError:
        pass
