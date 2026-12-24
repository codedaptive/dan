from __future__ import annotations

from dan.landing.folders.member_joined import member_joined
from dan.landing.shared.records import read_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def unjoined_partners(ports: LandingPorts, team: Team, rec: dict, partners: list[str]) -> list[str]:
    """The partner requests, as ZONE/WO, among partners and the record's own partner words that have not joined.
    A partner request whose folder is gone comes back from request_partners as its zone; only the record names it.
    A partner that joined and landed keeps its joined record as <wo>.landed.json."""
    unjoined = []
    for word in dict.fromkeys([*partners, *(rec.get("partners") or [])]):
        zone, slash, wo = word.partition("/")
        if slash and not member_joined(ports, team, zone, wo) and not _landed(ports, team, zone, wo):
            unjoined.append(word)
    return unjoined


def _landed(ports: LandingPorts, team: Team, zone: str, wo: str) -> bool:
    try:
        record = read_record(ports.files, team.wo_file(wo).with_suffix(".landed.json"), None)
    except (OSError, ValueError):
        return False
    return isinstance(record, dict) and record.get("zone") == zone and "joined" in record
