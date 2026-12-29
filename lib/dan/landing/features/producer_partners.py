from __future__ import annotations

from dan.landing.features.same_work import same_work
from dan.landing.features.store import FeatureStore
from dan.landing.shared.commands import GATE, die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def producer_partners(ports: LandingPorts, team: Team, rec: dict, partners: list[str]) -> tuple[list[str], dict[str, str]]:
    sides = FeatureStore(ports, team).sides(rec["wo"])
    groups = {name: zone for zone, name in (partner.split("/", 1) for partner in partners)}
    if groups.keys() != sides.keys():
        die(ports, f"join {rec['wo']}: producer sides changed while taking the locks; join again", GATE)
    if all(same_work(ports, team, f"refs/heads/zone/{groups[name]}", side) for name, side in sides.items()):
        return list(groups.values()), {}
    return [], sides
