from pathlib import Path

from dan.landing.folders.refusal_tool import refusal_tool
from dan.landing.shared.append_tool_fault import append_tool_fault
from dan.ports.landing import LandingPorts


def refusal_fault(ports: LandingPorts, folder: str | Path, reason: str, seconds: float) -> None:
    append_tool_fault(ports, tool=refusal_tool(reason), reason=reason, folder=str(folder), minutes_lost=seconds / 60)
