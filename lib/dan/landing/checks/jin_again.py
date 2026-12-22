from pathlib import Path

from dan.landing.checks.g7_failure_lines import g7_failure_lines
from dan.landing.checks.held_failure import held_failure
from dan.landing.checks.proof import gate
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def jin_again(ports: LandingPorts, team: LandingTeam, rec: dict, where: Path, passing: list[str]) -> list[str]:
    lines = g7_failure_lines(gate(ports, team, where, level="rit", base=rec["base"]))
    return [failure for failure in passing if held_failure(lines, failure)]
