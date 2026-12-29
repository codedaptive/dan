from collections.abc import Iterable

from dan.landing.landing.holds import squash_holds
from dan.landing.landing.returning_partners import returning_partners
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def held_out(
    ports: LandingPorts, team: LandingTeam, members: list[dict], out: Iterable[str]
) -> tuple[set[str], dict[str, list[str]]]:
    """Report additional holds in batch order and find partners of held or already returning members."""
    returning = set(out)
    holds = squash_holds(ports, team)
    held = set()
    for member in members:
        cid = member["change_id"]
        if cid in holds and cid not in returning:
            held.add(cid)
            ports.emit(f"held {cid}: {holds[cid]['because']}; not re-staged")
    return held, returning_partners(ports, team, members, returning | held)
