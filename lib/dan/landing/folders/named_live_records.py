import dan.landing.folders.membership as folders_membership
from dan.landing.folders.names_request import names_request
from dan.landing.folders.waiting_members import waiting_members
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def named_live_records(ports: LandingPorts, team: Team, members: list[dict]) -> list[dict]:
    waiting = waiting_members(members)
    return [
        rec
        for rec in folders_membership.set_live_records(ports, team, {m["zone"] for m in waiting}, held=True)
        if names_request(waiting, rec["zone"], rec["wo"])
    ]
