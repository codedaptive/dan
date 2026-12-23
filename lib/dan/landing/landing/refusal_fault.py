from pathlib import Path

from dan.failures.append_fault import append_fault
from dan.landing.landing.refusal_tool import refusal_tool
from dan.paths.fault_log import fault_log_path
from dan.ports.landing import LandingPorts


def refusal_fault(ports: LandingPorts, folder: str | Path, reason: str, seconds: float) -> None:
    append_fault(
        ports.files, ports.clock, fault_log_path(ports.home),
        tool=refusal_tool(reason), version="unknown", reason=reason,
        folder=str(folder), minutes_lost=seconds / 60,
    )
