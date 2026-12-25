from __future__ import annotations

import dan.landing.folders.coordinators as folders_coordinators
from dan.landing.approval.records import approval_files
from dan.landing.documents.squash import request_squashes
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def squash_keys(ports: LandingPorts, team: Team) -> list[str]:
    """Every key a squash out may stand under, each once: v55_zones, then each `docs:<request>` key with a live request
    squash ref (request_squashes), then each docs key of an approval record that is not "published": true."""
    live = [key for key, _, _ in request_squashes(ports, team)]
    approved = [
        record["zone"]
        for _, record in approval_files(ports, team)
        if str(record.get("zone")).startswith("docs:") and record.get("published") is not True
    ]
    return list(dict.fromkeys([*folders_coordinators.v55_zones(team), *live, *approved]))
