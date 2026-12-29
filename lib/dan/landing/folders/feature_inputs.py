import hashlib

from dan.landing.folders.producer_zones import producer_zones
from dan.landing.reach.paths import touches_zone
from dan.landing.shared.commands import out
from dan.landing.shared.records import open_records
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def feature_inputs(
    ports: LandingPorts, team: Team, zone: str
) -> tuple[dict[str, str], list[tuple[str, str, dict[str, str]]]]:
    """What a run of the zone is made on for its joined, open feature children: each producer zone's tip, and each
    child's result key (the child, its joined tip, and per producer a digest of that zone's own files at the tip)."""
    sides, keys = {}, []
    for _, rec in open_records(ports, team):
        if rec.get("zone") != zone or "parent" not in rec or "joined" not in rec:
            continue
        revision_of = {}
        for producer, group in producer_zones(ports, rec).items():
            if group not in sides:
                sides[group] = out(ports, team.repo, "rev-parse", f"refs/heads/zone/{group}")
            revision_of[producer] = _reach_revision(ports, team, group, sides[group])
        keys.append((rec["wo"], rec["joined_tip"], revision_of))
    return sides, keys


def _reach_revision(ports: LandingPorts, team: Team, zone: str, commit: str) -> str:
    rows = out(ports, team.repo, "ls-tree", "-r", "-z", "--full-tree", commit).split("\0")
    own = [row for row in rows if row and touches_zone(team.zones, [row.partition("\t")[2]], zone)]
    return hashlib.sha256("\0".join(own).encode()).hexdigest()
