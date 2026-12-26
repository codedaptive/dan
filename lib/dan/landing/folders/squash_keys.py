from __future__ import annotations

import dan.landing.folders.coordinators as folders_coordinators
from dan.landing.approval.records import approval_files
from dan.landing.documents.docs_cut import docs_cut
from dan.landing.documents.request_squashes import request_squashes
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def squash_keys(ports: LandingPorts, team: Team) -> list[str]:
    """Every key a squash out may stand under, each once: v55_zones, then each `docs:<request>` key with a live request
    squash ref (request_squashes) whose work order exists and is a docs cut (docs_cut), then each docs key of an
    approval record that is not "published": true."""
    live = [
        key
        for key, _, _ in request_squashes(ports, team)
        if ports.files.exists(team.wo_file(key.removeprefix("docs:"))) and docs_cut(team.wo(key.removeprefix("docs:")))
    ]
    approved = [
        record["zone"]
        for _, record in approval_files(ports, team)
        if str(record.get("zone")).startswith("docs:") and record.get("published") is not True
    ]
    return list(dict.fromkeys([*folders_coordinators.v55_zones(team), *live, *approved]))
