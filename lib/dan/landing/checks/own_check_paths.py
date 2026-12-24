from pathlib import Path

from dan.buildq.read_json import read_json
from dan.landing.checks.context import tool_check_key
from dan.landing.checks.record import own_diff_paths
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def own_check_paths(ports: LandingPorts, team: Team, top: Path, wo: str | None, base: str) -> list[str] | None:
    """Return the request's added or changed files, or None outside a request folder."""
    key = tool_check_key(ports, team, top, wo)
    rec = read_json(ports.files, team.wo_file(key))
    if not isinstance(rec, dict):
        return None
    return [
        str(top / name)
        for name in own_diff_paths(ports, team, top, base, rec.get("paths"), include_deleted=False)
    ]
