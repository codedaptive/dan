from __future__ import annotations

import dan.landing.folders.partners as folders_partners
from dan.landing.shared.commands import GATE, die, git
from dan.landing.shared.records import read_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def _recorded(ports: LandingPorts, team: Team, zone: str, wo: str) -> bool:
    live = team.wo_file(wo)
    for path in (live, live.with_suffix(".retired.json")):
        try:
            record = read_record(ports.files, path, None)
        except (OSError, ValueError):
            continue
        if isinstance(record, dict) and record.get("zone") == zone:
            return True
    return False


def refuse_unknown_requests(ports: LandingPorts, team: Team, partners: list[str]) -> None:
    for word in partners:
        zone, slash, wo = word.partition("/")
        if not slash or _recorded(ports, team, zone, wo):
            continue
        branch = f"refs/heads/req/{folders_partners.wuji_partner(word)}"
        if git(ports, team.repo, "rev-parse", "-q", "--verify", branch, check=False).returncode:
            die(ports, f"partner {word}: {zone} has no request {wo}; cut with an open request or the bare zone", GATE)
