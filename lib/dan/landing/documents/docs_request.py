from __future__ import annotations

import json

from dan.landing.documents.docs_cut import docs_cut
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def docs_request(ports: LandingPorts, team: Team, key: str) -> bool:
    """Whether the `docs:<request>` key names a live work order that is a docs cut."""
    live = team.wo_file(key.removeprefix("docs:"))
    return ports.files.exists(live) and docs_cut(json.loads(ports.files.read_text(live)))
