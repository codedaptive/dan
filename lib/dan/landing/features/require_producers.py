from __future__ import annotations

from dan.landing.features.store import FeatureStore
from dan.landing.shared.commands import GATE, die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def require_producers(ports: LandingPorts, team: Team, rec: dict) -> None:
    """Refuse (exit 3) the join of a feature child while a producer it names has not joined (SPEC v5.5 §17A step 3);
    a withdrawn producer never has."""
    if "parent" not in rec:
        return
    store = FeatureStore(ports, team)
    features = store.read()
    waiting = [name for name in store.child(rec["wo"], features)["dependencies"]
               if store.child(name, features)["state"] not in ("joined", "closed")]
    if waiting:
        die(ports, f"join {rec['wo']}: producers not joined: {', '.join(waiting)}; join again once they have", GATE)
