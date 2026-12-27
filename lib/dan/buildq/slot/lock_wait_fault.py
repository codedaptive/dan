from dan.buildq.lock_wait_seconds import lock_wait_seconds
from dan.buildq.queue import NO_TICKET
from dan.buildq.slot.fault_folder import fault_folder
from dan.buildq.slot.slot_name import SLOT
from dan.failures.append_unless_logged import append_unless_logged
from dan.model.errors import LockStall
from dan.paths.fault_log import fault_log_path


def lock_wait_fault(ports, error: LockStall, reason: str | None = None, *,
                    job: dict | None = None,
                    purpose: str = "record the build's exit", outcome: str = "the job is left for the runner",
                    tool: str = SLOT) -> None:
    """Appends the lock-wait fault line for creator, naming the job's worktree when `job` is given,
    otherwise the caller's folder, and why the write did not happen:
    Q/.lock could not be taken (`error` has a cause; no minutes lost), or the wait for it gave up. `purpose`
    names the write and `outcome` what its absence leaves. The line names `error.ticket` as `(ticket <t>)` before the
    outcome, unless it is NO_TICKET. `reason`, when given, ends the line's reason. `tool` is the tool the line is
    logged under. A fault log that cannot be written is swallowed."""
    if error.__cause__ is not None:
        failure, minutes_lost = "could not take Q/.lock", 0.0
    else:
        failure, minutes_lost = "gave up waiting for Q/.lock", lock_wait_seconds(ports.env) / 60
    ticket = "" if error.ticket == NO_TICKET else f" (ticket {error.ticket})"
    line = f"lock-wait: {failure} to {purpose}{ticket}; {outcome}"
    if reason:
        line += f"; {reason}"
    try:
        append_unless_logged(ports.files, ports.clock, fault_log_path(ports.home), tool=tool, version="unknown",
                             reason=line, folder=fault_folder(ports, job), minutes_lost=minutes_lost)
    except OSError:
        pass
