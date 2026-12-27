from dan.landing.folders.pinned_zit_row import pinned_zit_row
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def pinned_zit_pass(ports: LandingPorts, team: LandingTeam, zone: str, tip: str) -> str | None:
    """The zone's standing G4 commit; a pass with partners stands at its own tip while each partner is unchanged."""
    row = pinned_zit_row(ports, team, zone, tip)
    return row["commit"] if row is not None else None
