from __future__ import annotations

import dan.landing.folders.partners as folders_partners
from dan.landing.folders.zone_record import zone_record
from dan.landing.shared.commands import GATE, die, git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def refuse_unknown_requests(ports: LandingPorts, team: Team, partners: list[str]) -> None:
    for word in partners:
        zone, slash, wo = word.partition("/")
        if not slash or zone_record(ports, team, zone, wo) is not None:
            continue
        branch = f"refs/heads/req/{folders_partners.wuji_partner(word)}"
        if git(ports, team.repo, "rev-parse", "-q", "--verify", branch, check=False).returncode:
            die(ports, f"partner {word}: {zone} has no request {wo}; cut with an open request or the bare zone", GATE)
