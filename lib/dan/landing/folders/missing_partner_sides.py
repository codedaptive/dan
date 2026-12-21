from __future__ import annotations

from dan.landing.folders import sets
from dan.landing.folders.join_view import join_view
from dan.landing.folders.names_request import names_request
from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def missing_partner_sides(ports: LandingPorts, team: Team, rec: dict) -> list[str]:
    if not rec.get("zone") or not rec.get("tree"):
        return []
    record = ports.zone_set(team, rec["zone"])
    if not record or not names_request(record["members"], rec["zone"], rec["wo"]):
        return []
    partners, _, landing_set = join_view(ports, team, rec)
    if landing_set is None:
        return []
    missing = []
    for word in partners:
        side = sets.partner_side(ports, team, word)
        if git(ports, rec["tree"], "merge-base", "--is-ancestor", side, "HEAD", check=False).returncode:
            missing.append(word)
    return missing
