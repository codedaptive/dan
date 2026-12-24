from dan.landing.checks.layout import layout_refusals
from dan.landing.checks.report_layout_failure import report_layout_failure
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def refuse_squash_layout(ports: LandingPorts, team: Team, zone: str, origin: str, key: str) -> None:
    if lines := layout_refusals(ports, str(team.repo), origin, key, key, merge_base=True):
        report_layout_failure(ports.emit, f"squash {zone}", lines)
        raise SystemExit(1)
