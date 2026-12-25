from __future__ import annotations

from dan.landing.folders.names_request import names_request
from dan.landing.folders.sets import member_zones
from dan.landing.folders.split_pin import split_pin
from dan.landing.folders.waiting_members import waiting_members
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def _recorded_order(partners: list[str], recorded: list[str]) -> list[str]:
    ranks: dict[str, int] = {}
    for word in recorded:
        ranks.setdefault(split_pin(word)[0].partition("/")[0], len(ranks))
    return sorted(partners, key=lambda word: (ranks.get(word.partition("/")[0], len(ranks)), word))


def join_view(ports: LandingPorts, team: Team, rec: dict) -> tuple[list[str], list[str], tuple | None]:
    """Resolved safe partners in recorded order, sorted lock zones and set identity for comparison under the locks.
    A request its set has released has no partners and no set, and is no other member's partner."""
    zone = rec["zone"]
    record = ports.zone_set(team, zone)
    named = bool(record) and names_request(record["members"], zone, rec["wo"])
    members = waiting_members(record["members"]) if named else []
    if named and not names_request(members, zone, rec["wo"]):
        return [], [zone], None
    partners = [split_pin(word)[0] for word in ports.request_partners(team, zone, rec["wo"])]
    zones = {zone}
    landing_set = None
    if named:
        released = member_zones(record["members"]) - member_zones(members)
        partners = [word for word in partners if word.partition("/")[0] not in released]
        partners = ports.set_partners(team, zone, members, partners, joining=True)
        zones.update(member_zones(members))
        landing_set = (record["name"], members, record.get("named"))
    partners = _recorded_order(partners, rec.get("partners") or [])
    zones.update(word.partition("/")[0] for word in partners)
    return partners, sorted(zones), landing_set
