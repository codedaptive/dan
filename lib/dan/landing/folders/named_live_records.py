import dan.landing.folders.membership as folders_membership
from dan.landing.folders.names_request import names_request
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def named_live_records(ports: LandingPorts, team: Team, members: list[dict]) -> list[dict]:
    return [
        rec
        for rec in folders_membership.set_live_records(ports, team, {m["zone"] for m in members}, held=True)
        if names_request(members, rec["zone"], rec["wo"])
    ]
