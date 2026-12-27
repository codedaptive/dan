import sys
from pathlib import Path

from dan.failures.append_fault import append_fault
from dan.model.dan_version import dan_version
from dan.paths.fault_log import fault_log_path
from dan.zone.ports import ZoneContext

QUEUE_WAIT_FAULT_SECONDS = 1800


def wait_queue_fault(started: float, logged: bool, folder: str | Path, *, ports: ZoneContext) -> bool:
    if logged:
        return True
    elapsed = ports.clock.now() - started
    if elapsed < QUEUE_WAIT_FAULT_SECONDS:
        return False
    try:
        append_fault(ports.files, ports.clock, fault_log_path(ports.home),
                     tool="zone-tool", version=dan_version(), reason="queue-timeout",
                     folder=str(folder), minutes_lost=elapsed / 60, lock_bound=0)
    except OSError:
        print("zone-tool: queue-timeout fault line could not be written", file=sys.stderr)
    return True
