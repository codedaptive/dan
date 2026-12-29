from __future__ import annotations

from dan.landing.folders.contained_in_tip import contained_in_tip
from dan.landing.shared.records import open_records
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def mark_push_pending(ports: LandingPorts, team: Team, zone: str, tip: str) -> None:
    """Mark each joined request of the zone that tip holds as waiting on the push of tip to be read back."""
    for _, rec in open_records(ports, team):
        if (rec.get("zone") == zone and "joined" in rec
                and contained_in_tip(ports, team, rec, rec.get("joined_tip", ""), tip)):
            rec["push_pending"] = {"commit": tip}
            team.save_wo(rec)
