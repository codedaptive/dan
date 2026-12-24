from dan.failures.append_fault import append_fault
from dan.paths.fault_log import fault_log_path
from dan.ports.landing import LandingPorts


def append_tool_fault(
    ports: LandingPorts, *, tool: str, reason: str, folder: str, minutes_lost: float,
) -> None:
    append_fault(
        ports.files, ports.clock, fault_log_path(ports.files.expanduser("~", strict=True)),
        tool=tool, version="unknown", reason=reason, folder=folder, minutes_lost=minutes_lost,
    )
