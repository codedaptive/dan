from __future__ import annotations

import dan.landing.folders.membership as folders_membership
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def known_partners(ports: LandingPorts, team: Team, rec: dict, known: dict[str, list[str]]) -> list[str]:
    if rec["wo"] in known:
        return known[rec["wo"]]
    return folders_membership.request_partners(ports, team, rec["zone"], rec["wo"])
