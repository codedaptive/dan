from dan.landing.folders.head_partners import head_partners
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def zit_partners(ports: LandingPorts, team: LandingTeam, zone: str) -> list[str]:
    record = ports.zone_set(team, zone)
    named = [member["zone"] for member in record["members"] if member["zone"] != zone] if record else []
    return list(dict.fromkeys([*named, *head_partners(ports, team, zone)]))
