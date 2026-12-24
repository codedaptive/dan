from __future__ import annotations

import json
from typing import NamedTuple

import dan.landing.landing.membership as landing_membership
from dan.landing.land_files import LANDING_FILE
from dan.landing.review.publications import published_rows
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


class _Landing(NamedTuple):
    record: dict
    member: dict

    def __str__(self) -> str:
        changes = " ".join(m["change_id"] for m in landing_membership.landing_members(self.record))
        if position := self.record.get("position"):
            return f"{changes} at {position}"
        return changes


def on_integration(ports: LandingPorts, team: Team, change_id: str) -> tuple[dict, dict] | None:
    """The waiting landing and its unpublished member, or None (SPEC v5.5 §7 step 1).
    Read without a lock; G8 re-reads approvals before publication (SPEC v5.5 §8 step 4)."""
    path = team.dir / LANDING_FILE
    if not is_file(path, ports=ports):
        return None
    record = json.loads(ports.files.read_text(path))
    published = {row["change_id"] for row in published_rows(ports, team)}
    member = landing_membership.landed_member(record, change_id, published)
    return _Landing(record, member) if member else None
