from __future__ import annotations

from dan.landing.folders.names_request import names_request
from dan.landing.folders.retired_zone_set import retired_zone_set
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def set_source(ports: LandingPorts, team: Team, rec: dict) -> dict | None:
    if not rec.get("zone"):
        return None
    record_set = ports.zone_set(team, rec["zone"]) or retired_zone_set(ports, team, rec["zone"])
    return record_set if record_set and names_request(record_set["members"], rec["zone"], rec["wo"]) else None
