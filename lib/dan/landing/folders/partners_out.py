from collections import defaultdict
from collections.abc import Iterable

from dan.landing.folders.head_partners import head_partners
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def partners_out(
    ports: LandingPorts, team: LandingTeam, members: list[dict], out: Iterable[str]
) -> dict[str, list[str]]:
    """Return additional members going back and their returning partners, both in batch order."""
    returning = set(out)
    if not returning or len(members) < 2:
        return {}
    partners = {
        member["change_id"]: _linked(member, members, set(head_partners(ports, team, member["zone"])))
        for member in members if member["change_id"] not in returning
    }
    _include_dependents(partners, returning)
    return {
        cid: [partner for partner in linked if partner in returning]
        for cid, linked in partners.items() if cid in returning
    }


def _linked(member: dict, members: list[dict], zones: set[str]) -> list[str]:
    stamp = member.get("v55_set")
    return [
        other["change_id"] for other in members
        if other["change_id"] != member["change_id"]
        and (other["zone"] in zones or (stamp is not None and other.get("v55_set") == stamp))
    ]


def _include_dependents(partners: dict[str, list[str]], returning: set[str]) -> None:
    dependents: dict[str, list[str]] = defaultdict(list)
    for cid, linked in partners.items():
        for partner in linked:
            dependents[partner].append(cid)
    pending = list(returning)
    while pending:
        for cid in dependents[pending.pop()]:
            if cid not in returning:
                returning.add(cid)
                pending.append(cid)
