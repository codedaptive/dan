from __future__ import annotations

from dan.landing.folders.contained_in_tip import contained_in_tip
from dan.landing.records.request_record import request_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def mark_push_pending(ports: LandingPorts, team: Team, zone: str, tip: str) -> None:
    """Mark each joined request of the zone that tip holds as waiting on the push of tip to be read back."""
    wo_dir = team.dir / "wo"
    for path in sorted(ports.files.glob(wo_dir, "*.json")):
        if path.name.endswith((".landed.json", ".retired.json")):
            continue
        found = request_record(ports.files, wo_dir, zone, path.stem)
        if found is None or found[0] != path:
            continue
        _, rec = found
        if contained_in_tip(ports, team, rec, rec.get("joined_tip", ""), tip):
            rec["push_pending"] = {"state": "push-pending", "step": None, "reason": None, "commit": tip}
            team.save_wo(rec)
