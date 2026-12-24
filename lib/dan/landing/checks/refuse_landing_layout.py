from dan.landing.checks.layout import layout_refusals
from dan.landing.checks.layout_refused import LayoutRefused
from dan.landing.folders.coordinators import zone_coordinator
from dan.landing.shared.commands import CONFLICT
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def refuse_landing_layout(ports: LandingPorts, team: Team, change_id: str, zone: str, current: str) -> None:
    lines = layout_refusals(ports, str(team.repo), f"{current}^", current, team.integration)
    if not lines:
        return
    for line in lines:
        ports.emit(line)
    team.notify(
        zone_coordinator(team, zone), "REQUEST",
        f"{change_id} refused on {team.integration}; fix and squash again: {'; '.join(lines)}",
    )
    ports.emit(f"refused {change_id}: back to zone/{zone}")
    raise LayoutRefused(CONFLICT)
