from dan.landing.approval.records import approval_files
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def approvals_at(ports: LandingPorts, team: Team, zone: str, commit: str) -> list[dict]:
    return [
        record
        for _, record in approval_files(ports, team)
        if record.get("commit_id") == commit and record.get("zone", zone) == zone
    ]
