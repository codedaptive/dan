from __future__ import annotations

from dan.landing.features.child_revision import child_revision
from dan.landing.features.revision_key import revision_key
from dan.landing.features.store import FeatureStore
from dan.landing.features.update_child import update_child
from dan.landing.shared.commands import out
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def record_join(ports: LandingPorts, team: Team, rec: dict, revisions: dict[str, str] | None = None) -> None:
    """Record a feature child's join: the zone commit its consumers may take, and the producer revisions it joined
    with (SPEC v5.5 §17A step 9). A withdrawn child stays withdrawn."""
    if "parent" not in rec or FeatureStore(ports, team).child(rec["wo"])["state"] == "withdrawn":
        return
    update_child(ports, team, rec, state="joined", joined=out(ports, rec["tree"], "rev-parse", rec["bookmark"]),
                 revision=revision_key(revisions) if revisions else child_revision(ports, team, rec)["revision"])
