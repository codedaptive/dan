from __future__ import annotations

from pathlib import Path

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

from .log_folder import log_folder


def local_log(ports: LandingPorts, team: Team, C: str) -> Path:
    log = Path(ports.files.expand_home(f"{log_folder(ports, team)}/{C}.log", str(ports.home)))
    return log if ports.files.exists(log) else ports.home / "land-check-logs" / f"{C}.log"
