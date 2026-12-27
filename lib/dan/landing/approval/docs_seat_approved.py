from __future__ import annotations

from dan.landing.approval.records import approval_files
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def docs_seat_approved(ports: LandingPorts, team: Team, commit: str) -> bool:
    """Whether an approval record at commit, published or not, is the docs seat's: its "how" is "docs-seat" or its
    "zone" is a `docs:<request>` key."""
    return any(
        record.get("commit_id") == commit
        and (record.get("how") == "docs-seat" or str(record.get("zone", "")).startswith("docs:"))
        for _, record in approval_files(ports, team)
    )
