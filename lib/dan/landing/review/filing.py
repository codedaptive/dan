"""Filing for landing reviews."""
from dan.landing.findings.store import change_finding
from dan.ports.landing import LandingPorts


def cmd_finding(team, a, *, ports: LandingPorts) -> None:
    """File a finding on a published change (change_finding)."""
    change_finding(ports, team, a)
