from dan.landing.folders.zone_record import zone_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def joined_on_zone(ports: LandingPorts, team: Team, zone: str, wo: str) -> bool:
    record = zone_record(ports, team, zone, wo)
    if record is None or "joined" not in record:
        return False
    tip = record["joined_tip"] if "joined_tip" in record else f"refs/heads/req/{zone}/{record['workspace']}"
    base = f"refs/heads/{team.m.get('base', 'main')}"
    joined, on_zone = (
        {commit.oid for commit in ports.git_history.log(str(team.repo), (ref,), exclude=(base,), ignore_missing=True)}
        for ref in (tip, f"refs/heads/zone/{zone}")
    )
    return not joined.isdisjoint(on_zone)
