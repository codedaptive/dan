from dan.landing.checks.member_folder import member_folder
from dan.landing.folders.member_joined import member_joined
from dan.landing.folders.strip_pin import strip_pin
from dan.landing.shared.records import read_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def named_members(ports: LandingPorts, team: Team, member: dict, members: list[dict]) -> list[str]:
    zone, wo = member["zone"], member["wo"]
    folder = member_folder(ports, zone, read_record(ports.files, team.wo_file(wo), None))
    if member_joined(ports, team, zone, wo) or folder is None:
        return []
    words = {strip_pin(word) for word in ports.request_partners(team, zone, wo)}
    return [_label(other) for other in members
            if other["zone"] != zone and words & {other["zone"], f"{other['zone']}/{other['wo']}"}]


def _label(member: dict) -> str:
    return f"{member['zone']}:{member['wo']}"
