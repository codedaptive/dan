from __future__ import annotations

import re

from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

from .local_log import local_log


def step_lines(ports: LandingPorts, team: Team, a: dict, C: str) -> list[re.Match] | None:
    """The 'PASS|FAIL|HUNG <name> (<N> s)' lines of a local steps tier's kept log for C, [] when it has none or no
    log; None for any other tier."""
    if not (a.get("local") and a.get("steps")):
        return None
    log = local_log(ports, team, C)
    text = ports.files.read_text(log) if ports.files.exists(log) else ""
    return [match for line in text.splitlines() if (match := re.fullmatch(r"(PASS|FAIL|HUNG) (.+) \((\d+) s\)", line))]
