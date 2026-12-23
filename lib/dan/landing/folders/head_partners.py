from __future__ import annotations

import json

from dan.landing.folders.request_commits import request_commits
from dan.model.errors import GitError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def head_partners(ports: LandingPorts, team: Team, zone: str, *, via: dict[str, str] | None = None) -> list[str]:
    sources: dict[str, str] = {}
    for wo, oid in _request_commits(ports, team, zone).items():
        for word in _cut_partners(ports, team, zone, wo):
            partner = word.partition("/")[0]
            if partner and partner != zone:
                sources.setdefault(partner, oid)
    if via is not None:
        via.update(sources)
    return list(sources)


def _request_commits(ports: LandingPorts, team: Team, zone: str) -> dict[str, str]:
    try:
        return request_commits(ports, team, zone)
    except GitError:
        return {}


def _cut_partners(ports: LandingPorts, team: Team, zone: str, wo: str) -> list[str]:
    """A recut can have a live record while the previous join is still in the retired one."""
    live = team.wo_file(wo)
    for path in (live, live.with_suffix(".retired.json")):
        if not ports.files.exists(path):
            continue
        try:
            record = json.loads(ports.files.read_text(path))
        except (OSError, ValueError):
            continue
        if isinstance(record, dict) and record.get("zone") == zone and "joined" in record:
            words = record.get("partners")
            return [word for word in words if isinstance(word, str)] if isinstance(words, list) else []
    return []
