from __future__ import annotations

import datetime as dt

from dan.landing.review.publications import published_rows
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def member_published(ports: LandingPorts, team: Team, landing_set: dict, zone: str) -> bool:
    remaining = {member["wo"] for member in landing_set["members"] if member["zone"] == zone}
    if not remaining:
        return False
    named = dt.datetime.fromisoformat(landing_set["named"])
    for row in published_rows(ports, team):
        if row["zone"] == zone and dt.datetime.fromisoformat(row["time"]) >= named:
            remaining.difference_update(row.get("wos", ()))
            if not remaining:
                return True
    return False
