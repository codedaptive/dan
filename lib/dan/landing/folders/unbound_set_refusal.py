from dan.landing.folders.request_commits import request_commits
from dan.landing.folders.waiting_members import waiting_members
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def unbound_set_refusal(ports: LandingPorts, team: LandingTeam, zone: str) -> str | None:
    record = ports.zone_set(team, zone)
    own = [member for member in waiting_members(record["members"]) if member["zone"] == zone] if record else []
    if not own:
        return None
    members = " ".join(f"{member['zone']}:{member['wo']}" for member in record["members"])
    wo = own[0]["wo"]
    named = ", ".join(sorted(request_commits(ports, team, zone))) or "none"
    return (
        f"set {record['name']} ({members}) holds {zone}, but no commit on zone/{zone} names a member request "
        f"(its commits name: {named}); join {wo} (codeteam-land {team.manifest} join {wo}), or name the set again "
        f"with the request {zone} carries (codeteam-land {team.manifest} set {record['name']} ZONE:WO ...)"
    )
