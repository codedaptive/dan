from dan.landing.folders.membership import zone_set
from dan.landing.folders.zit_partners import zit_partners
from dan.landing.review.records import read_landing_rows
from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def set_g4_stale(ports: LandingPorts, team: LandingTeam, zone: str) -> bool:
    if not zone_set(ports, team, zone):
        return False
    partners = zit_partners(ports, team, zone)
    if not partners:
        return False
    row = next((r for r in reversed(read_landing_rows(team, ports=ports)) if r.get("zit") == f"zone/{zone}"), {})
    if row.get("passed") is not True or not row.get("origin"):
        return True
    refs = [team.m.get("base", "main"), *(f"zone/{partner}" for partner in partners)]
    current = git(ports, team.repo, "rev-parse", *refs, check=False)
    if current.returncode:
        return True
    origin, *tips = current.stdout.splitlines()
    return row["origin"] != origin or row.get("with") != dict(zip(partners, tips, strict=True))
