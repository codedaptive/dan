from __future__ import annotations

import re

from dan.landing.features.check_producers import check_producers
from dan.landing.features.refuse_feature import refuse_feature
from dan.landing.features.store import FeatureStore
from dan.landing.findings.counts import aware_time
from dan.landing.folders.guards import require_landing
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_add_dependency(ports: LandingPorts, team: Team, a):
    """Give a child one more producer, once, with no recut: its folder, state and checks stay, and it takes the
    producer's code at its next join (SPEC v5.5 §17A step 9). A producer it already names is unchanged. Refused:
    bad-id, bad-time, evidence-missing (a blank --actor), transition-not-allowed for a closed or withdrawn
    child and bad-dependency (exit 3 each), and not-found (exit 4). Who added it, when and on what evidence go to the
    child's work order record."""
    require_landing(ports, "add-dependency", team)
    what = f"add-dependency {a.wo}"
    _check_arguments(ports, what, a)
    store = FeatureStore(ports, team)
    with store.edit() as features:
        child = store.child(a.wo, features)
        if child is None:
            refuse_feature(ports, f"{what}: not-found: no feature child")
        if a.depends_on in child["dependencies"]:
            ports.emit(f"{what}: unchanged")
            return
        if child["state"] in ("closed", "withdrawn"):
            refuse_feature(ports, f"{what}: transition-not-allowed: already {child['state']}",
                           "transition-not-allowed")
        feature = features[child["parent"]]
        siblings = {sibling["id"]: sibling for sibling in feature["children"]}
        check_producers(ports, what, siblings, feature.get("current", {}), a.wo, [a.depends_on])
        child["dependencies"].append(a.depends_on)
    if ports.files.exists(team.wo_file(a.wo)):
        rec = team.wo(a.wo)
        rec.update(dependencies=child["dependencies"], partners=store.partners(a.wo))
        rec.setdefault("added_dependencies", []).append(
            {"dependency": a.depends_on, "at": a.at, "actor": a.actor, "evidence": a.evidence})
        team.save_wo(rec)
    ports.emit(f"{what}: now depends on {a.depends_on}")


def _check_arguments(ports: LandingPorts, what: str, a) -> None:
    for name in (a.wo, a.depends_on):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
            refuse_feature(ports, f"{what}: bad-id: {name!r}", "bad-id")
    if aware_time(a.at) is None:
        refuse_feature(ports, f"{what}: bad-time: {a.at!r}", "bad-time")
    if not a.actor.strip():
        refuse_feature(ports, f"{what}: evidence-missing", "evidence-missing")
