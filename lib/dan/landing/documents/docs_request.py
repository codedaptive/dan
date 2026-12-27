from __future__ import annotations

import json

from dan.landing.documents.docs_cut import docs_cut
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def docs_request(ports: LandingPorts, team: Team, key: str) -> bool:
    """Whether the `docs:<request>` key names a docs cut (docs_cut) by the request's record: its live record, else
    the <request>.retired.json a folder-remove leaves, else the <request>.landed.json a landing leaves. False when the
    request has no record."""
    live = team.wo_file(key.removeprefix("docs:"))
    for path in (live, live.with_suffix(".retired.json"), live.with_suffix(".landed.json")):
        if ports.files.exists(path):
            return docs_cut(json.loads(ports.files.read_text(path)))
    return False
