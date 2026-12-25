"""Reviewed for landing reviews."""
from dan.landing.review.publications import change_reviewed
from dan.ports.landing import LandingPorts


def cmd_reviewed(team, a, *, ports: LandingPorts) -> None:
    """Record a reviewer after publish's review of a published change (change_reviewed)."""
    change_reviewed(ports, team, a)
