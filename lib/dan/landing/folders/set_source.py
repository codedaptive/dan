from __future__ import annotations

from dan.landing.folders.names_request import names_request
from dan.landing.folders.retired_zone_set import retired_zone_set
from dan.landing.folders.waiting_members import waiting_members
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def set_source(ports: LandingPorts, team: Team, rec: dict) -> dict | None:
    if not rec.get("zone"):
        return None
    record_set = ports.zone_set(team, rec["zone"]) or retired_zone_set(ports, team, rec["zone"])
    if record_set and names_request(waiting_members(record_set["members"]), rec["zone"], rec["wo"]):
        return record_set
    return None
