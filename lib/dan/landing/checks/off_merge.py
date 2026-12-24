from __future__ import annotations

import json
from pathlib import Path

from dan.landing.checks.context import tool_check_key
from dan.landing.folders.missing_partner_sides import missing_partner_sides
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def off_merge(ports: LandingPorts, team: Team, top: Path, wo: str | None) -> str | None:
    try:
        key = tool_check_key(ports, team, top, wo)
        path = team.wo_file(key)
        if not ports.files.exists(path):
            return None
        missing = missing_partner_sides(ports, team, json.loads(ports.files.read_text(path)), forward=True)
    except Exception as e:
        return f"the landing set lookup failed: {e}"
    if not missing:
        return None
    return (f"{key} is not on its landing set's merge: its folder lacks {', '.join(missing)}; "
            f"run codeteam-land {team.manifest} join {key} (it puts {key} on its merge), then tool-check again")
