from __future__ import annotations

from dan.landing.folders.member_joined import member_joined
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def unjoined_partners(ports: LandingPorts, team: Team, rec: dict, partners: list[str]) -> list[str]:
    unjoined = []
    for word in dict.fromkeys([*partners, *(rec.get("partners") or [])]):
        zone, slash, wo = word.partition("/")
        if slash and not member_joined(ports, team, zone, wo):
            unjoined.append(word)
    return unjoined
