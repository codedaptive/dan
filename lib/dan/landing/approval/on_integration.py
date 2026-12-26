from __future__ import annotations

import json

from dan.landing.land_files import LANDING_FILE
from dan.landing.landing.membership import landed_member
from dan.landing.review.publications import published_rows
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def on_integration(ports: LandingPorts, team: Team, change_id: str) -> tuple[dict, dict] | None:
    """The waiting landing (LANDING_FILE) and its member whose change ID is change_id, while that member is not
    published (SPEC v5.5 §7 step 1); None when no landing waits or the member is not in it or is published. A plain
    read, no lock."""
    path = team.dir / LANDING_FILE
    if not is_file(path, ports=ports):
        return None
    record = json.loads(ports.files.read_text(path))
    published = {row["change_id"] for row in published_rows(ports, team)}
    member = landed_member(record, change_id, published)
    return (record, member) if member else None
