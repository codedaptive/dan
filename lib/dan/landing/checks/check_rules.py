from __future__ import annotations

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

RULES_FILE = "tao.toml"


def check_rules(ports: LandingPorts, team: Team) -> str:
    """[land] check_rules, RULES_FILE when unset, with a leading ~ expanded."""
    return ports.files.expanduser(team.c("check_rules", RULES_FILE))
