from dan.failures.append_fault import append_fault
from dan.landing.shared.fault_notice import fault_notice
from dan.model.text_without_credentials import text_without_credentials
from dan.paths.fault_log import fault_log_path
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def zone_push_fault(ports: LandingPorts, team: Team, owner: str, reason: str) -> None:
    """Write one fault line of the zone push, with the owner of the fix as its tool."""
    record = append_fault(ports.files, ports.clock, fault_log_path(ports.home), tool=owner, version="unknown",
                          reason=text_without_credentials(reason), folder=str(team.repo), minutes_lost=0)
    fault_notice(ports, team, record)
