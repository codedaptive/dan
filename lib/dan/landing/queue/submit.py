from dan.landing.shared.commands import V55_LANDING, die
from dan.ports.landing import LandingPorts


def cmd_land(team, a, *, ports: LandingPorts) -> None:
    """Refuse land because v5.4 landing no longer exists."""
    die(ports, V55_LANDING)
