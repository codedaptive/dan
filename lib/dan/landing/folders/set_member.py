from dan.landing.folders.bound_member import bound_member
from dan.landing.folders.request_commits import request_commits
from dan.landing.folders.retired_zone_set import retired_zone_set
from dan.model.errors import GitError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def set_member(ports: LandingPorts, team: Team, zone: str) -> bool:
    record = ports.zone_set(team, zone)
    if record is None:
        return retired_zone_set(ports, team, zone) is not None
    try:
        named = set(request_commits(ports, team, zone))
    except GitError:
        return True
    return bound_member(ports, team, zone, named, record["members"])
