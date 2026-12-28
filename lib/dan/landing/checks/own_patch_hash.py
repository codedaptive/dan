from pathlib import Path

from dan.landing.checks.own_commit_sides import own_commit_sides
from dan.landing.checks.patch_hash import patch_hash
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def own_patch_hash(ports: LandingPorts, team: Team, top: Path, base: str) -> str:
    """Hash the sorted stable patch IDs of the request's own non-merge commits."""
    return patch_hash(ports, top, "HEAD", base, *own_commit_sides(ports, top, base))
