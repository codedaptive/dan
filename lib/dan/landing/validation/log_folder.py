from __future__ import annotations

from dan.paths.land_check_logs import land_check_logs
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def log_folder(ports: LandingPorts, team: Team) -> str:
    return land_check_logs(str(team.root), str(ports.home))
