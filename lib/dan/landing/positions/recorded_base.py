from __future__ import annotations

import re

from dan.landing.land_files import POSITIONS_FILE
from dan.landing.positions.guard import recorded_positions
from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def recorded_base(ports: LandingPorts, team: Team) -> str | None:
    """Return the recorded base as a full commit ID when Git can resolve it."""
    sha = (recorded_positions(ports, team.dir / POSITIONS_FILE) or {}).get(
        f"refs/heads/{team.m.get('base', 'main')}"
    )
    if not sha or not re.fullmatch(r"[0-9a-fA-F]{4,40}", sha.strip()):
        return sha
    result = git(ports, team.repo, "rev-parse", "-q", "--verify", f"{sha.strip()}^{{commit}}", check=False)
    if result.returncode != 0:
        return sha
    return result.stdout.strip() or sha
