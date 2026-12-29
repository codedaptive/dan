from __future__ import annotations

from dan.landing.features.close_child import close_child
from dan.landing.folders.kept_line import kept_line
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def keep_failed_removal(ports: LandingPorts, team: Team, rec: dict, reason: str) -> str:
    """The kept line of a request not removed after its push; a feature child closes clean-failed with the reason."""
    close_child(ports, team, rec, clean_failed=reason)
    return kept_line(rec["wo"], reason)
