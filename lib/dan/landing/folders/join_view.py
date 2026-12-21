from __future__ import annotations

from dan.landing.folders.names_request import names_request
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def join_view(ports: LandingPorts, team: Team, rec: dict) -> tuple[list[str], list[str], tuple | None]:
    """Resolved safe partners, sorted lock zones and set identity for comparison under the locks."""
    partners = ports.request_partners(team, rec["zone"], rec["wo"])
    record = ports.zone_set(team, rec["zone"])
    if record and not names_request(record["members"], rec["zone"], rec["wo"]):
        record = None
    if record:
        partners = ports.set_partners(team, rec["zone"], record["members"], partners, joining=True)
    members = [member["zone"] for member in record["members"]] if record else []
    landing_set = (record["name"], record["members"], record.get("named")) if record else None
    return partners, sorted({rec["zone"], *members, *(partner.split("/", 1)[0] for partner in partners)}), landing_set
