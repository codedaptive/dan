import dan.landing.approval.storage as approval_storage
from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def refuse_waiting(ports: LandingPorts, team: Team, change_id: str, step: str) -> None:
    if change_id in approval_storage.waiting_landing(ports, team):
        die(
            ports,
            f"{step}: {change_id} is on integration waiting for its verdict: land-verdict "
            f"{change_id} pass|fail first",
        )
