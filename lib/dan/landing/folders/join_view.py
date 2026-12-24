from __future__ import annotations

from dan.landing.folders.names_request import names_request
from dan.landing.folders.sets import member_zones
from dan.landing.publication.member_published import member_published
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def _recorded_order(partners: list[str], recorded: list[str]) -> list[str]:
    ranks: dict[str, int] = {}
    for word in recorded:
        ranks.setdefault(word.partition("/")[0], len(ranks))
    return sorted(partners, key=lambda word: (ranks.get(word.partition("/")[0], len(ranks)), word))


def join_view(ports: LandingPorts, team: Team, rec: dict) -> tuple[list[str], list[str], tuple | None]:
    """Resolved safe partners in recorded order, sorted lock zones and set identity for comparison under the locks."""
    zone = rec["zone"]
    partners = ports.request_partners(team, zone, rec["wo"])
    record = ports.zone_set(team, zone)
    zones = {zone}
    landing_set = None
    if record and names_request(record["members"], zone, rec["wo"]):
        dropped = {
            other for other in member_zones(record["members"]) - {zone}
            if member_published(ports, team, record, other)
        }
        members = [member for member in record["members"] if member["zone"] not in dropped]
        partners = [word for word in partners if word.partition("/")[0] not in dropped]
        partners = ports.set_partners(team, zone, members, partners, joining=True)
        zones.update(member_zones(members))
        landing_set = (record["name"], members, record.get("named"))
    partners = _recorded_order(partners, rec.get("partners") or [])
    zones.update(word.partition("/")[0] for word in partners)
    return partners, sorted(zones), landing_set
