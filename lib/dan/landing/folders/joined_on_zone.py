from dan.landing.folders.zone_record import zone_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def joined_on_zone(ports: LandingPorts, team: Team, zone: str, wo: str) -> bool:
    record = zone_record(ports, team, zone, wo)
    if record is None or "joined" not in record:
        return False
    ref = record["joined_tip"] if "joined_tip" in record else f"refs/heads/req/{zone}/{record['workspace']}"
    repo, history = str(team.repo), ports.git_history
    found = history.log(repo, (ref,), limit=1, ignore_missing=True)
    if not found:
        return False
    tip = found[0].oid
    return history.is_ancestor(repo, tip, f"refs/heads/zone/{zone}") and not history.is_ancestor(
        repo, tip, f"refs/heads/{team.m.get('base', 'main')}"
    )
