from __future__ import annotations

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

from .log_folder import log_folder
from .shell_path import shell_path


def remote_log(ports: LandingPorts, team: Team, C: str) -> str:
    new = shell_path(f"{log_folder(ports, team)}/{C}.log")
    return f'f={new}; [ -f "$f" ] || f=~/land-check-logs/{C}.log; '
