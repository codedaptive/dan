from dan.landing.folders.partners_at_base import partners_at_base
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def missing_partners_stale(ports: LandingPorts, team: LandingTeam, row: dict, partners: list[str]) -> bool:
    missing = [partner for partner in partners if partner not in row["with"]]
    return bool(missing) and not partners_at_base(ports, team, missing, row.get("commit"))
