from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts


def cmd_land_hold(team, a, *, ports: LandingPorts):
    """Hold a zone's squash out of every batch and out of a land-change that names it (hold_squash), or release the
    hold recorded under a.wo (release_squash). A hold needs a reason and a squash that is out, else exit 5."""
    if a.release:
        return ports.release_squash(team, a.wo)
    return ports.hold_squash(team, a.wo, _land_hold_because(a, ports=ports))


def _land_hold_because(a, *, ports: LandingPorts):
    return (a.because or "").strip() or die(ports,
        f"say why, or release: land-hold {a.wo} --because '<reason>' | land-hold {a.wo} --release", 2)
