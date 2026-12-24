from dan.failures.tool_owner import tool_owner
from dan.landing.landing.refusal_tool import refusal_tool
from dan.landing.validation.tool_fault_notice import tool_fault_notice
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def refusal_notice(ports: LandingPorts, team: LandingTeam, commit: str, reason: str) -> None:
    owner = tool_owner(refusal_tool(reason))
    assert owner is not None
    tool_fault_notice(ports, team, commit, reason, tool=owner)
