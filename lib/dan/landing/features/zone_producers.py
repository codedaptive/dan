from __future__ import annotations

from dan.landing.features.current_children import current_children
from dan.landing.features.producer_word import producer_word
from dan.landing.features.store import FeatureStore
from dan.landing.shared.commands import GATE, die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def zone_producers(ports: LandingPorts, team: Team, zone: str) -> dict[str, str]:
    """{producer: ZONE@COMMIT} of what a ZIT of zone merges beside it (SPEC v5.5 §17A step 3): the producers of its
    joined, unlanded feature children, each at exactly its side's work (producer_word), withdrawn ones left out.
    Refused (exit 3) when one cannot be merged exactly."""
    needed = {}
    for feature in FeatureStore(ports, team).read().values():
        children = {child["id"]: child for child in feature["children"]}
        current = feature.get("current", {})
        for child in current_children(feature):
            if child["group"] != zone or child["state"] not in ("joined", "closed") or "landed" in child:
                continue
            names = [current.get(name, name) for name in child["dependencies"]]
            needed.update({name: children[name] for name in names if children[name]["state"] != "withdrawn"})
    words = {name: producer_word(ports, team, producer) for name, producer in needed.items()}
    if missing := [name for name, word in words.items() if word is None]:
        die(ports, f"zit {zone}: cannot merge exactly the side of producer {', '.join(missing)}: ccwuji takes "
                   "ZONE@COMMIT only for a commit of the zone or its request, and none holds that work", GATE)
    return words
