from dan.landing.folders.g4_pass_stands import g4_pass_stands
from dan.landing.folders.partner_trees_match import partner_trees_match
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def pinned_zit_row(ports: LandingPorts, team: LandingTeam, zone: str, tip: str) -> dict | None:
    row = g4_pass_stands(ports, team, zone, tip)
    if row is None or "with" not in row:
        return row
    recorded = row["with"]
    if row.get("tip") != tip or not isinstance(recorded, dict) or not recorded:
        return None
    return row if partner_trees_match(ports, team, recorded) else None
