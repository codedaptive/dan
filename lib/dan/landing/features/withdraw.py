from __future__ import annotations

from dan.landing.features.refuse_feature import refuse_feature
from dan.landing.features.store import FeatureStore
from dan.landing.folders.guards import require_landing
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_wo_withdraw(ports: LandingPorts, team: Team, a):
    """A child that is cut or joined leaves its feature and stays listed as withdrawn (SPEC v5.5 §17A steps 1 and 9).
    Its consumers keep naming it, unmet. Its folder is left as it is; --reason goes to its work order record. Refused:
    not-found (exit 4), and transition-not-allowed (exit 3) for a child closed or already withdrawn."""
    require_landing(ports, "wo-withdraw", team)
    what = f"wo-withdraw {a.wo}"
    store = FeatureStore(ports, team)
    with store.edit() as features:
        child = store.child(a.wo, features)
        if child is None:
            refuse_feature(ports, f"{what}: not-found: no feature child")
        if child["state"] not in ("cut", "joined"):
            refuse_feature(ports, f"{what}: transition-not-allowed: already {child['state']}",
                           "transition-not-allowed")
        child["state"] = "withdrawn"
    if ports.files.exists(team.wo_file(a.wo)):
        team.save_wo(team.wo(a.wo) | {"withdraw_reason": a.reason})
    ports.emit(f"{what}: withdrawn from feature {child['parent']}")
