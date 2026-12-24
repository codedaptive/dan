from __future__ import annotations

from dan.landing.review.publications import published_rows
from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def published_landed(ports: LandingPorts, team: Team, change_id: str) -> str:
    """The landed commit (a row's `landed`, else its commit) of the PUBLISHED_FILE rows whose change ID is change_id
    exactly. Dies (exit 5) naming change_id and the landed commits found when there is not exactly one."""
    landed = list(dict.fromkeys(
        row.get("landed", row["commit"]) for row in published_rows(ports, team) if row["change_id"] == change_id
    ))
    if len(landed) != 1:
        found = f": {', '.join(landed)}" if landed else ""
        die(ports, f"{change_id}: the published rows name {len(landed)} landed commits, not one{found}")
    return landed[0]
