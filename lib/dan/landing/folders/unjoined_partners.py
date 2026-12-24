from __future__ import annotations

from dan.landing.folders.member_joined import member_joined
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def unjoined_partners(ports: LandingPorts, team: Team, rec: dict, partners: list[str]) -> list[str]:
    """The partner requests, as ZONE/WO, among partners and the record's own partner words that have not joined.
    A partner request whose folder is gone comes back from request_partners as its zone; only the record names it."""
    unjoined = []
    for word in dict.fromkeys([*partners, *(rec.get("partners") or [])]):
        zone, slash, wo = word.partition("/")
        if slash and not member_joined(ports, team, zone, wo):
            unjoined.append(word)
    return unjoined
