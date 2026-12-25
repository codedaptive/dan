from __future__ import annotations

from dan.landing.folders.names_request import names_request
from dan.landing.folders.retired_zone_set import retired_zone_set
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def set_source(ports: LandingPorts, team: Team, rec: dict) -> dict | None:
    if not rec.get("zone"):
        return None
    if live := ports.zone_set(team, rec["zone"]):
        waiting = [member for member in live["members"] if member.get("outcome") != "released"]
        return live if names_request(waiting, rec["zone"], rec["wo"]) else None
    record_set = retired_zone_set(ports, team, rec["zone"])
    return record_set if record_set and names_request(record_set["members"], rec["zone"], rec["wo"]) else None
